"""Week 2 tests: Golden dataset, SemanticCache, ModelRouter, and automatic failover."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel

from verifin.agent.orchestrator import GeneratedSQL, VeriFinAgent
from verifin.cache.router import ModelRouter, ModelTarget
from verifin.cache.semantic_cache import SemanticCache
from verifin.config import Settings
from verifin.ingestion.sample_seed import get_sample_metrics, get_sample_narratives
from verifin.llm import FreeLLMClient
from verifin.schemas import QueryResponse, RouteDecision
from verifin.storage.vector_store import NarrativeVectorStore
from verifin.storage.warehouse import FinancialWarehouse

T = TypeVar("T", bound=BaseModel)


class CountingMockLLM:
    """Tracks LLM call count and requested tiers to verify caching and routing."""

    provider = "mock"
    model_name = "mock-fast"

    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []
        self.last_provider_label = "mock:mock-fast"
        self.last_tier = "fast"
        self.last_fallback_used = False

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        tier: str = "fast",
    ) -> str:
        self.calls.append(("generate", tier))
        self.last_tier = tier
        self.last_provider_label = f"mock:mock-{tier}"
        return "Laba bersih BBCA 2024 adalah 54.8 IDR_TRILLION [BBCA_Annual_Report_2024.pdf, p. 45]."

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        temperature: float = 0.0,
        tier: str = "fast",
    ) -> T:
        self.calls.append((response_model.__name__, tier))
        self.last_tier = tier
        self.last_provider_label = f"mock:mock-{tier}"
        if response_model is RouteDecision:
            return RouteDecision(
                route="sql",
                reasoning="Numeric lookup",
                companies=["BBCA"],
                fiscal_years=[2024],
            )  # type: ignore[return-value]
        if response_model is GeneratedSQL:
            return GeneratedSQL(
                sql=(
                    "SELECT company, fiscal_year, metric_name, value, unit, source_doc, source_page "
                    "FROM financial_metrics "
                    "WHERE UPPER(company) = 'BBCA' AND fiscal_year = 2024 "
                    "AND LOWER(metric_name) = 'net_income'"
                ),
                explanation="Get BBCA 2024 net income",
            )  # type: ignore[return-value]
        raise ValueError(f"Unexpected response_model: {response_model}")


def test_golden_dataset_is_valid_json_and_covers_all_routes():
    path = Path(__file__).parent.parent / "evals" / "golden_dataset.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert len(data) >= 10

    routes = {item["expected_route"] for item in data}
    assert {"sql", "rag", "hybrid", "abstain"}.issubset(routes)

    for item in data:
        assert "id" in item
        assert "question" in item
        assert "expect_abstain" in item


def test_semantic_cache_hit_and_invalidation():
    cfg = Settings(qdrant_mode="memory", semantic_cache_threshold=0.90)
    vs = NarrativeVectorStore(cfg=cfg, use_fastembed=False)
    try:
        cache = SemanticCache(vector_store=vs, cfg=cfg)
        assert cache.lookup("Berapa laba bersih BBCA 2024?") is None

        sample_resp = QueryResponse(
            question="Berapa laba bersih BBCA 2024?",
            route_used="sql",
            answer="54.8 triliun IDR",
            provider="groq:openai/gpt-oss-20b",
            latency_ms=1200.0,
        )
        cache.store("Berapa laba bersih BBCA 2024?", sample_resp)

        hit = cache.lookup("berapa laba bersih BBCA 2024?")
        assert hit is not None
        assert hit.cache_hit is True
        assert hit.cache_similarity is not None and hit.cache_similarity >= 0.90
        assert hit.answer == "54.8 triliun IDR"

        stats = cache.stats()
        assert stats["entries"] == 1
        assert stats["hits"] == 1

        # Invalidation must clear cached responses
        cache.clear()
        assert cache.lookup("Berapa laba bersih BBCA 2024?") is None
    finally:
        vs.close()


def test_agent_uses_semantic_cache_and_zero_llm_calls_on_hit():
    cfg = Settings(qdrant_mode="memory", enable_semantic_cache=True)
    warehouse = FinancialWarehouse(db_path=":memory:")
    warehouse.upsert_metrics(get_sample_metrics())
    vs = NarrativeVectorStore(cfg=cfg, use_fastembed=False)
    vs.upsert_chunks(get_sample_narratives())
    mock_llm = CountingMockLLM()
    try:
        agent = VeriFinAgent(
            warehouse=warehouse,
            vector_store=vs,
            llm=mock_llm,  # type: ignore[arg-type]
            cfg=cfg,
        )
        r1 = agent.query("Berapa laba bersih BBCA 2024?")
        calls_after_first = len(mock_llm.calls)
        assert r1.cache_hit is False
        assert calls_after_first == 3  # router + sql + synthesis

        # Second identical query must hit cache with 0 additional LLM calls
        r2 = agent.query("Berapa laba bersih BBCA 2024?")
        assert r2.cache_hit is True
        assert len(mock_llm.calls) == calls_after_first
    finally:
        warehouse.close()
        vs.close()


def test_model_router_fast_strong_and_cross_provider_failover_chain():
    cfg = Settings(
        llm_provider="groq",
        groq_api_key="gsk_fake_test_key",
        groq_model="openai/gpt-oss-120b",
        groq_fast_model="openai/gpt-oss-20b",
        gemini_api_key="AIza_fake_test_key",
        gemini_model="gemini-helium",
        gemini_fast_model="gemini-3.5-flash-lite",
        enable_model_routing=True,
    )
    router = ModelRouter(cfg)

    fast_chain = router.get_candidates(tier="fast")
    assert fast_chain[0].label == "groq:openai/gpt-oss-20b"
    assert fast_chain[1].label == "groq:openai/gpt-oss-120b"
    assert fast_chain[2].label == "gemini:gemini-3.5-flash-lite"

    strong_chain = router.get_candidates(tier="strong")
    assert strong_chain[0].label == "groq:openai/gpt-oss-120b"
    assert strong_chain[1].label == "groq:openai/gpt-oss-20b"
    assert strong_chain[2].label == "gemini:gemini-3.5-flash-lite"


def test_llm_client_auto_failover_on_rpd_limit(monkeypatch):
    cfg = Settings(
        llm_provider="groq",
        groq_api_key="gsk_fake_test_key",
        groq_model="openai/gpt-oss-120b",
        groq_fast_model="openai/gpt-oss-20b",
        gemini_api_key="AIza_fake_test_key",
        gemini_fast_model="gemini-3.5-flash-lite",
    )
    client = FreeLLMClient(cfg=cfg)
    attempted: list[str] = []

    def fake_invoke(
        target: ModelTarget,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        response_model,
        json_mode: bool,
    ) -> str:
        attempted.append(target.label)
        if target.model == "openai/gpt-oss-120b":
            raise RuntimeError("Error code: 429 - Rate limit reached on requests per day (RPD)")
        return "Recovered via fallback!"

    monkeypatch.setattr(client, "_invoke_target", fake_invoke)
    out = client.generate("sys", "user", tier="strong")
    assert out == "Recovered via fallback!"
    assert attempted == ["groq:openai/gpt-oss-120b", "groq:openai/gpt-oss-20b"]
    assert client.last_provider_label == "groq:openai/gpt-oss-20b"
    assert client.last_fallback_used is True


def test_openai_compat_recovers_from_groq_json_validate_400(monkeypatch):
    import openai

    calls: list[dict] = []

    class FakeMsg:
        content = '{"route": "sql", "reasoning": "ok", "companies": ["BBCA"], "fiscal_years": [2024]}'

    class FakeChoice:
        message = FakeMsg()

    class FakeResp:
        choices = (FakeChoice(),)

    class FakeCompletions:
        def create(self, **kwargs):
            calls.append(dict(kwargs))
            if "response_format" in kwargs:
                raise RuntimeError("Error code: 400 - Failed to validate JSON.")
            return FakeResp()

    class FakeChat:
        completions = FakeCompletions()

    class FakeOpenAI:
        def __init__(self, **_kwargs):
            self.chat = FakeChat()

    monkeypatch.setattr(openai, "OpenAI", FakeOpenAI)
    cfg = Settings(llm_provider="groq", groq_api_key="gsk_fake_key")
    client = FreeLLMClient(cfg=cfg)
    raw = client._call_openai_compat(
        provider_name="groq",
        base_url="https://api.groq.com/openai/v1",
        api_key="gsk_fake_key",
        model="openai/gpt-oss-20b",
        system_prompt="sys",
        user_prompt="user",
        temperature=0.0,
        json_mode=True,
    )
    assert '"route": "sql"' in raw
    assert len(calls) == 2
    assert calls[0]["max_tokens"] == 2048
    assert "response_format" in calls[0]
    assert "response_format" not in calls[1]


def test_observability_tracer_records_spans_and_persists_jsonl(tmp_path):
    from verifin.observability.tracer import QueryTracer

    trace_file = tmp_path / "traces.jsonl"
    cfg = Settings(
        qdrant_mode="memory",
        enable_semantic_cache=True,
        enable_tracing=True,
        trace_log_path=trace_file,
    )
    warehouse = FinancialWarehouse(db_path=":memory:")
    warehouse.upsert_metrics(get_sample_metrics())
    vs = NarrativeVectorStore(cfg=cfg, use_fastembed=False)
    vs.upsert_chunks(get_sample_narratives())
    mock_llm = CountingMockLLM()
    try:
        agent = VeriFinAgent(
            warehouse=warehouse,
            vector_store=vs,
            llm=mock_llm,  # type: ignore[arg-type]
            cfg=cfg,
        )
        r1 = agent.query("Berapa laba bersih BBCA 2024?")
        assert r1.trace_id is not None
        span_names_1 = [s.name for s in r1.spans]
        assert "semantic_cache_lookup" in span_names_1
        assert "route_question" in span_names_1
        assert "sql_tool" in span_names_1
        assert "synthesis" in span_names_1

        r2 = agent.query("Berapa laba bersih BBCA 2024?")
        assert r2.cache_hit is True
        assert r2.trace_id is not None and r2.trace_id != r1.trace_id
        assert [s.name for s in r2.spans] == ["semantic_cache_lookup"]

        loaded = QueryTracer.load_recent_traces(log_path=trace_file, limit=10)
        assert len(loaded) == 2
        assert loaded[0]["trace_id"] == r2.trace_id
        assert loaded[0]["cache_hit"] is True
        assert loaded[1]["trace_id"] == r1.trace_id
    finally:
        warehouse.close()
        vs.close()


def test_mcp_tool_service_exposes_safe_sql_rag_and_agent(tmp_path):
    import pytest

    from verifin.mcp_server.server import VeriFinToolService

    cfg = Settings(
        qdrant_mode="memory",
        enable_semantic_cache=False,
        enable_tracing=True,
        trace_log_path=tmp_path / "mcp_traces.jsonl",
    )
    warehouse = FinancialWarehouse(db_path=":memory:")
    warehouse.upsert_metrics(get_sample_metrics())
    vs = NarrativeVectorStore(cfg=cfg, use_fastembed=False)
    vs.upsert_chunks(get_sample_narratives())
    agent = VeriFinAgent(
        warehouse=warehouse,
        vector_store=vs,
        llm=CountingMockLLM(),  # type: ignore[arg-type]
        cfg=cfg,
    )
    svc = VeriFinToolService(warehouse=warehouse, vector_store=vs, agent=agent)
    try:
        companies = svc.list_indexed_companies()
        assert "BBCA" in companies["schema_summary"]

        sql_out = svc.query_financial_warehouse(
            "SELECT company, value FROM financial_metrics "
            "WHERE UPPER(company) = 'BBCA' AND fiscal_year = 2024 AND metric_name = 'net_income'"
        )
        assert sql_out["row_count"] == 1
        assert sql_out["rows"][0]["value"] == 54.8

        # MCP SQL tool must enforce read-only guardrail
        with pytest.raises(ValueError, match="read-only|forbidden"):
            svc.query_financial_warehouse("DROP TABLE financial_metrics")

        rag_out = svc.search_financial_narratives(
            query="cybersecurity risk", company="BBCA", fiscal_year=2024, top_k=2
        )
        assert rag_out["hit_count"] >= 1
        assert rag_out["hits"][0]["company"] == "BBCA"

        ans_out = svc.ask_verifin("Berapa laba bersih BBCA 2024?", use_cache=False)
        assert ans_out["route_used"] == "sql"
        assert ans_out["trace_id"] is not None
    finally:
        warehouse.close()
        vs.close()


