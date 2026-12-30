"""Week 3 Data Engineering tests: Multi-sector Star Schema, SHA-256 idempotency, Gold marts, & Quality Gate."""

from __future__ import annotations

from pathlib import Path

import pytest

from verifin.config import Settings
from verifin.ingestion.sample_seed import (
    get_sample_companies,
    get_sample_metrics,
    get_sample_narratives,
)
from verifin.ingestion.sec_fetcher import TICKER_TO_CIK, get_sec_company_profile
from verifin.pipelines.manifest import IngestionManifest, compute_bytes_hash
from verifin.pipelines.quality_gate import DataQualityGateError, run_data_quality_gate
from verifin.pipelines.runner import materialize_gold_marts_sql, run_end_to_end_pipeline
from verifin.schemas import FinancialMetric
from verifin.storage.vector_store import NarrativeVectorStore
from verifin.storage.warehouse import FinancialWarehouse


def test_dbt_project_and_custom_accounting_tests_exist():
    dbt_root = Path(__file__).parent.parent / "dbt_verifin"
    assert (dbt_root / "dbt_project.yml").exists()
    assert (dbt_root / "models" / "staging" / "stg_financial_metrics.sql").exists()
    assert (dbt_root / "models" / "marts" / "mart_financial_ratios.sql").exists()
    assert (dbt_root / "models" / "marts" / "mart_sector_benchmarks.sql").exists()
    assert (dbt_root / "tests" / "assert_positive_revenue.sql").exists()
    assert (dbt_root / "tests" / "assert_valid_fiscal_year.sql").exists()
    assert (dbt_root / "tests" / "assert_balance_sheet_identity.sql").exists()


def test_multi_sector_idx_and_sec_datasets_coverage():
    companies = get_sample_companies()
    metrics = get_sample_metrics()
    narratives = get_sample_narratives()

    assert len(companies) == 8
    assert len({c.sector for c in companies}) == 5
    assert len(metrics) == 8 * 3 * 6  # 8 companies x 3 years x 6 metrics = 144
    assert len(narratives) == 16

    # SEC EDGAR supports 12 diverse global tickers across 5+ sectors
    assert len(TICKER_TO_CIK) == 12
    jpm = get_sec_company_profile("JPM")
    assert jpm.sector == "Banking"
    assert jpm.exchange == "NYSE"


def test_gold_marts_compute_ratios_and_sector_benchmarks():
    warehouse = FinancialWarehouse(db_path=":memory:")
    try:
        warehouse.upsert_companies(get_sample_companies())
        warehouse.upsert_metrics(get_sample_metrics())
        materialize_gold_marts_sql(warehouse)

        # Schema summary dynamically advertises Gold dbt marts to the AI agent
        schema = warehouse.get_schema_summary()
        assert "mart_financial_ratios" in schema
        assert "mart_sector_benchmarks" in schema
        assert "Banking" in schema

        bbca_2024 = warehouse.execute_readonly_sql(
            "SELECT net_profit_margin_pct, roe_pct, net_income_yoy_growth_pct "
            "FROM mart_financial_ratios WHERE company = 'BBCA' AND fiscal_year = 2024"
        )
        assert len(bbca_2024) == 1
        assert bbca_2024[0]["net_profit_margin_pct"] == 51.02
        assert bbca_2024[0]["roe_pct"] == 20.85
        assert bbca_2024[0]["net_income_yoy_growth_pct"] == 12.76

        sectors_2024 = warehouse.execute_readonly_sql(
            "SELECT sector, company_count FROM mart_sector_benchmarks "
            "WHERE fiscal_year = 2024 ORDER BY company_count DESC"
        )
        assert sectors_2024[0]["sector"] == "Banking"
        assert sectors_2024[0]["company_count"] == 4
    finally:
        warehouse.close()


def test_idempotent_pipeline_skips_unchanged_sha256_on_second_run(tmp_path):
    cfg = Settings(qdrant_mode="memory", enable_semantic_cache=True)
    warehouse = FinancialWarehouse(db_path=":memory:")
    vs = NarrativeVectorStore(cfg=cfg, use_fastembed=False)
    try:
        # First run: ingests 8 companies, 144 metrics, 16 chunks & passes quality gate
        res1 = run_end_to_end_pipeline(
            warehouse=warehouse, vector_store=vs, cfg=cfg, raw_dir=tmp_path, use_dbt=False
        )
        assert res1.idx_seed_skipped is False
        assert res1.companies_upserted == 8
        assert res1.metrics_upserted == 144
        assert res1.chunks_synced_to_qdrant == 16
        assert res1.quality_gate.passed is True

        # Second run with unchanged inputs: SHA-256 manifest skips re-ingestion & re-embedding
        res2 = run_end_to_end_pipeline(
            warehouse=warehouse, vector_store=vs, cfg=cfg, raw_dir=tmp_path, use_dbt=False
        )
        assert res2.idx_seed_skipped is True
        assert res2.metrics_upserted == 0
        assert res2.chunks_synced_to_qdrant == 0
        assert res2.cache_invalidated is False

        manifest_entries = IngestionManifest(warehouse).list_entries()
        assert len(manifest_entries) == 1
        assert manifest_entries[0]["status"] == "synced"
        assert len(compute_bytes_hash(b"test")) == 64
    finally:
        warehouse.close()
        vs.close()


def test_data_quality_gate_blocks_corrupted_accounting_data():
    warehouse = FinancialWarehouse(db_path=":memory:")
    try:
        warehouse.upsert_companies(get_sample_companies())
        warehouse.upsert_metrics(get_sample_metrics())
        ok_report = run_data_quality_gate(warehouse, raise_on_failure=True)
        assert ok_report.passed is True

        # Inject corrupted data: negative revenue + broken balance sheet (Assets != Liab + Equity)
        warehouse.upsert_metrics(
            [
                FinancialMetric(
                    company="FAKE",
                    company_name="Corrupted Corp",
                    fiscal_year=2024,
                    fiscal_period="FY",
                    metric_name="revenue",
                    value=-150.0,
                    unit="IDR_TRILLION",
                    source_doc="FAKE_2024.pdf",
                ),
                FinancialMetric(
                    company="FAKE",
                    company_name="Corrupted Corp",
                    fiscal_year=2024,
                    fiscal_period="FY",
                    metric_name="total_assets",
                    value=500.0,
                    unit="IDR_TRILLION",
                    source_doc="FAKE_2024.pdf",
                ),
                FinancialMetric(
                    company="FAKE",
                    company_name="Corrupted Corp",
                    fiscal_year=2024,
                    fiscal_period="FY",
                    metric_name="total_liabilities",
                    value=100.0,
                    unit="IDR_TRILLION",
                    source_doc="FAKE_2024.pdf",
                ),
                FinancialMetric(
                    company="FAKE",
                    company_name="Corrupted Corp",
                    fiscal_year=2024,
                    fiscal_period="FY",
                    metric_name="stockholders_equity",
                    value=100.0,
                    unit="IDR_TRILLION",
                    source_doc="FAKE_2024.pdf",
                ),
            ]
        )
        with pytest.raises(DataQualityGateError) as exc_info:
            run_data_quality_gate(warehouse, raise_on_failure=True)

        failed = exc_info.value.report.failed_checks
        assert "positive_revenue" in failed
        assert "balance_sheet_identity" in failed
    finally:
        warehouse.close()


def test_sec_xbrl_parser_ignores_comparative_prior_years_and_passes_quality_gate():
    from verifin.ingestion.sec_fetcher import parse_sec_companyfacts

    # Simulates real SEC EDGAR companyfacts where a FY2025 10-K lists comparative 2023/2024
    # balance sheet & equity rows BEFORE the 2025 row, all tagged with fy=2025, plus a 90-day Q4 stub.
    fake_payload = {
        "facts": {
            "us-gaap": {
                "Revenues": {
                    "units": {
                        "USD": [
                            {
                                "form": "10-K",
                                "fp": "FY",
                                "fy": 2025,
                                "start": "2025-04-01",
                                "end": "2025-06-30",
                                "filed": "2025-07-30",
                                "val": 70_000_000_000,
                                "accn": "0001-q4-stub",
                            },
                            {
                                "form": "10-K",
                                "fp": "FY",
                                "fy": 2025,
                                "start": "2023-07-01",
                                "end": "2024-06-30",
                                "filed": "2025-07-30",
                                "val": 245_000_000_000,
                                "accn": "0001-comp",
                            },
                            {
                                "form": "10-K",
                                "fp": "FY",
                                "fy": 2025,
                                "start": "2024-07-01",
                                "end": "2025-06-30",
                                "filed": "2025-07-30",
                                "val": 281_000_000_000,
                                "accn": "0001-curr",
                            },
                        ]
                    }
                },
                "Assets": {
                    "units": {
                        "USD": [
                            {
                                "form": "10-K",
                                "fp": "FY",
                                "fy": 2025,
                                "end": "2024-06-30",
                                "filed": "2025-07-30",
                                "val": 512_163_000_000,
                            },
                            {
                                "form": "10-K",
                                "fp": "FY",
                                "fy": 2025,
                                "end": "2025-06-30",
                                "filed": "2025-07-30",
                                "val": 619_000_000_000,
                            },
                        ]
                    }
                },
                "Liabilities": {
                    "units": {
                        "USD": [
                            {
                                "form": "10-K",
                                "fp": "FY",
                                "fy": 2025,
                                "end": "2024-06-30",
                                "filed": "2025-07-30",
                                "val": 243_686_000_000,
                            },
                            {
                                "form": "10-K",
                                "fp": "FY",
                                "fy": 2025,
                                "end": "2025-06-30",
                                "filed": "2025-07-30",
                                "val": 275_500_000_000,
                            },
                        ]
                    }
                },
                "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest": {
                    "units": {
                        "USD": [
                            {
                                "form": "10-K",
                                "fp": "FY",
                                "fy": 2025,
                                "end": "2024-06-30",
                                "filed": "2025-07-30",
                                "val": 268_477_000_000,
                            },
                        ]
                    }
                },
                "StockholdersEquity": {
                    "units": {
                        "USD": [
                            {
                                "form": "10-K",
                                "fp": "FY",
                                "fy": 2025,
                                "end": "2023-06-30",
                                "filed": "2025-07-30",
                                "val": 206_223_000_000,
                            },
                            {
                                "form": "10-K",
                                "fp": "FY",
                                "fy": 2025,
                                "end": "2024-06-30",
                                "filed": "2025-07-30",
                                "val": 268_477_000_000,
                            },
                            {
                                "form": "10-K",
                                "fp": "FY",
                                "fy": 2025,
                                "end": "2025-06-30",
                                "filed": "2025-07-30",
                                "val": 343_500_000_000,
                            },
                        ]
                    }
                },
            }
        }
    }

    metrics = parse_sec_companyfacts(fake_payload, "MSFT", "Microsoft Corporation", years=[2025])
    by_name = {m.metric_name: m.value for m in metrics}
    assert by_name["revenue"] == 281_000_000_000
    assert by_name["total_assets"] == 619_000_000_000
    assert by_name["total_liabilities"] == 275_500_000_000
    assert by_name["stockholders_equity"] == 343_500_000_000

    # Verify it passes our accounting Data Quality Gate cleanly!
    warehouse = FinancialWarehouse(db_path=":memory:")
    try:
        warehouse.upsert_metrics(metrics)
        report = run_data_quality_gate(warehouse, raise_on_failure=True)
        assert report.passed is True
    finally:
        warehouse.close()


def test_web_studio_api_endpoints_and_static_assets():
    from fastapi.testclient import TestClient

    from verifin.agent.orchestrator import VeriFinAgent
    from verifin.api import main as api_main

    cfg = Settings(qdrant_mode="memory", enable_semantic_cache=True)
    wh = FinancialWarehouse(db_path=":memory:")
    vs = NarrativeVectorStore(cfg=cfg, use_fastembed=False)
    try:
        wh.upsert_companies(get_sample_companies())
        wh.upsert_metrics(get_sample_metrics())
        materialize_gold_marts_sql(wh)

        api_main.state.warehouse = wh
        api_main.state.vector_store = vs
        api_main.state.agent = VeriFinAgent(warehouse=wh, vector_store=vs, cfg=cfg)

        client = TestClient(api_main.app)

        home = client.get("/")
        assert home.status_code == 200
        assert "Ringkasan VeriFin" in home.text

        css = client.get("/static/styles.css")
        assert css.status_code == 200
        assert "--accent-emerald" in css.text

        ov = client.get("/api/overview").json()
        assert ov["counts"]["companies"] == 8
        assert ov["counts"]["metrics_rows"] == 144
        assert ov["quality_gate"]["passed"] is True
        assert len(ov["supported_sec_tickers"]) == 12

        mkt = client.get("/api/market/ratios").json()
        assert len(mkt["ratios"]) == 24
        assert len(mkt["sectors"]) == 15
        assert 2024 in mkt["available_years"]

        ev = client.get("/api/evals/latest").json()
        assert len(ev["milestones"]) == 3

        # Concurrent parallel startup requests (simulates browser Promise.all across threadpool)
        from concurrent.futures import ThreadPoolExecutor

        urls = [
            "/api/overview",
            "/api/market/ratios",
            "/api/manifest",
            "/api/overview",
            "/api/market/ratios",
        ]
        with ThreadPoolExecutor(max_workers=5) as pool:
            responses = list(pool.map(lambda u: client.get(u), urls))
        assert all(r.status_code == 200 for r in responses)
        assert responses[0].json()["counts"]["metrics_rows"] == 144
        assert len(responses[1].json()["sectors"]) == 15
    finally:
        wh.close()
        vs.close()


