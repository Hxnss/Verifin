"""Idempotent end-to-end AI-Ready Data Pipeline runner (SHA-256 -> dbt/Gold -> Quality Gate -> Qdrant)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from pydantic import BaseModel, Field

from verifin.cache.semantic_cache import SemanticCache
from verifin.config import Settings, settings
from verifin.ingestion.pdf_parser import parse_pdf_to_chunks
from verifin.ingestion.sample_seed import (
    get_sample_companies,
    get_sample_metrics,
    get_sample_narratives,
)
from verifin.pipelines.manifest import (
    IngestionManifest,
    compute_bytes_hash,
    compute_file_hash,
)
from verifin.pipelines.quality_gate import QualityGateReport, run_data_quality_gate
from verifin.schemas import NarrativeChunk
from verifin.storage.vector_store import NarrativeVectorStore
from verifin.storage.warehouse import FinancialWarehouse


class PipelineRunResult(BaseModel):
    """Structured audit summary of an idempotent VeriFin pipeline execution."""

    idx_seed_skipped: bool = False
    metrics_upserted: int = 0
    companies_upserted: int = 0
    pdfs_processed: list[str] = Field(default_factory=list)
    pdfs_skipped: list[str] = Field(default_factory=list)
    dbt_mode: str = "native_duckdb"
    quality_gate: QualityGateReport
    chunks_synced_to_qdrant: int = 0
    cache_invalidated: bool = False


def materialize_gold_marts_sql(warehouse: FinancialWarehouse) -> None:
    """Materialize Silver & Gold Medallion views/tables directly in DuckDB (dbt-equivalent SQL)."""
    conn = warehouse.connection
    with warehouse.lock:
        conn.execute(
            """
            CREATE OR REPLACE VIEW stg_financial_metrics AS
            SELECT
                UPPER(TRIM(f.company)) AS company,
                COALESCE(TRIM(d.company_name), TRIM(f.company_name)) AS company_name,
                COALESCE(TRIM(d.sector), 'Other') AS sector,
                COALESCE(UPPER(TRIM(d.exchange)), 'UNKNOWN') AS exchange,
                CAST(f.fiscal_year AS INTEGER) AS fiscal_year,
                UPPER(TRIM(f.fiscal_period)) AS fiscal_period,
                LOWER(TRIM(f.metric_name)) AS metric_name,
                CAST(f.value AS DOUBLE) AS metric_value,
                UPPER(TRIM(f.unit)) AS unit,
                f.source_doc,
                f.source_page
            FROM main.financial_metrics AS f
            LEFT JOIN main.dim_companies AS d
                ON UPPER(TRIM(f.company)) = UPPER(TRIM(d.company))
            WHERE f.value IS NOT NULL;
            """
        )
        conn.execute(
            """
            CREATE OR REPLACE TABLE mart_financial_ratios AS
            WITH pivoted AS (
                SELECT
                    company, company_name, sector, exchange, fiscal_year, unit,
                    MAX(CASE WHEN metric_name = 'revenue' THEN metric_value END) AS revenue,
                    MAX(CASE WHEN metric_name = 'operating_income' THEN metric_value END) AS operating_income,
                    MAX(CASE WHEN metric_name = 'net_income' THEN metric_value END) AS net_income,
                    MAX(CASE WHEN metric_name = 'total_assets' THEN metric_value END) AS total_assets,
                    MAX(CASE WHEN metric_name = 'total_liabilities' THEN metric_value END) AS total_liabilities,
                    MAX(CASE WHEN metric_name = 'stockholders_equity' THEN metric_value END) AS stockholders_equity
                FROM stg_financial_metrics
                WHERE fiscal_period = 'FY'
                GROUP BY company, company_name, sector, exchange, fiscal_year, unit
            ),
            with_lag AS (
                SELECT
                    *,
                    LAG(revenue) OVER (PARTITION BY company, unit ORDER BY fiscal_year) AS prev_revenue,
                    LAG(net_income) OVER (PARTITION BY company, unit ORDER BY fiscal_year) AS prev_net_income
                FROM pivoted
            )
            SELECT
                company, company_name, sector, exchange, fiscal_year, unit,
                revenue, operating_income, net_income,
                total_assets, total_liabilities, stockholders_equity,
                CASE WHEN revenue IS NOT NULL AND revenue <> 0 AND operating_income IS NOT NULL
                     THEN ROUND((operating_income / revenue) * 100.0, 2) END AS operating_margin_pct,
                CASE WHEN revenue IS NOT NULL AND revenue <> 0 AND net_income IS NOT NULL
                     THEN ROUND((net_income / revenue) * 100.0, 2) END AS net_profit_margin_pct,
                CASE WHEN stockholders_equity IS NOT NULL AND stockholders_equity <> 0 AND net_income IS NOT NULL
                     THEN ROUND((net_income / stockholders_equity) * 100.0, 2) END AS roe_pct,
                CASE WHEN total_assets IS NOT NULL AND total_assets <> 0 AND net_income IS NOT NULL
                     THEN ROUND((net_income / total_assets) * 100.0, 2) END AS roa_pct,
                CASE WHEN stockholders_equity IS NOT NULL AND stockholders_equity <> 0 AND total_liabilities IS NOT NULL
                     THEN ROUND(total_liabilities / stockholders_equity, 2) END AS debt_to_equity_ratio,
                CASE WHEN prev_revenue IS NOT NULL AND prev_revenue <> 0 AND revenue IS NOT NULL
                     THEN ROUND(((revenue - prev_revenue) / prev_revenue) * 100.0, 2) END AS revenue_yoy_growth_pct,
                CASE WHEN prev_net_income IS NOT NULL AND prev_net_income <> 0 AND net_income IS NOT NULL
                     THEN ROUND(((net_income - prev_net_income) / prev_net_income) * 100.0, 2) END AS net_income_yoy_growth_pct
            FROM with_lag
            ORDER BY sector, company, fiscal_year;
            """
        )
        conn.execute(
            """
            CREATE OR REPLACE TABLE mart_sector_benchmarks AS
            SELECT
                sector,
                exchange,
                fiscal_year,
                unit,
                COUNT(DISTINCT company) AS company_count,
                ROUND(SUM(revenue), 2) AS total_sector_revenue,
                ROUND(SUM(net_income), 2) AS total_sector_net_income,
                ROUND(AVG(operating_margin_pct), 2) AS avg_operating_margin_pct,
                ROUND(AVG(net_profit_margin_pct), 2) AS avg_net_profit_margin_pct,
                ROUND(AVG(roe_pct), 2) AS avg_roe_pct,
                ROUND(AVG(revenue_yoy_growth_pct), 2) AS avg_revenue_yoy_growth_pct,
                ROUND(AVG(net_income_yoy_growth_pct), 2) AS avg_net_income_yoy_growth_pct
            FROM mart_financial_ratios
            GROUP BY sector, exchange, fiscal_year, unit
            ORDER BY fiscal_year DESC, avg_roe_pct DESC;
            """
        )


def run_dbt_if_available(dbt_dir: Path, duckdb_path: Path) -> bool:
    """Run `dbt run` and `dbt test` when dbt-core + dbt-duckdb are installed."""
    dbt_bin = shutil.which("dbt")
    if not dbt_bin or not (dbt_dir / "dbt_project.yml").exists():
        return False

    profiles_path = dbt_dir / "profiles.yml"
    if not profiles_path.exists():
        profiles_path.write_text(
            "verifin_duckdb:\n"
            "  target: dev\n"
            "  outputs:\n"
            "    dev:\n"
            "      type: duckdb\n"
            f"      path: {duckdb_path.resolve().as_posix()}\n"
            "      threads: 4\n",
            encoding="utf-8",
        )

    for cmd in ([dbt_bin, "run", "--profiles-dir", "."], [dbt_bin, "test", "--profiles-dir", "."]):
        proc = subprocess.run(cmd, cwd=str(dbt_dir), capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise RuntimeError(
                f"dbt command {' '.join(cmd)} failed:\n{proc.stdout}\n{proc.stderr}"
            )
    return True


def _infer_pdf_metadata(pdf_path: Path) -> tuple[str, int]:
    """Infer (company, fiscal_year) from filename like BBCA_AR_2024.pdf or fallback safely."""
    parts = pdf_path.stem.replace("-", "_").split("_")
    company = parts[0].upper() if parts else "DOC"
    year = 2024
    for part in parts:
        if part.isdigit() and 1995 <= int(part) <= 2035:
            year = int(part)
            break
    return company, year


def run_end_to_end_pipeline(
    warehouse: FinancialWarehouse,
    vector_store: NarrativeVectorStore,
    cfg: Settings | None = None,
    raw_dir: Path | None = None,
    use_dbt: bool = True,
) -> PipelineRunResult:
    """Execute idempotent Bronze -> Silver -> Gold -> Quality Gate -> Qdrant Vector Sync."""
    active_cfg = cfg or settings
    manifest = IngestionManifest(warehouse)
    raw_folder = raw_dir or (active_cfg.data_dir / "raw")

    companies = get_sample_companies()
    metrics = get_sample_metrics()
    from verifin.ingestion.sec_fetcher import get_global_sec_narratives

    narratives = [*get_sample_narratives(), *get_global_sec_narratives()]

    # 1. Idempotent SHA-256 check on built-in multi-sector IDX + global 10-K narrative seed
    seed_payload = json.dumps(
        {
            "companies": [c.model_dump() for c in companies],
            "metrics": [m.model_dump() for m in metrics],
            "narratives": [n.model_dump() for n in narratives],
        },
        sort_keys=True,
    ).encode("utf-8")
    seed_hash = compute_bytes_hash(seed_payload)
    seed_source_id = "builtin:idx_multi_sector_seed"

    pending_chunks: list[NarrativeChunk] = []
    idx_skipped = True
    companies_upserted = 0
    metrics_upserted = 0

    if manifest.has_changed(seed_source_id, seed_hash):
        idx_skipped = False
        companies_upserted = warehouse.upsert_companies(companies)
        metrics_upserted = warehouse.upsert_metrics(metrics)
        pending_chunks.extend(narratives)

    # 2. Scan data/raw/*.pdf idempotently via SHA-256 file hash
    pdfs_processed: list[str] = []
    pdfs_skipped: list[str] = []
    pending_pdf_records: list[tuple[str, str, int]] = []

    if raw_folder.exists():
        for pdf_file in sorted(raw_folder.glob("*.pdf")):
            file_hash = compute_file_hash(pdf_file)
            source_id = f"pdf:{pdf_file.name}"
            if not manifest.has_changed(source_id, file_hash):
                pdfs_skipped.append(pdf_file.name)
                continue
            comp, fy = _infer_pdf_metadata(pdf_file)
            pdf_chunks = parse_pdf_to_chunks(pdf_file, company=comp, fiscal_year=fy)
            pending_chunks.extend(pdf_chunks)
            pdfs_processed.append(pdf_file.name)
            pending_pdf_records.append((source_id, file_hash, len(pdf_chunks)))

    # 3. Enforce Data Quality Gate BEFORE syncing vectors to Qdrant!
    quality_report = run_data_quality_gate(warehouse, raise_on_failure=True)

    # 4. Materialize Silver & Gold Medallion marts (dbt if installed & file-backed DB, else DuckDB SQL)
    dbt_mode = "native_duckdb"
    dbt_dir = Path("dbt_verifin")
    if use_dbt and warehouse.db_path != ":memory:" and shutil.which("dbt") and (dbt_dir / "dbt_project.yml").exists():
        # Release DuckDB file lock temporarily for external dbt subprocess, then reconnect
        db_file = Path(warehouse.db_path)
        warehouse.close()
        try:
            ran = run_dbt_if_available(dbt_dir=dbt_dir, duckdb_path=db_file)
            if ran:
                dbt_mode = "dbt_core"
        finally:
            warehouse._conn = __import__("duckdb").connect(str(db_file))
            manifest = IngestionManifest(warehouse)
    else:
        materialize_gold_marts_sql(warehouse)

    # 5. Sync pending narrative chunks to Qdrant ONLY after Quality Gate & marts succeeded
    chunks_synced = 0
    cache_invalidated = False
    if pending_chunks:
        chunks_synced = vector_store.upsert_chunks(pending_chunks)
        if active_cfg.enable_semantic_cache:
            SemanticCache(vector_store=vector_store, cfg=active_cfg).clear()
            cache_invalidated = True

    # 6. Commit SHA-256 manifest entries ONLY after end-to-end success
    if not idx_skipped:
        manifest.record(
            source_id=seed_source_id,
            source_type="idx_seed",
            sha256_hash=seed_hash,
            row_count=metrics_upserted,
            status="synced",
        )
    for source_id, file_hash, chunk_cnt in pending_pdf_records:
        manifest.record(
            source_id=source_id,
            source_type="pdf",
            sha256_hash=file_hash,
            row_count=chunk_cnt,
            status="synced",
        )

    return PipelineRunResult(
        idx_seed_skipped=idx_skipped,
        metrics_upserted=metrics_upserted,
        companies_upserted=companies_upserted,
        pdfs_processed=pdfs_processed,
        pdfs_skipped=pdfs_skipped,
        dbt_mode=dbt_mode,
        quality_gate=quality_report,
        chunks_synced_to_qdrant=chunks_synced,
        cache_invalidated=cache_invalidated,
    )
