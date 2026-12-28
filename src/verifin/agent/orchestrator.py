"""Hybrid SQL + RAG Agent with deterministic calculations, citations, and abstention guardrail."""

from __future__ import annotations

import json
import time

from pydantic import BaseModel, Field

from verifin.llm import FreeLLMClient
from verifin.schemas import Citation, QueryResponse, RouteDecision
from verifin.storage.vector_store import NarrativeVectorStore
from verifin.storage.warehouse import FinancialWarehouse


class GeneratedSQL(BaseModel):
    sql: str = Field(..., description="A single valid read-only DuckDB SELECT or WITH query.")
    explanation: str = Field(..., description="Short explanation of what the query calculates.")


ROUTER_SYSTEM_PROMPT = """You are the query router for VeriFin, a verified financial & regulatory intelligence system.
Classify the user's question into one of four routes:
- "sql": The question asks for exact numbers, ratios, YoY growth, sums, averages, rankings, or quantitative comparisons across companies/years.
- "rag": The question asks for qualitative information such as strategy, risk factors, management commentary, or regulatory text.
- "hybrid": The question requires BOTH quantitative financial figures/calculations AND qualitative context/explanations.
- "abstain": The question is completely unrelated to finance, companies, or documents in the system (e.g., cooking recipes, weather, general trivia).

Also extract any mentioned company tickers (uppercase, e.g. ["BBCA", "BBRI", "AAPL"]) and fiscal years (integers, e.g. [2023, 2024]).
"""

SQL_SYSTEM_PROMPT = """You are a senior analytics engineer writing read-only DuckDB SQL queries.
Use ONLY the schema provided below.
Rules:
1. Write ONLY a single SELECT or WITH query. Never use INSERT, UPDATE, DELETE, DROP, or PRAGMA.
2. Always include company, fiscal_year, unit, source_doc, and source_page when selecting raw metrics so results remain traceable.
3. For YoY growth or ratios, compute them directly in SQL (e.g. ROUND((new_val - old_val) / old_val * 100.0, 2) AS yoy_growth_pct).
4. Filter company using UPPER(company) = '...' and metric_name using LOWER(metric_name) = '...'.
"""

SYNTHESIS_SYSTEM_PROMPT = """You are VeriFin, a verified financial analyst assistant.
Answer the user's question strictly using ONLY the provided SQL Results and Narrative Excerpts.
Rules:
1. NEVER invent or extrapolate numbers that are not present in the SQL Results or Narrative Excerpts.
2. Always cite the exact source document and page number (e.g. [BBCA_Annual_Report_2024.pdf, p. 45]) when referencing facts or numbers.
3. If the provided evidence does not contain enough information to answer the question, explicitly state that the information is not available in the indexed documents.
4. Reply in the same language as the user's question (Indonesian or English).
"""


class VeriFinAgent:
    """Compound AI Agent combining Safe Text-to-SQL (DuckDB) + Hybrid RAG (Qdrant)."""

    def __init__(
        self,
        warehouse: FinancialWarehouse,
        vector_store: NarrativeVectorStore,
        llm: FreeLLMClient | None = None,
    ) -> None:
        self.warehouse = warehouse
        self.vector_store = vector_store
        self.llm = llm or FreeLLMClient()

    def route_question(self, question: str) -> RouteDecision:
        schema_summary = self.warehouse.get_schema_summary()
        user_prompt = f"Database context:\n{schema_summary}\n\nUser question: {question}"
        return self.llm.generate_structured(
            system_prompt=ROUTER_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            response_model=RouteDecision,
        )

    def run_sql_path(self, question: str) -> tuple[str, list[dict], list[Citation]]:
        schema_summary = self.warehouse.get_schema_summary()
        gen = self.llm.generate_structured(
            system_prompt=f"{SQL_SYSTEM_PROMPT}\n\n{schema_summary}",
            user_prompt=f"Write a DuckDB SQL query to answer: {question}",
            response_model=GeneratedSQL,
        )
        rows = self.warehouse.execute_readonly_sql(gen.sql)
        citations: list[Citation] = []
        seen: set[tuple[str, int | None]] = set()
        for row in rows:
            src = row.get("source_doc")
            page = row.get("source_page")
            if src and (src, page) not in seen:
                seen.add((src, page))
                citations.append(
                    Citation(
                        source_doc=str(src),
                        company=str(row.get("company", "UNKNOWN")),
                        fiscal_year=int(row.get("fiscal_year", 0)),
                        page_number=int(page) if page is not None else None,
                        section="financial_table",
                        excerpt=json.dumps(row, ensure_ascii=False),
                    )
                )
        return gen.sql, rows, citations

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

    def query(self, question: str) -> QueryResponse:
        """Execute end-to-end routed Hybrid SQL + RAG pipeline with citations & latency tracking."""
        start = time.perf_counter()
        decision = self.route_question(question)

        if decision.route == "abstain":
            latency = (time.perf_counter() - start) * 1000.0
            return QueryResponse(
                question=question,
                route_used="abstain",
                answer=(
                    "Pertanyaan ini berada di luar cakupan dokumen keuangan dan regulasi "
                    "yang terindeks di VeriFin, sehingga sistem menolak menjawab untuk "
                    "mencegah halusinasi."
                ),
                abstained=True,
                provider=f"{self.llm.provider}:{self.llm.model_name}",
                latency_ms=round(latency, 2),
            )

        sql_query: str | None = None
        sql_rows: list[dict] | None = None
        rag_hits: list[dict] = []
        citations: list[Citation] = []

        if decision.route in ("sql", "hybrid"):
            sql_query, sql_rows, sql_cits = self.run_sql_path(question)
            citations.extend(sql_cits)

        if decision.route in ("rag", "hybrid"):
            rag_hits, rag_cits = self.run_rag_path(
                question=question,
                companies=decision.companies,
                fiscal_years=decision.fiscal_years,
            )
            citations.extend(rag_cits)

        # Abstention guardrail if both tools returned no evidence
        if not sql_rows and not rag_hits:
            latency = (time.perf_counter() - start) * 1000.0
            return QueryResponse(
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
                provider=f"{self.llm.provider}:{self.llm.model_name}",
                latency_ms=round(latency, 2),
            )

        evidence_parts = [f"User Question: {question}", f"Route Selected: {decision.route}"]
        if sql_rows is not None:
            evidence_parts.append(
                f"SQL Executed:\n{sql_query}\n\nSQL Results (Verified Exact Numbers):\n"
                f"{json.dumps(sql_rows, indent=2, ensure_ascii=False)}"
            )
        if rag_hits:
            formatted_hits = "\n\n".join(
                f"- [{h.get('source_doc')}, p. {h.get('page_number')}, {h.get('company')} "
                f"FY{h.get('fiscal_year')}, section={h.get('section')}]: {h.get('text')}"
                for h in rag_hits
            )
            evidence_parts.append(f"Narrative Excerpts:\n{formatted_hits}")

        answer = self.llm.generate(
            system_prompt=SYNTHESIS_SYSTEM_PROMPT,
            user_prompt="\n\n".join(evidence_parts),
            temperature=0.0,
        )
        latency = (time.perf_counter() - start) * 1000.0
        return QueryResponse(
            question=question,
            route_used=decision.route,
            answer=answer,
            sql_query=sql_query,
            sql_result=sql_rows,
            citations=citations,
            abstained=False,
            provider=f"{self.llm.provider}:{self.llm.model_name}",
            latency_ms=round(latency, 2),
        )
