"""Dagster Asset-Based AI-Ready Data Pipeline (Week 3).

Launch Dagster Asset Lineage UI:
    pip install -e ".[data-eng]"
    dagster dev -m verifin.pipelines.assets
"""

from __future__ import annotations

import json
from pathlib import Path

from verifin.cache.semantic_cache import SemanticCache
from verifin.config import settings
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
from verifin.pipelines.quality_gate import run_data_quality_gate
from verifin.pipelines.runner import (
    _infer_pdf_metadata,
    materialize_gold_marts_sql,
    run_dbt_if_available,
)
from verifin.storage.vector_store import NarrativeVectorStore
from verifin.storage.warehouse import FinancialWarehouse

try:
    from dagster import Definitions, MaterializeResult, MetadataValue, asset
except ImportError as exc:  # pragma: no cover - optional extra
    raise ImportError(
        "Dagster belum terinstall. Jalankan: pip install -e '.[data-eng]'"
    ) from exc


@asset(group_name="bronze", description="Scan built-in 8 IDX blue-chip companies & data/raw/*.pdf.")
def bronze_idx_and_raw_files() -> dict:
    """Bronze asset: discover structured datasets & local PDFs with SHA-256 hashes."""
    settings.ensure_dirs()
    companies = get_sample_companies()
    metrics = get_sample_metrics()
    narratives = get_sample_narratives()

    seed_hash = compute_bytes_hash(
        json.dumps(
            {
                "companies": [c.model_dump() for c in companies],
                "metrics": [m.model_dump() for m in metrics],
                "narratives": [n.model_dump() for n in narratives],
            },
            sort_keys=True,
        ).encode("utf-8")
    )

    raw_dir = settings.data_dir / "raw"
    pdf_files = [
        {"path": str(p), "name": p.name, "sha256": compute_file_hash(p)}
        for p in sorted(raw_dir.glob("*.pdf"))
    ] if raw_dir.exists() else []

    return {
        "seed_hash": seed_hash,
        "company_count": len(companies),
        "metric_count": len(metrics),
        "narrative_count": len(narratives),
        "pdf_files": pdf_files,
    }


@asset(
    group_name="silver",
    description="Idempotently upsert Star Schema dim_companies & financial_metrics into DuckDB.",
)
def silver_structured_warehouse(bronze_idx_and_raw_files: dict) -> MaterializeResult:
    """Silver asset: skip unchanged SHA-256 seed or upsert Star Schema facts into DuckDB."""
    warehouse = FinancialWarehouse()
    try:
        manifest = IngestionManifest(warehouse)
        seed_id = "builtin:idx_multi_sector_seed"
        seed_hash = bronze_idx_and_raw_files["seed_hash"]

        if not manifest.has_changed(seed_id, seed_hash):
            return MaterializeResult(
                metadata={
                    "status": "skipped_unchanged_sha256",
                    "sha256": seed_hash[:12],
                }
            )

        c_cnt = warehouse.upsert_companies(get_sample_companies())
        m_cnt = warehouse.upsert_metrics(get_sample_metrics())
        return MaterializeResult(
            metadata={
                "status": "upserted",
                "companies_upserted": MetadataValue.int(c_cnt),
                "metrics_upserted": MetadataValue.int(m_cnt),
                "sha256": seed_hash[:12],
            }
        )
    finally:
        warehouse.close()


@asset(
    group_name="gold",
    deps=[silver_structured_warehouse],
    description="Build Silver/Gold Medallion marts (mart_financial_ratios & mart_sector_benchmarks).",
)
def gold_dbt_financial_marts() -> MaterializeResult:
    """Gold asset: execute dbt run/test or native DuckDB Gold materialization."""
    dbt_dir = Path("dbt_verifin")
    mode = "dbt_core"
    ran_dbt = run_dbt_if_available(dbt_dir=dbt_dir, duckdb_path=settings.duckdb_path)
    if not ran_dbt:
        mode = "native_duckdb"
        warehouse = FinancialWarehouse()
        try:
            materialize_gold_marts_sql(warehouse)
        finally:
            warehouse.close()

    return MaterializeResult(metadata={"materialization_mode": mode})


@asset(
    group_name="quality",
    deps=[gold_dbt_financial_marts],
    description="Enforce accounting & schema contracts (Assets = Liabilities + Equity, rev > 0).",
)
def data_quality_gate() -> MaterializeResult:
    """Quality Gate asset: raises DataQualityGateError to block corrupted data from Qdrant."""
    warehouse = FinancialWarehouse()
    try:
        report = run_data_quality_gate(warehouse, raise_on_failure=True)
        return MaterializeResult(
            metadata={
                "passed": report.passed,
                "total_checks": MetadataValue.int(report.total_checks),
                "checks": MetadataValue.json([c.model_dump() for c in report.checks]),
            }
        )
    finally:
        warehouse.close()


@asset(
    group_name="gold",
    deps=[data_quality_gate],
    description="Sync verified narrative chunks to Qdrant & invalidate stale SemanticCache.",
)
def gold_qdrant_vector_sync(bronze_idx_and_raw_files: dict) -> MaterializeResult:
    """Vector Sync asset: runs ONLY after Data Quality Gate passes."""
    warehouse = FinancialWarehouse()
    vector_store = NarrativeVectorStore()
    try:
        manifest = IngestionManifest(warehouse)
        seed_id = "builtin:idx_multi_sector_seed"
        seed_hash = bronze_idx_and_raw_files["seed_hash"]

        chunks_to_sync = []
        seed_changed = manifest.has_changed(seed_id, seed_hash)
        if seed_changed:
            chunks_to_sync.extend(get_sample_narratives())

        pdf_records: list[tuple[str, str, int]] = []
        for pdf_meta in bronze_idx_and_raw_files["pdf_files"]:
            src_id = f"pdf:{pdf_meta['name']}"
            if manifest.has_changed(src_id, pdf_meta["sha256"]):
                pdf_path = Path(pdf_meta["path"])
                comp, fy = _infer_pdf_metadata(pdf_path)
                parsed = parse_pdf_to_chunks(pdf_path, company=comp, fiscal_year=fy)
                chunks_to_sync.extend(parsed)
                pdf_records.append((src_id, pdf_meta["sha256"], len(parsed)))

        synced = 0
        if chunks_to_sync:
            synced = vector_store.upsert_chunks(chunks_to_sync)
            if settings.enable_semantic_cache:
                SemanticCache(vector_store=vector_store).clear()

        if seed_changed:
            manifest.record(
                source_id=seed_id,
                source_type="idx_seed",
                sha256_hash=seed_hash,
                row_count=bronze_idx_and_raw_files["metric_count"],
                status="synced",
            )
        for src_id, f_hash, cnt in pdf_records:
            manifest.record(
                source_id=src_id,
                source_type="pdf",
                sha256_hash=f_hash,
                row_count=cnt,
                status="synced",
            )

        return MaterializeResult(
            metadata={
                "chunks_synced": MetadataValue.int(synced),
                "cache_invalidated": synced > 0,
            }
        )
    finally:
        warehouse.close()
        vector_store.close()


defs = Definitions(
    assets=[
        bronze_idx_and_raw_files,
        silver_structured_warehouse,
        gold_dbt_financial_marts,
        data_quality_gate,
        gold_qdrant_vector_sync,
    ]
)
