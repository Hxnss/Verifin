"""FastAPI application exposing ingestion and verified Hybrid SQL + RAG query endpoints."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from verifin.agent.orchestrator import VeriFinAgent
from verifin.config import settings
from verifin.ingestion.pdf_parser import parse_pdf_to_chunks
from verifin.ingestion.sample_seed import (
    get_sample_companies,
    get_sample_metrics,
    get_sample_narratives,
)
from verifin.ingestion.sec_fetcher import fetch_sec_financial_metrics, get_sec_company_profile
from verifin.pipelines.quality_gate import run_data_quality_gate
from verifin.pipelines.runner import materialize_gold_marts_sql, run_end_to_end_pipeline
from verifin.schemas import QueryResponse
from verifin.storage.vector_store import NarrativeVectorStore
from verifin.storage.warehouse import FinancialWarehouse


class AppState:
    warehouse: FinancialWarehouse
    vector_store: NarrativeVectorStore
    agent: VeriFinAgent


state = AppState()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.ensure_dirs()
    state.warehouse = FinancialWarehouse()
    state.vector_store = NarrativeVectorStore()
    state.agent = VeriFinAgent(warehouse=state.warehouse, vector_store=state.vector_store)
    yield
    state.warehouse.close()
    state.vector_store.close()


app = FastAPI(
    title="VeriFin — Verified Financial & Regulatory Intelligence Engine",
    version="0.3.0",
    description="Hybrid Text-to-SQL (DuckDB + dbt) + Hybrid RAG (Qdrant) with citations & quality gates.",
    lifespan=lifespan,
)


class QueryRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=3,
        examples=["Bandingkan ROE dan Net Profit Margin 4 bank besar BEI di tahun 2024"],
    )
    use_cache: bool = Field(default=True, description="Set false to bypass semantic cache")


class SECIngestRequest(BaseModel):
    tickers: list[str] = Field(default=["AAPL", "NVDA", "MSFT", "JPM"])
    years: list[int] = Field(default=[2022, 2023, 2024, 2025])


class PDFIngestRequest(BaseModel):
    pdf_path: str
    company: str
    fiscal_year: int
    section: str = "annual_report"


def _invalidate_cache() -> None:
    if state.agent.cache is not None:
        state.agent.cache.clear()


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "llm_provider": settings.llm_provider,
        "model_routing_enabled": settings.enable_model_routing,
        "semantic_cache": state.agent.cache.stats() if state.agent.cache else None,
        "qdrant_mode": settings.qdrant_mode,
        "warehouse_schema": state.warehouse.get_schema_summary(),
    }


@app.get("/cache/stats")
def cache_stats() -> dict:
    if state.agent.cache is None:
        return {"enabled": False}
    return {"enabled": True, **state.agent.cache.stats()}


@app.post("/cache/clear")
def cache_clear() -> dict:
    _invalidate_cache()
    return {"status": "cleared"}


@app.get("/traces")
def recent_traces(limit: int = 25) -> dict:
    """Return recent step-by-step execution traces persisted by QueryTracer."""
    from verifin.observability.tracer import QueryTracer

    traces = QueryTracer.load_recent_traces(limit=max(1, min(limit, 200)))
    return {"count": len(traces), "traces": traces}


@app.get("/quality-check")
def quality_check_endpoint() -> dict:
    """Run deterministic accounting & schema Data Quality Gate on DuckDB."""
    report = run_data_quality_gate(state.warehouse, raise_on_failure=False)
    return report.model_dump()


@app.post("/pipeline/run")
def pipeline_run_endpoint() -> dict:
    """Run idempotent Bronze -> Silver -> Gold -> Quality Gate -> Qdrant Vector Sync."""
    try:
        res = run_end_to_end_pipeline(
            warehouse=state.warehouse,
            vector_store=state.vector_store,
            use_dbt=False,
        )
        return res.model_dump()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/ingest/seed-sample")
def ingest_sample_data() -> dict:
    """Load 8 multi-sector IDX blue-chip companies, 144 metrics & 16 narratives + Gold marts."""
    companies_count = state.warehouse.upsert_companies(get_sample_companies())
    metrics_count = state.warehouse.upsert_metrics(get_sample_metrics())
    materialize_gold_marts_sql(state.warehouse)
    chunks_count = state.vector_store.upsert_chunks(get_sample_narratives())
    _invalidate_cache()
    return {
        "status": "seeded",
        "companies_upserted": companies_count,
        "metrics_upserted": metrics_count,
        "narrative_chunks_upserted": chunks_count,
    }


@app.post("/ingest/sec")
def ingest_sec_filings(req: SECIngestRequest) -> dict:
    """Fetch public 10-K financial metrics directly from SEC EDGAR (no API key required)."""
    total = 0
    details: dict[str, int] = {}
    for ticker in req.tickers:
        try:
            profile = get_sec_company_profile(ticker)
            state.warehouse.upsert_companies([profile])
            metrics = fetch_sec_financial_metrics(ticker, years=req.years)
            count = state.warehouse.upsert_metrics(metrics)
            details[ticker.upper()] = count
            total += count
        except Exception as exc:
            raise HTTPException(
                status_code=400, detail=f"Failed ingesting {ticker}: {exc}"
            ) from exc
    materialize_gold_marts_sql(state.warehouse)
    _invalidate_cache()
    return {"status": "ok", "total_metrics_upserted": total, "by_ticker": details}


@app.post("/ingest/pdf")
def ingest_local_pdf(req: PDFIngestRequest) -> dict:
    """Parse and index a local PDF annual report or regulatory document into Qdrant."""
    try:
        chunks = parse_pdf_to_chunks(
            pdf_path=Path(req.pdf_path),
            company=req.company,
            fiscal_year=req.fiscal_year,
            section=req.section,
        )
        count = state.vector_store.upsert_chunks(chunks)
        _invalidate_cache()
        return {"status": "ok", "chunks_upserted": count, "source": req.pdf_path}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/query", response_model=QueryResponse)
def query_agent(req: QueryRequest) -> QueryResponse:
    """Ask a financial or regulatory question using the Hybrid SQL + RAG Agent."""
    try:
        return state.agent.query(req.question, use_cache=req.use_cache)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
