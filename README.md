# VeriFin — Verified Financial & Regulatory Intelligence Engine

**VeriFin** adalah platform *Hybrid AI + Data Engineering* untuk menganalisis laporan keuangan dan dokumen regulasi secara **terverifikasi (anti-halusinasi angka)**. Sistem ini memisahkan jalur **Read-Only Text-to-SQL (DuckDB)** untuk perhitungan numerik deterministik dan **Hybrid RAG (Qdrant + Reranking)** untuk analisis narasi lengkap dengan sitasi dokumen & nomor halaman.

> 📄 **Dokumentasi Lengkap (Bahasa Indonesia):**
> - Deskripsi judul, tujuan bisnis/karier, & arsitektur detail: [docs/PROJECT_OVERVIEW.md](docs/PROJECT_OVERVIEW.md)
> - Panduan eksekusi step-by-step end-to-end: [docs/STEP_BY_STEP_GUIDE.md](docs/STEP_BY_STEP_GUIDE.md)

---

## Arsitektur Sistem

```mermaid
flowchart LR
    A["Public Sources\n(SEC EDGAR API / IDX PDF)"] --> B["Ingestion & Parsing\n(sec_fetcher / pdf_parser)"]
    B --> C["DuckDB Warehouse\n(Verified Numbers)"]
    B --> D["Qdrant Vector Store\n(Hybrid Search + Metadata)"]
    C --> E["VeriFin Agent\n(Router + Self-Healing SQL + Provenance + Abstention)"]
    D --> E
    E --> F["FastAPI & CLI\n(Answer + SQL + Page Citations)"]
    F --> G["Automated Eval Suite\n(Golden Dataset + CI)"]
```

---

## Fitur Produksi yang Sudah Dibangun & Teruji

* **Compound Query Router (`sql` / `rag` / `hybrid` / `abstain`):** Menentukan secara otomatis jalur eksekusi dan filter metadata (`company`, `fiscal_year`), serta menolak pertanyaan di luar domain (*abstention guardrail*).
* **Safe & Self-Healing Text-to-SQL (DuckDB):**
  * Memblokir semua statement destruktif (`DROP`, `DELETE`, `INSERT`, multi-statement) di level validator.
  * **Self-healing retry loop:** Jika DuckDB melempar error (`BinderException` / sintaks), pesan error dikirim balik ke LLM untuk perbaikan otomatis.
  * **Deterministic Multi-Company Guardrail:** Secara deterministik menghapus `LIMIT 1` pada query perbandingan multi-emiten agar tidak terjadi *false abstention*.
  * **Deterministic SQL Provenance Fallback:** Menjamin setiap query agregasi/YoY tetap membawa sitasi `source_doc` & `source_page` dari DuckDB.
* **Hybrid RAG (Qdrant + FastEmbed):** Pencarian vektor lokal gratis (`BAAI/bge-small-en-v1.5`) dipadukan dengan *lexical overlap reranking* dan filter metadata ketat.
* **Resilient Free-Tier LLM Client:** Mendukung **Groq Free Tier** (`openai/gpt-oss-20b` / `openai/gpt-oss-120b`), **Google Gemini Free Tier** (`gemini-helium` / `gemini-3.5-flash-lite`), dan **Ollama Lokal** — lengkap dengan *native structured outputs*, *JSON wrapper auto-unwrap*, *validation repair retry*, `max_tokens` cap, dan *exponential backoff* untuk HTTP `429`/`503`/timeout.
* **Automated Evaluation Suite & GitHub Actions CI:** Runner evaluasi otomatis ([evals/run_eval.py](evals/run_eval.py)) dengan dukungan format desimal titik & koma Indonesia, pelaporan JSON, plus CI `ruff` + `pytest` di [.github/workflows/ci.yml](.github/workflows/ci.yml).

---

## Hasil Benchmark & Iterasi Engineering (Starter Golden Eval — 12 Kasus)

| Iterasi | Perubahan Engineering | Route Acc | SQL | RAG | Hybrid | Abstain | Overall Pass Rate |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **v0.1 (Baseline)** | Initial Hybrid SQL + RAG Agent | 100% | 2/4 | 4/4 | 2/2 | 2/2 | **10/12 (83.33%)** |
| **v0.2 (Hardened SQL)** | Native JSON + SQL Provenance Fallback + Self-Healing SQL + Deterministic `LIMIT 1` Guardrail | 100% | 4/4 | 4/4 | 1/2 | 2/2 | **11/12 (91.67%)** |
| **v0.3 (Current)** | YoY Base-Value Selection (`old_val`, `new_val`) + Indonesian Comma-Decimal Eval Matching | **100%** | **4/4** | **4/4** | **2/2** | **2/2** | **12/12 (100%)** |

> *Catatan: Langkah optimasi berikutnya di Fase 2 (**Semantic Cache + Model Routing**) ditargetkan untuk memangkas p95 latency dan konsumsi kuota API pada query berulang.*

---

## Quickstart (Free Tier Ready)

### 1. Setup Virtual Environment & Install
**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

**Linux / macOS:**
```bash
uv venv && source .venv/bin/activate
uv pip install -e ".[dev]"
```

### 2. Konfigurasi Free-Tier LLM (Cukup 1 API Key)
```powershell
Copy-Item .env.example .env   # Linux/macOS: cp .env.example .env
```
Edit `.env` dan isi **salah satu** provider gratis:
* **Groq Free Tier (Direkomendasikan untuk kecepatan):** `LLM_PROVIDER=groq`, `GROQ_API_KEY=...`, `GROQ_MODEL=openai/gpt-oss-20b` (atau `openai/gpt-oss-120b`).
* **Google Gemini Free Tier:** `LLM_PROVIDER=gemini`, `GEMINI_API_KEY=...`, `GEMINI_MODEL=gemini-helium`, `GEMINI_FAST_MODEL=gemini-3.5-flash-lite`.
* **Ollama (100% Lokal):** `LLM_PROVIDER=ollama`, `OLLAMA_MODEL=qwen2.5:7b`.

### 3. Seed Data Sampel, Uji Agent & Jalankan Eval
```powershell
verifin seed
verifin ask "Bandingkan pertumbuhan laba bersih BBCA dan BBRI dari 2023 ke 2024 beserta risikonya"
python evals/run_eval.py
```

### 4. Ingest Data Publik Nyata (SEC EDGAR & PDF Lokal)
```powershell
# Data 10-K publik resmi SEC EDGAR (gratis tanpa API key)
verifin ingest-sec AAPL NVDA MSFT

# PDF laporan tahunan lokal (misal emiten BEI/IDX)
verifin ingest-pdf data/raw/BBCA_AR_2024.pdf --company BBCA --year 2024
```

### 5. Jalankan API Server, Demo UI, MCP Server & Quality Checks
```powershell
# Lint & Automated Tests
ruff check src tests evals ui
pytest -v

# Cold vs Warm Semantic Cache Benchmark
python evals/run_eval.py --benchmark-cache

# FastAPI REST Server (Swagger UI: http://localhost:8000/docs)
verifin serve

# Interactive Streamlit Demo UI (Research + Observability Traces + Benchmarks)
pip install -e ".[prod-ai]"
streamlit run ui/app.py

# Model Context Protocol (MCP) Server untuk Claude Desktop / Cursor / AI Client
verifin mcp
```

---

## Roadmap 3 Minggu
- [x] **Week 1 (Core AI):** Dual-path DuckDB + Qdrant, Public SEC/PDF Ingestion, Hybrid Router Agent, Read-Only & Self-Healing SQL, Deterministic Provenance, Abstention, FastAPI & CLI, Unit Tests + CI.
- [x] **Week 2.1 (Eval Baseline → 100%):** Starter Golden Eval Suite (12 kasus) mencapai **12/12 (100%)** melalui 3 iterasi engineering terukur.
- [x] **Week 2.2 (Semantic Cache + Model Routing + Auto-Failover):** Qdrant Semantic Cache (~10–14 ms Warm Cache Hit), Fast/Strong Model Routing, dan Cross-Provider Failover (Groq ↔ Gemini).
- [x] **Week 2.3–2.5 (Observability + MCP Server + Demo UI):** Step-by-step Trace Waterfall (JSONL + Langfuse hook + `GET /traces`), `FastMCP` Server (`verifin mcp`), dan 3-tab Streamlit Dashboard ([ui/app.py](ui/app.py)).
- [ ] **Week 3 (Data Engineering):** `dbt-core` Medallion (Silver → Gold Marts + Custom Quality Tests), Dagster Idempotent Pipelines (SHA-256 hashing + Quality Gate sebelum Qdrant sync), MinIO Bronze Storage.
