"""Week 1 unit tests for DuckDB safety, Qdrant hybrid retrieval, and VeriFinAgent routing."""

from __future__ import annotations

from typing import TypeVar

import pytest
from pydantic import BaseModel

from verifin.agent.orchestrator import GeneratedSQL, VeriFinAgent
from verifin.config import Settings
from verifin.ingestion.sample_seed import get_sample_metrics, get_sample_narratives
from verifin.schemas import RouteDecision
from verifin.storage.vector_store import NarrativeVectorStore
from verifin.storage.warehouse import FinancialWarehouse

T = TypeVar("T", bound=BaseModel)


class MockLLMClient:
    """Deterministic mock LLM so CI tests run offline with zero API cost."""

    provider = "mock"
    model_name = "mock-v1"

    def generate(self, system_prompt: str, user_prompt: str, temperature: float = 0.0) -> str:
        return "Berdasarkan data terverifikasi, laba bersih BBCA 2024 adalah 54.8 IDR_TRILLION [BBCA_Annual_Report_2024.pdf, p. 45]."

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        temperature: float = 0.0,
    ) -> T:
        if response_model is RouteDecision:
            if "resep" in user_prompt.lower() or "cuaca" in user_prompt.lower():
                return RouteDecision(route="abstain", reasoning="Out of domain")  # type: ignore[return-value]
            if "risiko" in user_prompt.lower() or "strategi" in user_prompt.lower():
                return RouteDecision(
                    route="rag",
                    reasoning="Qualitative risk/strategy question",
                    companies=["BBCA"],
                    fiscal_years=[2024],
                )  # type: ignore[return-value]
            return RouteDecision(
                route="hybrid",
                reasoning="Requires exact numbers and context",
                companies=["BBCA"],
                fiscal_years=[2023, 2024],
            )  # type: ignore[return-value]
        if response_model is GeneratedSQL:
            return GeneratedSQL(
                sql=(
                    "SELECT company, fiscal_year, metric_name, value, unit, source_doc, source_page "
                    "FROM financial_metrics "
                    "WHERE UPPER(company) = 'BBCA' AND LOWER(metric_name) = 'net_income' "
                    "ORDER BY fiscal_year"
                ),
                explanation="Fetch BBCA net income across fiscal years",
            )  # type: ignore[return-value]
        raise ValueError(f"Unexpected response_model: {response_model}")


@pytest.fixture
def test_agent():
    warehouse = FinancialWarehouse(db_path=":memory:")
    warehouse.upsert_metrics(get_sample_metrics())

    cfg = Settings(qdrant_mode="memory")
    vector_store = NarrativeVectorStore(cfg=cfg, use_fastembed=False)
    vector_store.upsert_chunks(get_sample_narratives())

    agent = VeriFinAgent(
        warehouse=warehouse,
        vector_store=vector_store,
        llm=MockLLMClient(),  # type: ignore[arg-type]
    )
    yield agent, warehouse, vector_store
    warehouse.close()
    vector_store.close()


def test_warehouse_idempotent_upsert_and_sql_guardrail(test_agent):
    _, warehouse, _ = test_agent
    # Upserting the same metrics again must not create duplicates
    warehouse.upsert_metrics(get_sample_metrics())
    rows = warehouse.execute_readonly_sql("SELECT COUNT(*) AS cnt FROM financial_metrics")
    assert rows[0]["cnt"] == len(get_sample_metrics())

    # Guardrail must block destructive SQL
    with pytest.raises(ValueError, match="read-only|forbidden"):
        warehouse.execute_readonly_sql("DROP TABLE financial_metrics")
    with pytest.raises(ValueError, match="Multiple SQL statements"):
        warehouse.execute_readonly_sql("SELECT 1; DROP TABLE financial_metrics")


def test_vector_store_hybrid_search_with_metadata_filter(test_agent):
    _, _, vector_store = test_agent
    hits = vector_store.hybrid_search(
        query="cybersecurity threats and interest rate risk",
        top_k=2,
        companies=["BBCA"],
        fiscal_years=[2024],
    )
    assert len(hits) >= 1
    assert hits[0]["company"] == "BBCA"
    assert hits[0]["page_number"] == 89


def test_agent_hybrid_query_returns_sql_and_citations(test_agent):
    agent, _, _ = test_agent
    res = agent.query("Berapa laba bersih BBCA tahun 2024 dan apa pendorongnya?")
    assert res.route_used == "hybrid"
    assert not res.abstained
    assert res.sql_query is not None
    assert res.sql_result is not None and len(res.sql_result) == 2
    assert any(c.source_doc == "BBCA_Annual_Report_2024.pdf" for c in res.citations)


def test_agent_abstains_on_out_of_scope_query(test_agent):
    agent, _, _ = test_agent
    res = agent.query("Berikan resep nasi goreng spesial")
    assert res.route_used == "abstain"
    assert res.abstained is True
    assert res.sql_query is None


def test_parse_structured_json_unwraps_properties_and_fences():
    from verifin.llm import parse_structured_json

    wrapped = (
        '```json\n{"properties": {"route": "sql", "reasoning": "Exact net income lookup", '
        '"companies": ["BBCA"], "fiscal_years": [2024]}}\n```'
    )
    parsed = parse_structured_json(wrapped, RouteDecision)
    assert parsed.route == "sql"
    assert parsed.companies == ["BBCA"]
    assert parsed.fiscal_years == [2024]

    with_prose = (
        'Sure! Here is the JSON:\n'
        '{"route": "rag", "reasoning": "Risk question", "companies": ["BBRI"], "fiscal_years": [2024]}'
    )
    parsed2 = parse_structured_json(with_prose, RouteDecision)
    assert parsed2.route == "rag"
    assert parsed2.companies == ["BBRI"]

