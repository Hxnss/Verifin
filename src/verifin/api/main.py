"""FastAPI application serving VeriFin Web Studio UI and verified Hybrid SQL + RAG endpoints."""

from __future__ import annotations

import json
import re
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from verifin.agent.orchestrator import VeriFinAgent
from verifin.config import settings
from verifin.ingestion.pdf_parser import parse_pdf_to_chunks
from verifin.ingestion.sample_seed import (
    get_sample_companies,
    get_sample_metrics,
    get_sample_narratives,
)
from verifin.ingestion.sec_fetcher import (
    TICKER_TO_CIK,
    fetch_sec_financial_metrics,
    get_global_sec_narratives,
    get_sec_company_profile,
)
from verifin.pipelines.manifest import IngestionManifest, compute_bytes_hash
from verifin.pipelines.quality_gate import run_data_quality_gate
from verifin.pipelines.runner import materialize_gold_marts_sql, run_end_to_end_pipeline
from verifin.schemas import QueryResponse
from verifin.storage.vector_store import NarrativeVectorStore
from verifin.storage.warehouse import FinancialWarehouse

STATIC_DIR = Path(__file__).resolve().parent / "static"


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
    version="0.5.0",
    description="Hybrid Text-to-SQL (DuckDB + dbt) + Hybrid RAG (Qdrant) with citations & quality gates.",
    lifespan=lifespan,
)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class QueryRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=3,
        examples=["Bandingkan ROE dan Net Profit Margin 4 bank besar BEI di tahun 2024"],
    )
    use_cache: bool = Field(default=True, description="Set false to bypass semantic cache")
    history: list[dict[str, str]] = Field(
        default_factory=list,
        description="Optional recent conversation turns for multi-turn follow-up resolution",
    )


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


def _ensure_gold_marts_ready() -> bool:
    """Materialize Gold marts on demand if metrics exist but mart tables are absent."""
    cnt = state.warehouse.execute_readonly_sql("SELECT COUNT(*) AS cnt FROM financial_metrics")
    if not cnt or int(cnt[0]["cnt"]) == 0:
        return False
    existing = {
        r["table_name"]
        for r in state.warehouse.execute_readonly_sql(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main'"
        )
    }
    if "mart_financial_ratios" not in existing or "mart_sector_benchmarks" not in existing:
        materialize_gold_marts_sql(state.warehouse)
    return True


@app.get("/", include_in_schema=False)
def serve_web_studio() -> FileResponse:
    """Serve the interactive VeriFin Web Studio single-page interface."""
    index_path = STATIC_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Web Studio frontend assets not found.")
    return FileResponse(index_path)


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


@app.get("/api/overview")
def api_overview() -> dict:
    """Live summary for VeriFin Web Studio Overview & Navigation badges."""
    companies = state.warehouse.execute_readonly_sql(
        """
        SELECT company, company_name, sector, exchange, currency
        FROM dim_companies
        ORDER BY exchange, sector, company
        """
    )
    metrics_cnt_rows = state.warehouse.execute_readonly_sql(
        "SELECT COUNT(*) AS cnt, COUNT(DISTINCT company) AS cos FROM financial_metrics"
    )
    metrics_rows = int(metrics_cnt_rows[0]["cnt"]) if metrics_cnt_rows else 0
    metrics_companies = int(metrics_cnt_rows[0]["cos"]) if metrics_cnt_rows else 0

    ingested_tickers = {
        r["company"]
        for r in state.warehouse.execute_readonly_sql(
            "SELECT DISTINCT company FROM financial_metrics"
        )
    }
    supported_sec = [
        {
            "ticker": ticker,
            "company_name": meta[1],
            "sector": meta[2],
            "exchange": meta[3],
            "ingested": ticker in ingested_tickers,
        }
        for ticker, meta in TICKER_TO_CIK.items()
    ]

    quality_report = run_data_quality_gate(state.warehouse, raise_on_failure=False).model_dump()
    manifest_entries = IngestionManifest(state.warehouse).list_entries()
    cache_info = (
        {"enabled": True, **state.agent.cache.stats()}
        if state.agent.cache is not None
        else {"enabled": False, "entries": 0, "hits": 0, "misses": 0, "hit_rate_pct": 0.0}
    )

    sectors = sorted({c["sector"] for c in companies if c.get("sector")})
    exchanges = sorted({c["exchange"] for c in companies if c.get("exchange")})

    return {
        "counts": {
            "companies": max(len(companies), metrics_companies),
            "sectors": len(sectors),
            "metrics_rows": metrics_rows,
            "exchanges": len(exchanges),
            "manifest_entries": len(manifest_entries),
        },
        "companies": companies,
        "sectors": sectors,
        "exchanges": exchanges,
        "supported_sec_tickers": supported_sec,
        "llm": {
            "provider": settings.llm_provider,
            "model_routing_enabled": settings.enable_model_routing,
            "groq_fast": settings.groq_fast_model,
            "groq_strong": settings.groq_model,
            "gemini_fast": settings.gemini_fast_model,
            "gemini_strong": settings.gemini_model,
        },
        "cache": cache_info,
        "quality_gate": quality_report,
        "schema_summary": state.warehouse.get_schema_summary(),
    }


@app.get("/api/market/ratios")
def api_market_ratios() -> dict:
    """Return Gold mart_financial_ratios and mart_sector_benchmarks for interactive charts."""
    if not _ensure_gold_marts_ready():
        return {
            "ratios": [],
            "sectors": [],
            "available_years": [],
            "available_sectors": [],
            "available_exchanges": [],
        }

    ratios = state.warehouse.execute_readonly_sql(
        """
        SELECT
            company,
            company_name,
            sector,
            exchange,
            unit,
            CASE WHEN UPPER(unit) LIKE 'USD%' THEN 'USD' ELSE 'IDR' END AS currency,
            fiscal_year,
            revenue,
            net_income,
            operating_income,
            total_assets,
            total_liabilities,
            stockholders_equity,
            net_profit_margin_pct,
            operating_margin_pct,
            roe_pct,
            roa_pct,
            debt_to_equity_ratio,
            net_income_yoy_growth_pct,
            revenue_yoy_growth_pct
        FROM mart_financial_ratios
        ORDER BY fiscal_year DESC, exchange, company
        """,
        max_rows=500,
    )
    sectors = state.warehouse.execute_readonly_sql(
        """
        SELECT
            sector,
            exchange,
            unit,
            CASE WHEN UPPER(unit) LIKE 'USD%' THEN 'USD' ELSE 'IDR' END AS currency,
            fiscal_year,
            company_count,
            total_sector_revenue,
            total_sector_net_income,
            avg_operating_margin_pct,
            avg_net_profit_margin_pct,
            avg_roe_pct,
            avg_revenue_yoy_growth_pct,
            avg_net_income_yoy_growth_pct
        FROM mart_sector_benchmarks
        ORDER BY fiscal_year DESC, avg_roe_pct DESC NULLS LAST
        """,
        max_rows=200,
    )

    available_years = sorted({int(r["fiscal_year"]) for r in ratios}, reverse=True)
    available_sectors = sorted({str(r["sector"]) for r in ratios if r.get("sector")})
    available_exchanges = sorted({str(r["exchange"]) for r in ratios if r.get("exchange")})

    return {
        "ratios": ratios,
        "sectors": sectors,
        "available_years": available_years,
        "available_sectors": available_sectors,
        "available_exchanges": available_exchanges,
    }


@app.get("/api/manifest")
def api_manifest() -> dict:
    """Return SHA-256 idempotent ingestion manifest history."""
    entries = IngestionManifest(state.warehouse).list_entries()
    return {"count": len(entries), "entries": entries}


@app.get("/api/evals/latest")
def api_evals_latest() -> dict:
    """Return latest saved Golden Eval report plus documented engineering iteration history."""
    eval_dir = Path("data/evals")
    latest_file: str | None = None
    latest_report: dict | None = None
    if eval_dir.exists():
        files = sorted(eval_dir.glob("*.json"), reverse=True)
        if files:
            latest_file = files[0].name
            try:
                latest_report = json.loads(files[0].read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                latest_report = None

    return {
        "latest_file": latest_file,
        "latest_report": latest_report,
        "milestones": [
            {
                "version": "v0.1 Baseline",
                "pass_rate_pct": 83.33,
                "passed": "10/12",
                "note": "Initial Hybrid SQL + RAG Agent",
            },
            {
                "version": "v0.2 Hardened SQL",
                "pass_rate_pct": 91.67,
                "passed": "11/12",
                "note": "Self-Healing DuckDB SQL + Provenance Fallback + Anti-LIMIT-1",
            },
            {
                "version": "v0.3 Verified Production",
                "pass_rate_pct": 100.0,
                "passed": "12/12",
                "note": "YoY Base Selection + Semantic Cache (13.5 ms p95) + 18 Multi-Sector Cases",
            },
        ],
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
    """Load 20 multi-sector IDX blue-chip companies, 360 metrics & 60 narratives + Gold marts."""
    companies_count = state.warehouse.upsert_companies(get_sample_companies())
    metrics_count = state.warehouse.upsert_metrics(get_sample_metrics())
    materialize_gold_marts_sql(state.warehouse)
    all_narratives = [*get_sample_narratives(), *get_global_sec_narratives()]
    chunks_count = state.vector_store.upsert_chunks(all_narratives)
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
    ingested_upper: set[str] = set()
    for ticker in req.tickers:
        try:
            profile = get_sec_company_profile(ticker)
            state.warehouse.upsert_companies([profile])
            metrics = fetch_sec_financial_metrics(ticker, years=req.years)
            count = state.warehouse.upsert_metrics(metrics)
            sym = ticker.upper()
            details[sym] = count
            ingested_upper.add(sym)
            total += count
        except Exception as exc:
            raise HTTPException(
                status_code=400, detail=f"Failed ingesting {ticker}: {exc}"
            ) from exc
    materialize_gold_marts_sql(state.warehouse)
    # Also sync matching curated 10-K narratives into Qdrant for Hybrid queries on global US stocks
    matching_narratives = [
        n for n in get_global_sec_narratives() if n.company.upper() in ingested_upper
    ]
    if matching_narratives:
        state.vector_store.upsert_chunks(matching_narratives)
    _invalidate_cache()
    return {
        "status": "ok",
        "total_metrics_upserted": total,
        "narratives_synced": len(matching_narratives),
        "by_ticker": details,
    }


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


@app.post("/api/upload-pdf")
async def upload_pdf_endpoint(
    file: Annotated[UploadFile, File(...)],
    company: Annotated[str, Form(...)],
    fiscal_year: Annotated[int, Form(...)] = 2024,
    section: Annotated[str, Form(...)] = "annual_report",
) -> dict:
    """Upload a PDF from the browser, hash with SHA-256, chunk by page, and index into Qdrant."""
    orig_name = Path(file.filename or "document.pdf").name
    if not orig_name.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Hanya file berformat .pdf yang didukung.")

    payload = await file.read()
    if not payload:
        raise HTTPException(status_code=400, detail="File PDF kosong.")
    if len(payload) > 25 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Ukuran file maksimal 25 MB.")

    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", orig_name)
    file_hash = compute_bytes_hash(payload)
    manifest = IngestionManifest(state.warehouse)
    source_id = f"pdf:{safe_name}"

    if not manifest.has_changed(source_id, file_hash):
        return {
            "status": "skipped",
            "filename": safe_name,
            "sha256": file_hash,
            "chunks_upserted": 0,
            "company": company.upper().strip(),
            "fiscal_year": fiscal_year,
            "message": "Hash SHA-256 identik — dokumen sudah terindeks sebelumnya.",
        }

    raw_dir = settings.data_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    saved_path = raw_dir / safe_name
    saved_path.write_bytes(payload)

    try:
        chunks = parse_pdf_to_chunks(
            pdf_path=saved_path,
            company=company.upper().strip(),
            fiscal_year=fiscal_year,
            section=section.strip() or "annual_report",
        )
        if not chunks:
            raise HTTPException(
                status_code=400,
                detail="Tidak ada teks yang dapat diekstrak dari PDF (mungkin hasil scan gambar).",
            )
        count = state.vector_store.upsert_chunks(chunks)
        manifest.record(
            source_id=source_id,
            source_type="pdf_upload",
            sha256_hash=file_hash,
            row_count=count,
            status="synced",
        )
        _invalidate_cache()
        return {
            "status": "synced",
            "filename": safe_name,
            "sha256": file_hash,
            "chunks_upserted": count,
            "company": company.upper().strip(),
            "fiscal_year": fiscal_year,
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Gagal memproses PDF: {exc}") from exc


@app.post("/query", response_model=QueryResponse)
def query_agent(req: QueryRequest) -> QueryResponse:
    """Ask a financial or regulatory question using the Hybrid SQL + RAG Agent."""
    try:
        return state.agent.query(
            req.question,
            use_cache=req.use_cache,
            history=req.history,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
