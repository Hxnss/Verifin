"""Hybrid SQL + RAG Agent with semantic cache, model routing, self-healing SQL & citations."""

from __future__ import annotations

import json
import re
import time

import duckdb
from pydantic import BaseModel, Field

from verifin.cache.router import TaskTier
from verifin.cache.semantic_cache import SemanticCache
from verifin.config import Settings, settings
from verifin.llm import FreeLLMClient
from verifin.observability.tracer import QueryTracer
from verifin.schemas import Citation, QueryResponse, RouteDecision
from verifin.storage.vector_store import NarrativeVectorStore
from verifin.storage.warehouse import FinancialWarehouse


class GeneratedSQL(BaseModel):
    sql: str = Field(..., description="A single valid read-only DuckDB SELECT or WITH query.")
    explanation: str = Field(..., description="Short explanation of what the query calculates.")


ROUTER_SYSTEM_PROMPT = """You are the query router for VeriFin, a verified financial & regulatory intelligence system.
Classify the user's question into one of four routes:
- "sql": The question asks for exact numbers, ratios, YoY growth, sums, averages, rankings, quantitative comparisons, OR listing/counting which companies, stocks, tickers, or sectors exist in the database/project.
- "rag": The question asks for qualitative information such as strategy, risk factors, management commentary, or regulatory text.
- "hybrid": The question requires BOTH quantitative financial figures/calculations AND qualitative context/explanations.
- "abstain": The question is completely unrelated to finance, companies, or documents in the system (e.g., cooking recipes, weather, general trivia).

Also extract any mentioned company tickers (uppercase, e.g. ["BBCA", "BBRI", "AAPL"]) and fiscal years (integers, e.g. [2023, 2024]).
"""

SQL_SYSTEM_PROMPT = """You are a senior analytics engineer writing read-only DuckDB SQL queries.
Use ONLY the schema provided below.
Rules:
1. Write ONLY a single SELECT or WITH query. Never use INSERT, UPDATE, DELETE, DROP, or PRAGMA.
2. Include company, fiscal_year, metric_name, value, unit, source_doc, and source_page when selecting raw rows. For self-join YoY/difference queries, select source_doc_prev/source_doc_curr (do NOT mix aggregate functions like STRING_AGG with ungrouped columns).
3. For YoY growth, ratios, or differences, compute them directly in SQL AND include the underlying old_val and new_val columns in SELECT (e.g. old_val, new_val, ROUND((new_val - old_val) / old_val * 100.0, 2) AS yoy_growth_pct).
4. Filter company using UPPER(company) = '...' and metric_name using LOWER(metric_name) = '...'.
5. When comparing two or more companies or years (e.g. which company has higher revenue), return ALL compared rows with their value column ordered by value DESC — NEVER use LIMIT 1 so every compared figure is shown.
6. When listing available companies, stocks, or sectors in the database, query dim_companies directly without LIMIT.
"""

_INVENTORY_TRIGGER_RE = re.compile(
    r"\b(list|daftar|sebutkan|tampilkan|semua|seluruh|apa\s+saja|apa\s+aja|berapa\s+banyak|show\s+all|which|what)\b"
    r".*\b(saham|emiten|perusahaan|ticker|stock|stocks|companies|compan|sektor|sector)\b",
    re.IGNORECASE,
)
_QUALITATIVE_EXCLUDE_RE = re.compile(
    r"\b(strategi|strategy|risiko|risk|tantangan|ekspansi|transisi|dividen|roe|margin|revenue|laba|net\s+income|bandingkan|compare|tertinggi|terbesar|pertumbuhan|growth)\b",
    re.IGNORECASE,
)
_CATALOG_SQL = (
    "SELECT d.company, d.company_name, d.sector, d.exchange, d.currency, "
    "MIN(f.fiscal_year) AS min_year, MAX(f.fiscal_year) AS max_year, "
    "COUNT(DISTINCT f.metric_name) AS metric_types "
    "FROM dim_companies d "
    "LEFT JOIN financial_metrics f ON UPPER(d.company) = UPPER(f.company) "
    "GROUP BY d.company, d.company_name, d.sector, d.exchange, d.currency "
    "ORDER BY d.exchange, d.sector, d.company"
)


def _is_inventory_listing_query(question: str) -> bool:
    """Detect catalog queries asking to list all indexed stocks/companies/sectors."""
    return bool(
        _INVENTORY_TRIGGER_RE.search(question) and not _QUALITATIVE_EXCLUDE_RE.search(question)
    )


SYNTHESIS_SYSTEM_PROMPT = """You are VeriFin, a verified financial analyst assistant.
Answer the user's question strictly using ONLY the provided SQL Results and Narrative Excerpts.
Rules:
1. NEVER invent or extrapolate numbers that are not present in the SQL Results or Narrative Excerpts.
2. Always cite the exact source document and page number (e.g. [BBCA_Annual_Report_2024.pdf, p. 45]) when referencing facts or numbers.
3. If the provided evidence does not contain enough information to answer the question, explicitly state that the information is not available in the indexed documents.
4. Reply in the same language as the user's question (Indonesian or English).
"""


class VeriFinAgent:
    """Compound AI Agent combining Semantic Cache + Model Routing + Safe SQL + Hybrid RAG."""

    def __init__(
        self,
        warehouse: FinancialWarehouse,
        vector_store: NarrativeVectorStore,
        llm: FreeLLMClient | None = None,
        cache: SemanticCache | None = None,
        tracer: QueryTracer | None = None,
        cfg: Settings | None = None,
    ) -> None:
        self.cfg = cfg or settings
        self.warehouse = warehouse
        self.vector_store = vector_store
        self.llm = llm or FreeLLMClient(cfg=self.cfg)
        self.cache: SemanticCache | None = cache
        if self.cache is None and self.cfg.enable_semantic_cache:
            self.cache = SemanticCache(vector_store=self.vector_store, cfg=self.cfg)
        self.tracer = tracer or QueryTracer(cfg=self.cfg)

    def _call_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[BaseModel],
        tier: TaskTier = "fast",
    ):
        """Invoke generate_structured with tier when supported (keeps mock LLMs compatible)."""
        try:
            return self.llm.generate_structured(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                response_model=response_model,
                tier=tier,
            )
        except TypeError:
            return self.llm.generate_structured(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                response_model=response_model,
            )

    def _call_generate(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        tier: TaskTier = "fast",
    ) -> str:
        """Invoke generate with tier when supported (keeps mock LLMs compatible)."""
        try:
            return self.llm.generate(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=temperature,
                tier=tier,
            )
        except TypeError:
            return self.llm.generate(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=temperature,
            )

    def _current_provider_meta(self, requested_tier: TaskTier) -> tuple[str, str, bool]:
        provider = getattr(
            self.llm,
            "last_provider_label",
            f"{self.llm.provider}:{self.llm.model_name}",
        )
        tier = getattr(self.llm, "last_tier", requested_tier)
        fallback = bool(getattr(self.llm, "last_fallback_used", False))
        return provider, tier, fallback

    def route_question(self, question: str) -> RouteDecision:
        if _is_inventory_listing_query(question):
            return RouteDecision(
                route="sql",
                reasoning="Inventory/catalog query listing indexed stocks routed directly to SQL.",
                companies=[],
                fiscal_years=[],
            )
        schema_summary = self.warehouse.get_schema_summary()
        user_prompt = f"Database context:\n{schema_summary}\n\nUser question: {question}"
        return self._call_structured(
            system_prompt=ROUTER_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            response_model=RouteDecision,
            tier="fast",
        )

    def _lookup_sql_provenance(
        self,
        companies: list[str] | None,
        fiscal_years: list[int] | None,
    ) -> list[Citation]:
        """Deterministic provenance fallback for aggregated/YoY SQL queries lacking source_doc."""
        where_clauses: list[str] = []
        if companies:
            quoted = ", ".join(f"'{c.upper().replace(chr(39), '')}'" for c in companies)
            where_clauses.append(f"UPPER(company) IN ({quoted})")
        if fiscal_years:
            yrs = ", ".join(str(int(y)) for y in fiscal_years)
            where_clauses.append(f"fiscal_year IN ({yrs})")
        where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
        rows = self.warehouse.execute_readonly_sql(
            f"SELECT DISTINCT company, fiscal_year, source_doc, source_page "
            f"FROM financial_metrics {where_sql} ORDER BY fiscal_year DESC, company",
            max_rows=30,
        )
        return [
            Citation(
                source_doc=str(r["source_doc"]),
                company=str(r["company"]),
                fiscal_year=int(r["fiscal_year"]),
                page_number=int(r["source_page"]) if r.get("source_page") is not None else None,
                section="financial_table",
                excerpt=f"{r['company']} FY{r['fiscal_year']} ({r['source_doc']})",
            )
            for r in rows
            if r.get("source_doc")
        ]

    def run_sql_path(
        self,
        question: str,
        companies: list[str] | None = None,
        fiscal_years: list[int] | None = None,
    ) -> tuple[str, list[dict], list[Citation]]:
        if _is_inventory_listing_query(question):
            rows = self.warehouse.execute_readonly_sql(_CATALOG_SQL, max_rows=200)
            citations = self._lookup_sql_provenance(companies=None, fiscal_years=None)
            return _CATALOG_SQL, rows, citations

        schema_summary = self.warehouse.get_schema_summary()
        compare_hint = ""
        if companies and len(companies) >= 2:
            compare_hint = (
                f"\nIMPORTANT: The user is comparing multiple companies ({companies}). "
                "Return rows for ALL of these companies with their value column ordered by "
                "value DESC (do NOT use LIMIT 1 or filter to only the maximum row)."
            )

        sql_prompt = f"Write a DuckDB SQL query to answer: {question}{compare_hint}"
        sql_to_run = ""
        rows: list[dict] = []

        for attempt in range(2):
            # Cascading escalation: attempt 0 uses fast tier; attempt 1 escalates to strong tier
            sql_tier: TaskTier = "fast" if attempt == 0 else "strong"
            gen = self._call_structured(
                system_prompt=f"{SQL_SYSTEM_PROMPT}\n\n{schema_summary}",
                user_prompt=sql_prompt,
                response_model=GeneratedSQL,
                tier=sql_tier,
            )
            sql_to_run = gen.sql.strip()
            is_multi_compare = (companies and len(companies) >= 2) or bool(
                re.search(r"\bIN\s*\([^)]*,[^)]*\)", sql_to_run, flags=re.IGNORECASE)
            )
            if is_multi_compare:
                sql_to_run = re.sub(
                    r"\s+LIMIT\s+1\s*;?\s*$", "", sql_to_run, flags=re.IGNORECASE
                ).strip()

            try:
                rows = self.warehouse.execute_readonly_sql(sql_to_run, max_rows=200)
                break
            except duckdb.Error as exc:
                if attempt == 1:
                    raise
                sql_prompt = (
                    f"Your previous DuckDB SQL query failed with error:\n{exc}\n\n"
                    f"Failed SQL:\n{sql_to_run}\n\n"
                    f"Rewrite a valid read-only DuckDB SELECT/WITH query to answer: "
                    f"{question}{compare_hint}"
                )

        citations: list[Citation] = []
        seen: set[tuple[str, int | None]] = set()
        for row in rows:
            page = row.get("source_page")
            src_values: list[str] = []
            for key, val in row.items():
                if "source_doc" in key.lower() and val:
                    src_values.extend(part.strip() for part in str(val).split(",") if part.strip())
            for src in src_values:
                page_int = int(page) if isinstance(page, (int, float)) else None
                if (src, page_int) not in seen:
                    seen.add((src, page_int))
                    citations.append(
                        Citation(
                            source_doc=src,
                            company=str(row.get("company", "UNKNOWN")),
                            fiscal_year=int(row.get("fiscal_year", 0)),
                            page_number=page_int,
                            section="financial_table",
                            excerpt=json.dumps(row, ensure_ascii=False),
                        )
                    )

        # Fallback: aggregated/YoY queries may drop source_doc columns; recover provenance from DB
        if rows and not citations:
            citations = self._lookup_sql_provenance(companies=companies, fiscal_years=fiscal_years)

        return sql_to_run, rows, citations

    def run_rag_path(
        self,
        question: str,
        companies: list[str] | None = None,
        fiscal_years: list[int] | None = None,
        top_k: int = 4,
    ) -> tuple[list[dict], list[Citation]]:
        hits = self.vector_store.hybrid_search(
            query=question,
            top_k=top_k,
            companies=companies or None,
            fiscal_years=fiscal_years or None,
        )
        # Fallback without strict filters if metadata filter returned nothing
        if not hits and (companies or fiscal_years):
            hits = self.vector_store.hybrid_search(query=question, top_k=top_k)

        citations = [
            Citation(
                source_doc=str(h.get("source_doc", "unknown")),
                company=str(h.get("company", "UNKNOWN")),
                fiscal_year=int(h.get("fiscal_year", 0)),
                page_number=h.get("page_number"),
                section=h.get("section"),
                excerpt=str(h.get("text", ""))[:240],
            )
            for h in hits
        ]
        return hits, citations

    def _resolve_followup_question(
        self,
        question: str,
        history: list[dict[str, str]] | None,
    ) -> str:
        """Resolve elliptic follow-up pronouns (e.g. 'risikonya', 'bandingkan dengan PTBA') using recent turns."""
        if not history:
            return question

        known_rows = self.warehouse.execute_readonly_sql(
            "SELECT DISTINCT UPPER(company) AS company FROM dim_companies",
            max_rows=200,
        )
        known_tickers = {str(r["company"]) for r in known_rows if r.get("company")}
        if not known_tickers:
            return question

        def _extract_tickers(text: str) -> list[str]:
            tokens = re.findall(r"\b[A-Za-z]{1,6}\b", text)
            found: list[str] = []
            for tok in tokens:
                up = tok.upper()
                if up in known_tickers and up not in found:
                    found.append(up)
            return found

        curr_tickers = _extract_tickers(question)
        followup_cue = bool(
            re.search(
                r"(nya\b|\btersebut\b|\bsaham\s+itu\b|\bperusahaan\s+itu\b|\bmereka\b|"
                r"\bbandingkan\s+dengan\b|\bdibanding\b|\bkalau\b|\bbagaimana\s+dengan\b|"
                r"\bits\b|\btheir\b|\bcompare\s+it\b|\bwhat\s+about\b)",
                question,
                flags=re.IGNORECASE,
            )
        )
        is_short_elliptic = len(question.split()) <= 8 and not curr_tickers
        if not followup_cue and not is_short_elliptic:
            return question

        if _is_inventory_listing_query(question):
            return question
        finance_signal = bool(
            re.search(
                r"\b(risiko|risk|strategi|strategy|laba|profit|revenue|pendapatan|roe|roa|"
                r"margin|der|utang|aset|ekuitas|neraca|yoy|tumbuh|growth|bandingkan|compare|"
                r"saham|emiten|kinerja|ekspansi|dividen|sektor|tahun|202\d)\b",
                question,
                flags=re.IGNORECASE,
            )
        )
        if not followup_cue and not finance_signal:
            return question

        prev_tickers: list[str] = []
        for turn in reversed(history[-3:]):
            prev_q = str(turn.get("question", ""))
            prev_a = str(turn.get("answer", ""))
            candidates = _extract_tickers(prev_q) or _extract_tickers(prev_a)
            if candidates:
                prev_tickers = candidates
                break

        missing_prev = [t for t in prev_tickers if t not in curr_tickers]
        if not missing_prev:
            return question

        return f"{question} (Konteks lanjutan terkait emiten: {', '.join(missing_prev)})"

    def query(
        self,
        question: str,
        use_cache: bool = True,
        history: list[dict[str, str]] | None = None,
    ) -> QueryResponse:
        """Execute end-to-end cached + routed Hybrid SQL & RAG pipeline with tracing."""
        effective_question = self._resolve_followup_question(question, history)
        session = self.tracer.start_trace(effective_question)

        if use_cache and self.cache is not None:
            with session.span("semantic_cache_lookup") as meta:
                cached = self.cache.lookup(effective_question)
                meta["hit"] = cached is not None
                if cached is not None:
                    meta["similarity"] = cached.cache_similarity
            if cached is not None:
                return self.tracer.record(session, cached)

        start = time.perf_counter()
        with session.span("route_question") as meta:
            decision = self.route_question(effective_question)
            meta["route"] = decision.route
            meta["companies"] = decision.companies
            meta["fiscal_years"] = decision.fiscal_years

        if decision.route == "abstain":
            latency = (time.perf_counter() - start) * 1000.0
            provider, tier, fallback = self._current_provider_meta("fast")
            response = QueryResponse(
                question=question,
                route_used="abstain",
                answer=(
                    "Pertanyaan ini berada di luar cakupan dokumen keuangan dan regulasi "
                    "yang terindeks di VeriFin, sehingga sistem menolak menjawab untuk "
                    "mencegah halusinasi."
                ),
                abstained=True,
                provider=provider,
                model_tier=tier,
                fallback_used=fallback,
                latency_ms=round(latency, 2),
            )
            if use_cache and self.cache is not None:
                self.cache.store(effective_question, response)
            return self.tracer.record(session, response)

        sql_query: str | None = None
        sql_rows: list[dict] | None = None
        rag_hits: list[dict] = []
        citations: list[Citation] = []

        if decision.route in ("sql", "hybrid"):
            with session.span("sql_tool") as meta:
                sql_query, sql_rows, sql_cits = self.run_sql_path(
                    effective_question,
                    companies=decision.companies,
                    fiscal_years=decision.fiscal_years,
                )
                meta["row_count"] = len(sql_rows)
                meta["citation_count"] = len(sql_cits)
            citations.extend(sql_cits)

        if decision.route in ("rag", "hybrid"):
            with session.span("rag_tool") as meta:
                rag_hits, rag_cits = self.run_rag_path(
                    question=effective_question,
                    companies=decision.companies,
                    fiscal_years=decision.fiscal_years,
                )
                meta["hit_count"] = len(rag_hits)
                meta["top_score"] = rag_hits[0]["score"] if rag_hits else 0.0
            citations.extend(rag_cits)

        # Abstention guardrail if both tools returned no evidence
        if not sql_rows and not rag_hits:
            latency = (time.perf_counter() - start) * 1000.0
            provider, tier, fallback = self._current_provider_meta("fast")
            response = QueryResponse(
                question=question,
                route_used=decision.route,
                answer=(
                    "Data atau narasi yang relevan tidak ditemukan dalam dokumen yang "
                    "terindeks di VeriFin."
                ),
                sql_query=sql_query,
                sql_result=sql_rows,
                citations=[],
                abstained=True,
                provider=provider,
                model_tier=tier,
                fallback_used=fallback,
                latency_ms=round(latency, 2),
            )
            return self.tracer.record(session, response)

        evidence_parts = [
            f"User Question: {effective_question}",
            f"Route Selected: {decision.route}",
        ]
        if sql_rows is not None:
            sql_sources_text = "\n".join(
                f"- [{c.source_doc}, p. {c.page_number}] ({c.company} FY{c.fiscal_year})"
                for c in citations
                if c.section == "financial_table"
            )
            evidence_parts.append(
                f"SQL Executed:\n{sql_query}\n\nSQL Results (Verified Exact Numbers):\n"
                f"{json.dumps(sql_rows, indent=2, ensure_ascii=False)}\n\n"
                f"Verified SQL Sources:\n{sql_sources_text}"
            )
        if rag_hits:
            formatted_hits = "\n\n".join(
                f"- [{h.get('source_doc')}, p. {h.get('page_number')}, {h.get('company')} "
                f"FY{h.get('fiscal_year')}, section={h.get('section')}]: {h.get('text')}"
                for h in rag_hits
            )
            evidence_parts.append(f"Narrative Excerpts:\n{formatted_hits}")

        # Cost-aware routing: fast tier for single-path SQL/RAG, strong tier for multi-hop Hybrid
        synth_tier: TaskTier = "strong" if decision.route == "hybrid" else "fast"
        with session.span("synthesis", requested_tier=synth_tier) as meta:
            answer = self._call_generate(
                system_prompt=SYNTHESIS_SYSTEM_PROMPT,
                user_prompt="\n\n".join(evidence_parts),
                temperature=0.0,
                tier=synth_tier,
            )
            provider, tier, fallback = self._current_provider_meta(synth_tier)
            meta["provider"] = provider
            meta["fallback_used"] = fallback

        latency = (time.perf_counter() - start) * 1000.0
        response = QueryResponse(
            question=question,
            route_used=decision.route,
            answer=answer,
            sql_query=sql_query,
            sql_result=sql_rows,
            citations=citations,
            abstained=False,
            provider=provider,
            model_tier=tier,
            fallback_used=fallback,
            latency_ms=round(latency, 2),
        )
        if use_cache and self.cache is not None:
            self.cache.store(effective_question, response)
        return self.tracer.record(session, response)
