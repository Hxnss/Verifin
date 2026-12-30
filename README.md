# VeriFin — Verified Financial & Regulatory Intelligence Engine

[![VeriFin CI](https://github.com/Hxnss/Verifin/actions/workflows/ci.yml/badge.svg)](https://github.com/Hxnss/Verifin/actions/workflows/ci.yml)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![DuckDB + dbt](https://img.shields.io/badge/Warehouse-DuckDB%20%2B%20dbt%20Medallion-FFF000?logo=duckdb&logoColor=black)](dbt_verifin/)
[![Qdrant + FastMCP](https://img.shields.io/badge/AI%20Stack-Qdrant%20%7C%20FastEmbed%20%7C%20FastMCP-DC244C)](src/verifin/)
[![Golden Eval](https://img.shields.io/badge/Golden%20Eval-100%25%20(12%2F12)-2EA043)](evals/run_eval.py)
[![Warm Cache p95](https://img.shields.io/badge/Warm%20Cache%20p95-13.5%20ms-0969DA)](src/verifin/cache/semantic_cache.py)

**VeriFin** is an end-to-end **Hybrid AI + Data Engineering** platform for verifiable financial and regulatory research with **zero numeric hallucination**. Instead of trusting an LLM to do arithmetic over PDF chunks, VeriFin separates **Self-Healing Read-Only Text-to-SQL (DuckDB + dbt Medallion Gold Marts)** for deterministic numeric calculation from **Hybrid RAG (Qdrant + local FastEmbed + lexical reranking)** for page-cited narrative synthesis — protected by an **Accounting Data Quality Gate**, **Qdrant Semantic Cache**, **Cost-Aware Cross-Provider Model Routing**, **Step-by-Step Trace Waterfall**, and a **Model Context Protocol (MCP) Server**.

> **VeriFin** adalah platform *Hybrid AI + Data Engineering* untuk analisis laporan keuangan & regulasi secara **terverifikasi (anti-halusinasi angka)**, dilengkapi pipeline Medallion (`DuckDB` + `dbt` + `Dagster`), *Accounting Data Quality Gate*, *Semantic Cache*, *Auto-Failover Routing*, *Observability Tracing*, `FastMCP` Server, dan 4-tab Streamlit Demo UI — 100% bisa dijalankan dengan *free-tier stack*.

> **Dokumentasi Lengkap:**
> - Deskripsi judul, tujuan proyek, & rincian modul (ID): [docs/PROJECT_OVERVIEW.md](docs/PROJECT_OVERVIEW.md)
> - Panduan eksekusi step-by-step end-to-end (ID): [docs/STEP_BY_STEP_GUIDE.md](docs/STEP_BY_STEP_GUIDE.md)
> - **CV Bullets, LinkedIn Post, Skrip Demo 90 Detik & Interview Cheat-Sheet:** [docs/PORTFOLIO_KIT.md](docs/PORTFOLIO_KIT.md)

---

## End-to-End Architecture

```mermaid
flowchart TB
    subgraph SRC["Public Data Sources (100% Free)"]
        S1["SEC EDGAR 10-K XBRL API\n(12 Global Stocks: AAPL, MSFT, NVDA, JPM, TSLA, ...)"]
        S2["IDX Blue-Chip Multi-Sector Dataset\n(8 Stocks / 5 Sectors: BBCA, BBRI, BMRI, BBNI, TLKM, ASII, ICBP, ADRO)"]
        S3["Local Annual Report / Regulatory PDFs\n(data/raw/*.pdf)"]
    end

    subgraph DE["Data Engineering & AI-Ready Pipeline (Dagster + DuckDB + dbt)"]
        M["SHA-256 Ingestion Manifest\n(Idempotent Skip Unchanged Inputs)"]
        B["Bronze Layer\n(dim_companies + financial_metrics)"]
        SV["dbt Silver Layer\n(stg_financial_metrics)"]
        G["dbt Gold Marts\n(mart_financial_ratios & mart_sector_benchmarks)"]
        QG{"Accounting Data Quality Gate\n5 Contracts incl. Assets = Liab + Equity"}
    end

    subgraph AI["Production AI Serving Layer (FastAPI / CLI / Streamlit / FastMCP)"]
        SC["Qdrant Semantic Cache\n(~11.5 ms avg / 13.5 ms p95 + Auto-Invalidation)"]
        RT["Compound Query Router + Model Router\n(Fast/Strong Tiers + Groq <-> Gemini Auto-Failover)"]
        SQL["Self-Healing Read-Only Text-to-SQL\n(Anti-DDL + Anti-LIMIT-1 + Auto-Repair + Provenance)"]
        RAG["Qdrant Hybrid RAG\n(FastEmbed Dense + Lexical Reranking + Metadata Filter)"]
        AB["Abstention Guardrail\n(Out-of-Scope Rejection)"]
        TR["Step-by-Step Query Tracer\n(traces.jsonl + Langfuse Hook + GET /traces)"]
    end

    S1 & S2 & S3 --> M --> B --> SV --> G --> QG
    QG -->|"PASS: Sync & Invalidate Cache"| RAG
    QG -->|"FAIL: Halt Pipeline"| X["Blocked (DataQualityGateError)"]

    U["User / AI Client\n(Streamlit 4-Tab UI / FastAPI / CLI / Claude & Cursor via MCP)"] --> SC
    SC -->|"Cache Hit"| U
    SC -->|"Cache Miss"| RT
    RT -->|"sql / hybrid"| SQL
    RT -->|"rag / hybrid"| RAG
    RT -->|"abstain"| AB
    G <--> SQL
    SQL & RAG & AB --> TR --> U
```

---

## Verified Engineering Benchmarks

| Capability | Baseline | Final Production Result | Engineering Mechanism |
| :--- | :---: | :---: | :--- |
| **Golden Eval Accuracy (12-case starter)** | `10/12 (83.33%)` | **`12/12 (100.0%)`** *(expanded to 18 multi-sector cases)* | Native JSON unwrap + self-healing DuckDB retry + deterministic multi-company `LIMIT 1` removal + SQL provenance fallback |
| **SQL Query Path Accuracy** | `2/4 (50.0%)` | **`4/4 (100.0%)`** | YoY base-value rules (`old_val`, `new_val`) + DuckDB `BinderException` auto-repair loop |
| **Warm Semantic Cache Latency** | ~2–15 s (cold LLM) | **`11.5 ms avg` / `13.5 ms p95`** | Shared embedded Qdrant client (`FastEmbed` cosine >= `0.92`) with auto-invalidation on data updates |
| **dbt Medallion & Accounting Tests** | — | **`3/3 models OK`, `18/18 dbt tests PASS`** | `dbt-core` + `dbt-duckdb` Silver/Gold Star Schema + 3 custom accounting SQL tests |
| **Data Quality Gate** | — | **`5/5 contracts PASS`** | Blocks Qdrant sync on negative revenue, missing provenance, or `Assets != Liabilities + Equity` |
| **Automated Test Suite & CI** | 5 tests | **`19/19 pytest PASS` + `ruff 0 errors` + dbt CI** | Dual-job GitHub Actions CI ([.github/workflows/ci.yml](.github/workflows/ci.yml)) |

---

## Production War Story: Data Quality Gate Catches Real USD 62.25B SEC EDGAR Bug

When the **Accounting Data Quality Gate** (`verifin quality-check`) was run for the first time on live SEC EDGAR 10-K filings (`AAPL`, `MSFT`, `NVDA`), it **immediately halted downstream Qdrant synchronization** after catching **11 real balance-sheet identity violations** (`Assets != Liabilities + Equity`), including a **USD 62.25 billion discrepancy on Microsoft FY2025**:

- **Root Cause:** In SEC EDGAR `companyfacts` JSON, a single FY2025 10-K filing stamps prior-year comparative columns (FY2024 and FY2023) with the exact same `"fy": 2025` tag, appearing chronologically *before* FY2025 rows. Keeping the first row per `fy` mixed FY2024 comparative `Assets` (USD 512.16B) and `Liabilities` (USD 243.69B) with FY2023 beginning `StockholdersEquity` (USD 206.22B).
- **Deterministic Fix ([PR #6](https://github.com/Hxnss/Verifin/pull/6)):** Refactored [`parse_sec_companyfacts`](src/verifin/ingestion/sec_fetcher.py) to select the maximum `(end_date, -tag_priority, filed_date)` per `(fy, metric)` across prioritized US-GAAP XBRL tags and enforced full-year durations (330–400 days) on income-statement flow metrics so 90-day Q4 stubs are never picked.
- **Result:** Re-ingesting live SEC 10-K filings turned **11 violations into 0 violations (`5/5 PASS`)**, locked in by a dedicated regression test in [tests/test_week3_data_eng.py](tests/test_week3_data_eng.py).

---

## Covered Stock Universe (20 Public Companies Across 9+ Sectors)

- **8 IDX Blue-Chip Companies (5 Sectors, FY2022–2024, 144 metrics + 16 cited narratives):**
  - **Banking:** `BBCA`, `BBRI`, `BMRI`, `BBNI`
  - **Telecommunications:** `TLKM`
  - **Automotive & Industrial:** `ASII`
  - **Consumer Goods:** `ICBP`
  - **Energy & Green Transition:** `ADRO`
- **12 Global SEC EDGAR 10-K Tickers (100% Free, No API Key Required):**
  - **Tech & AI Semiconductors:** `AAPL`, `MSFT`, `NVDA`, `GOOGL`, `AMZN`, `META`, `AMD`
  - **EV, Banking, Fintech & Retail:** `TSLA`, `JPM`, `V`, `WMT`, `KO`

---

## Key Engineering Highlights

- **Dual-Path Anti-Hallucination Engine:** Compound Router (`sql` / `rag` / `hybrid` / `abstain`) ensures arithmetic is executed by DuckDB over Gold marts while narratives are retrieved from Qdrant with exact document & page citations.
- **Self-Healing Safe Text-to-SQL:** Blocks all write/DDL/multi-statement SQL (`DROP`, `DELETE`, `INSERT`, `;`), strips `LIMIT 1` deterministically on multi-company comparisons, auto-repairs DuckDB syntax/binder errors via LLM feedback, and resolves document provenance even on aggregated/self-join SQL.
- **Resilient Free-Tier Multi-Provider LLM Client:** Supports **Groq Free Tier** (`openai/gpt-oss-20b` fast / `openai/gpt-oss-120b` strong), **Google Gemini Free Tier** (`gemini-3.5-flash-lite` fast / `gemini-helium` strong), and **Ollama Local** with automatic cross-provider failover on HTTP `429`/`503`/timeout and automatic fallback on reasoning-model JSON validation errors.
- **Full Observability + MCP + 4-Tab Demo UI:** Step-by-step latency waterfall (`data/traces/traces.jsonl` + optional Langfuse export + `GET /traces`), `FastMCP` server (`verifin mcp`) exposing 4 tools to Claude Desktop / Cursor, and an interactive 4-tab Streamlit dashboard (`ui/app.py`: Research Assistant, Market Explorer & Quality Gate, Trace Waterfall, Eval & Cache Benchmarks).
- **AI-Ready Data Engineering:** SHA-256 content-hashed idempotent ingestion manifest, `dbt-core` Medallion Star Schema (`stg_financial_metrics` → `mart_financial_ratios` & `mart_sector_benchmarks`), 5-check Accounting Quality Gate, and Dagster Software-Defined Asset Lineage (`src/verifin/pipelines/assets.py`).

---

## Quickstart (Free Tier Ready)

### 1. Setup Virtual Environment & Install
**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev,prod-ai,data-eng]"
```

**Linux / macOS:**
```bash
uv venv && source .venv/bin/activate
uv pip install -e ".[dev,prod-ai,data-eng]"
```

### 2. Configure 1 Free-Tier LLM API Key
```powershell
Copy-Item .env.example .env   # Linux/macOS: cp .env.example .env
```
Fill in **one** free provider in `.env` (or both for automatic cross-provider failover):
- **Groq Free Tier (Recommended):** `LLM_PROVIDER=groq`, `GROQ_API_KEY=...`, `GROQ_FAST_MODEL=openai/gpt-oss-20b`, `GROQ_MODEL=openai/gpt-oss-120b`.
- **Google Gemini Free Tier:** `LLM_PROVIDER=gemini`, `GEMINI_API_KEY=...`, `GEMINI_FAST_MODEL=gemini-3.5-flash-lite`, `GEMINI_MODEL=gemini-helium`.
- **Ollama (100% Local):** `LLM_PROVIDER=ollama`, `OLLAMA_MODEL=qwen2.5:7b`.

### 3. Run the Idempotent Pipeline, Quality Gate & Live SEC EDGAR Ingestion
```powershell
# Run Bronze -> Silver -> Gold -> Data Quality Gate -> Qdrant Sync (idempotent via SHA-256)
verifin pipeline-run

# Pull real SEC EDGAR 10-K filings (100% free, no API key) & verify accounting balance sheet identity
verifin ingest-sec AAPL MSFT NVDA JPM TSLA
verifin quality-check

# Ask multi-sector SQL, RAG, or Hybrid questions!
verifin ask "Bandingkan ROE dan Net Profit Margin BBCA, BBRI, BMRI, dan BBNI di tahun 2024"
verifin ask "Sektor mana di BEI yang memiliki rata-rata ROE tertinggi di 2024?"
verifin ask "Bagaimana tren revenue ADRO 2022-2024 dan strategi transisi hijaunya?"
```

### 4. Launch UI, API, MCP Server, dbt, Dagster & Benchmarks
```powershell
# Lint & 19 Automated Tests
ruff check src tests evals ui
pytest -v

# Cold vs Warm Semantic Cache Benchmark (18 multi-sector cases)
python evals/run_eval.py --benchmark-cache

# 4-Tab Streamlit Demo Dashboard (Research + Market Explorer + Traces + Benchmarks)
streamlit run ui/app.py

# FastAPI REST Server (Swagger UI: http://localhost:8000/docs)
verifin serve

# Model Context Protocol (MCP) Server for Claude Desktop / Cursor
verifin mcp

# dbt Medallion Run + 18 Accounting Tests (copy profiles.yml.example -> profiles.yml first)
cd dbt_verifin && dbt run --profiles-dir . && dbt test --profiles-dir . && cd ..

# Dagster Software-Defined Asset Lineage UI
dagster dev -m verifin.pipelines.assets
```

---

## Completed 4-Phase Roadmap
- [x] **Phase 1 (Core AI Engine):** Dual-path DuckDB + Qdrant, SEC EDGAR & PDF Ingestion, Hybrid Router, Self-Healing Read-Only SQL, Deterministic Provenance, Abstention, FastAPI & CLI, GitHub Actions CI.
- [x] **Phase 2 (Production AI):** Golden Eval **100% (12/12)** expanded to 18 multi-sector cases, Qdrant Semantic Cache (**13.5 ms p95**), Fast/Strong Model Routing + Cross-Provider Failover, Step-by-Step Trace Waterfall (JSONL + Langfuse hook), `FastMCP` Server, 4-Tab Streamlit UI.
- [x] **Phase 3 (AI-Ready Data Engineering):** Multi-sector Star Schema (8 IDX + 12 SEC stocks), `dbt-core` Medallion marts + 18 dbt tests, SHA-256 Idempotent Manifest, Accounting Data Quality Gate (caught & fixed real USD 62.25B SEC XBRL bug in PR #6), Dagster Asset Lineage.
- [x] **Phase 4 (Portfolio Packaging & Career Kit):** Recruiter-ready README with CI/dbt badges & architecture war story, dual-job GitHub Actions CI (`pytest` + `dbt test` + `quality-check`), and complete Career Kit ([docs/PORTFOLIO_KIT.md](docs/PORTFOLIO_KIT.md): ATS CV bullets, LinkedIn posts, 90s demo script, interview Q&A, freelance pitch).
