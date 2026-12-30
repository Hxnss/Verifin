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

    assert len(companies) == 20
    assert len({c.sector for c in companies}) == 8
    assert len(metrics) == 20 * 3 * 6  # 20 companies x 3 years x 6 metrics = 360
    assert len(narratives) == 40

    # Verify exact balance sheet identity (Assets == Liabilities + Equity) for all 60 company-years
    grouped: dict[tuple[str, int], dict[str, float]] = {}
    for m in metrics:
        grouped.setdefault((m.company, m.fiscal_year), {})[m.metric_name] = m.value
    assert len(grouped) == 60
    for (co, yr), vals in grouped.items():
        diff = abs(vals["total_assets"] - (vals["total_liabilities"] + vals["stockholders_equity"]))
        assert diff < 0.01, f"{co} FY{yr} balance sheet mismatch: {diff}"

    # SEC EDGAR supports 30 built-in global tickers across 9+ sectors
    assert len(TICKER_TO_CIK) == 30
    jpm = get_sec_company_profile("JPM")
    assert jpm.sector == "Banking"
    assert jpm.exchange == "NYSE"
    orcl = get_sec_company_profile("ORCL")
    assert orcl.sector == "Technology"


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
        assert sectors_2024[0]["company_count"] == 5
    finally:
        warehouse.close()


def test_idempotent_pipeline_skips_unchanged_sha256_on_second_run(tmp_path):
    cfg = Settings(qdrant_mode="memory", enable_semantic_cache=True)
    warehouse = FinancialWarehouse(db_path=":memory:")
    vs = NarrativeVectorStore(cfg=cfg, use_fastembed=False)
    try:
        # First run: ingests 20 companies, 360 metrics, 60 chunks (40 IDX + 20 Global 10-K) & passes quality gate
        res1 = run_end_to_end_pipeline(
            warehouse=warehouse, vector_store=vs, cfg=cfg, raw_dir=tmp_path, use_dbt=False
        )
        assert res1.idx_seed_skipped is False
        assert res1.companies_upserted == 20
        assert res1.metrics_upserted == 360
        assert res1.chunks_synced_to_qdrant == 60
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
        assert ov["counts"]["companies"] == 20
        assert ov["counts"]["metrics_rows"] == 360
        assert ov["quality_gate"]["passed"] is True
        assert len(ov["supported_sec_tickers"]) == 30

        mkt = client.get("/api/market/ratios").json()
        assert len(mkt["ratios"]) == 60
        assert len(mkt["sectors"]) == 24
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
        assert responses[0].json()["counts"]["metrics_rows"] == 360
        assert len(responses[1].json()["sectors"]) == 24
    finally:
        wh.close()
        vs.close()


def test_sec_xbrl_reconciles_missing_liabilities_and_mezzanine_equity():
    from verifin.ingestion.sec_fetcher import parse_sec_companyfacts

    # Case 1: Filing omits `Liabilities` subtotal tag, provides Current + Noncurrent
    # Case 2: Filing includes US-GAAP Temporary/Mezzanine Equity alongside Liabilities + Equity
    payload = {
        "facts": {
            "us-gaap": {
                "RevenuesNetOfInterestExpense": {
                    "units": {
                        "USD": [
                            {
                                "form": "10-K",
                                "fp": "FY",
                                "fy": 2024,
                                "start": "2024-01-01",
                                "end": "2024-12-31",
                                "filed": "2025-02-15",
                                "val": 160_000_000_000,
                            }
                        ]
                    }
                },
                "Assets": {
                    "units": {
                        "USD": [
                            {
                                "form": "10-K",
                                "fp": "FY",
                                "fy": 2023,
                                "end": "2023-12-31",
                                "filed": "2024-02-15",
                                "val": 100_000_000_000,
                            },
                            {
                                "form": "10-K",
                                "fp": "FY",
                                "fy": 2024,
                                "end": "2024-12-31",
                                "filed": "2025-02-15",
                                "val": 200_000_000_000,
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
                                "fy": 2024,
                                "end": "2024-12-31",
                                "filed": "2025-02-15",
                                "val": 110_000_000_000,
                            }
                        ]
                    }
                },
                "LiabilitiesCurrent": {
                    "units": {
                        "USD": [
                            {
                                "form": "10-K",
                                "fp": "FY",
                                "fy": 2023,
                                "end": "2023-12-31",
                                "filed": "2024-02-15",
                                "val": 35_000_000_000,
                            }
                        ]
                    }
                },
                "LiabilitiesNoncurrent": {
                    "units": {
                        "USD": [
                            {
                                "form": "10-K",
                                "fp": "FY",
                                "fy": 2023,
                                "end": "2023-12-31",
                                "filed": "2024-02-15",
                                "val": 25_000_000_000,
                            }
                        ]
                    }
                },
                "TemporaryEquityCarryingAmountIncludingPortionAttributableToNoncontrollingInterests": {
                    "units": {
                        "USD": [
                            {
                                "form": "10-K",
                                "fp": "FY",
                                "fy": 2024,
                                "end": "2024-12-31",
                                "filed": "2025-02-15",
                                "val": 10_000_000_000,
                            }
                        ]
                    }
                },
                "StockholdersEquity": {
                    "units": {
                        "USD": [
                            {
                                "form": "10-K",
                                "fp": "FY",
                                "fy": 2023,
                                "end": "2023-12-31",
                                "filed": "2024-02-15",
                                "val": 40_000_000_000,
                            },
                            {
                                "form": "10-K",
                                "fp": "FY",
                                "fy": 2024,
                                "end": "2024-12-31",
                                "filed": "2025-02-15",
                                "val": 80_000_000_000,
                            },
                        ]
                    }
                },
            }
        }
    }

    metrics = parse_sec_companyfacts(payload, "JPM", "JPMorgan Chase & Co.", years=[2023, 2024])
    by_yr = {(m.fiscal_year, m.metric_name): m.value for m in metrics}
    assert by_yr[(2023, "total_liabilities")] == 60_000_000_000
    assert by_yr[(2024, "stockholders_equity")] == 90_000_000_000
    assert by_yr[(2024, "revenue")] == 160_000_000_000

    wh = FinancialWarehouse(db_path=":memory:")
    try:
        wh.upsert_metrics(metrics)
        report = run_data_quality_gate(wh, raise_on_failure=True)
        assert report.passed is True
    finally:
        wh.close()


def test_inventory_listing_query_routes_to_sql_and_returns_all_stocks():
    from verifin.agent.orchestrator import VeriFinAgent

    class _DummyLLM:
        provider = "mock"
        model_name = "mock"

        def generate(self, system_prompt: str, user_prompt: str, temperature: float = 0.0) -> str:
            return "Daftar lengkap 20 emiten di database berhasil diambil dari SQL."

        def generate_structured(self, *args, **kwargs):
            raise AssertionError("Inventory query should bypass LLM router & SQL generator!")

    cfg = Settings(qdrant_mode="memory", enable_semantic_cache=False)
    wh = FinancialWarehouse(db_path=":memory:")
    vs = NarrativeVectorStore(cfg=cfg, use_fastembed=False)
    try:
        wh.upsert_companies(get_sample_companies())
        wh.upsert_metrics(get_sample_metrics())
        agent = VeriFinAgent(warehouse=wh, vector_store=vs, llm=_DummyLLM(), cfg=cfg)  # type: ignore[arg-type]

        res = agent.query("list semua saham yang ada di database dokumen di project ini")
        assert res.route_used == "sql"
        assert res.sql_result is not None
        assert len(res.sql_result) == 20
        tickers = {row["company"] for row in res.sql_result}
        assert {"BBCA", "BRIS", "ISAT", "KLBF", "MIKA", "ANTM", "AMRT", "CTRA"}.issubset(tickers)
    finally:
        wh.close()
        vs.close()


def test_global_sec_narratives_cover_top_10_us_stocks():
    from verifin.ingestion.sec_fetcher import get_global_sec_narratives

    chunks = get_global_sec_narratives()
    assert len(chunks) == 20
    tickers = {c.company for c in chunks}
    assert tickers == {"AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "TSLA", "JPM", "V", "JNJ"}
    assert all(c.page_number >= 1 and len(c.text) > 80 for c in chunks)


def test_multiturn_followup_resolves_previous_ticker_context():
    from verifin.agent.orchestrator import VeriFinAgent

    cfg = Settings(qdrant_mode="memory", enable_semantic_cache=False)
    wh = FinancialWarehouse(db_path=":memory:")
    vs = NarrativeVectorStore(cfg=cfg, use_fastembed=False)
    try:
        wh.upsert_companies(get_sample_companies())
        agent = VeriFinAgent(warehouse=wh, vector_store=vs, cfg=cfg)

        history = [
            {
                "question": "Bagaimana kinerja laba bersih ADRO pada 2024?",
                "answer": "Laba bersih ADRO tercatat stabil dengan strategi transisi energi hijau.",
            }
        ]
        # Elliptic Indonesian follow-up inherits ADRO deterministically
        resolved = agent._resolve_followup_question("Lalu apa risiko utamanya?", history)
        assert "ADRO" in resolved

        # Comparison follow-up with 1 new ticker inherits previous ticker too
        resolved_cmp = agent._resolve_followup_question("Bandingkan dengan PTBA", history)
        assert "ADRO" in resolved_cmp and "PTBA" in resolved_cmp

        # Completely unrelated out-of-scope question must NOT inherit ticker
        untouched = agent._resolve_followup_question("Berikan resep rendang daging khas Padang.", history)
        assert "ADRO" not in untouched
    finally:
        wh.close()
        vs.close()


def _build_minimal_pdf_bytes(text: str) -> bytes:
    """Create a valid minimal 1-page PDF 1.4 document with extractable text for testing."""
    safe_text = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({safe_text}) Tj ET".encode("latin-1")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream)} >> stream\n".encode("latin-1") + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(
        f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    )
    return bytes(out)


def test_pdf_upload_endpoint_indexes_and_deduplicates_sha256(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from verifin.agent.orchestrator import VeriFinAgent
    from verifin.api import main as api_main

    cfg = Settings(qdrant_mode="memory", enable_semantic_cache=True, data_dir=tmp_path)
    wh = FinancialWarehouse(db_path=":memory:")
    vs = NarrativeVectorStore(cfg=cfg, use_fastembed=False)
    monkeypatch.setattr(api_main, "settings", cfg)
    try:
        api_main.state.warehouse = wh
        api_main.state.vector_store = vs
        api_main.state.agent = VeriFinAgent(warehouse=wh, vector_store=vs, cfg=cfg)

        client = TestClient(api_main.app)
        pdf_bytes = _build_minimal_pdf_bytes(
            "Laporan Tahunan BBCA 2024: Strategi ekspansi kredit berkualitas dan perbankan digital myBCA."
        )

        # 1st upload: indexed & recorded in SHA-256 manifest
        r1 = client.post(
            "/api/upload-pdf",
            files={"file": ("BBCA_Custom_2024.pdf", pdf_bytes, "application/pdf")},
            data={"company": "BBCA", "fiscal_year": "2024", "section": "annual_report"},
        )
        assert r1.status_code == 200, r1.text
        d1 = r1.json()
        assert d1["status"] == "synced"
        assert d1["chunks_upserted"] >= 1
        assert d1["company"] == "BBCA"

        # 2nd identical upload: skipped automatically by SHA-256 idempotency guard
        r2 = client.post(
            "/api/upload-pdf",
            files={"file": ("BBCA_Custom_2024.pdf", pdf_bytes, "application/pdf")},
            data={"company": "BBCA", "fiscal_year": "2024", "section": "annual_report"},
        )
        assert r2.status_code == 200
        d2 = r2.json()
        assert d2["status"] == "skipped"
        assert d2["chunks_upserted"] == 0

        # Non-PDF rejected with 400
        r3 = client.post(
            "/api/upload-pdf",
            files={"file": ("notes.txt", b"hello", "text/plain")},
            data={"company": "BBCA", "fiscal_year": "2024"},
        )
        assert r3.status_code == 400
    finally:
        wh.close()
        vs.close()




