# VeriFin — Verified Financial & Regulatory Intelligence Engine

**VeriFin** adalah sistem *Hybrid AI + Data Engineering* untuk menganalisis laporan keuangan dan dokumen regulasi secara terverifikasi—menggabungkan **Read-Only Text-to-SQL (DuckDB)** untuk perhitungan angka 100% deterministik dan **Hybrid RAG (Qdrant + Reranking)** untuk analisis narasi lengkap dengan sitasi halaman.

> 📄 **Dokumentasi Lengkap (Bahasa Indonesia):**
> - Deskripsi judul, tujuan, dan arsitektur: [docs/PROJECT_OVERVIEW.md](docs/PROJECT_OVERVIEW.md)
> - Panduan eksekusi step-by-step end-to-end: [docs/STEP_BY_STEP_GUIDE.md](docs/STEP_BY_STEP_GUIDE.md)

## Arsitektur (Week 1 Core)

```mermaid
flowchart LR
    A["Public Sources\n(SEC EDGAR API / IDX PDF)"] --> B["Ingestion & Parsing\n(sec_fetcher / pdf_parser)"]
    B --> C["DuckDB Warehouse\n(Verified Numbers)"]
    B --> D["Qdrant Vector Store\n(Hybrid Search + Metadata)"]
    C --> E["VeriFin Agent\n(Router + SQL Guardrail + Abstention)"]
    D --> E
    E --> F["FastAPI & CLI\n(Answer + SQL + Page Citations)"]
```

## Quickstart (Free Tier Ready)

1. **Install dependencies:**
   ```bash
   uv venv && source .venv/bin/activate
   uv pip install -e ".[dev]"
   ```

2. **Konfigurasi Free-Tier LLM:**
   ```bash
   cp .env.example .env
   ```
   Isi salah satu provider gratis di `.env`:
   - **Gemini Free Tier (Default):** `LLM_PROVIDER=gemini` + `GEMINI_API_KEY` dari Google AI Studio.
   - **Groq Free Tier:** `LLM_PROVIDER=groq` + `GROQ_API_KEY`.
   - **Ollama (100% Lokal):** `LLM_PROVIDER=ollama` + jalankan `ollama pull qwen2.5:7b`.

3. **Seed data sampel & uji coba:**
   ```bash
   verifin seed
   verifin ask "Bandingkan pertumbuhan laba bersih BBCA dan BBRI dari 2023 ke 2024"
   ```

4. **Ingest data publik nyata (SEC EDGAR — gratis tanpa API key):**
   ```bash
   verifin ingest-sec AAPL NVDA MSFT
   ```

5. **Ingest PDF lokal (misal Annual Report BEI/IDX):**
   ```bash
   verifin ingest-pdf data/raw/BBCA_AR_2024.pdf --company BBCA --year 2024
   ```

6. **Jalankan API Server:**
   ```bash
   verifin serve
   # Buka Swagger UI: http://localhost:8000/docs
   ```

## Roadmap 3 Minggu
- [x] **Week 1 (Core AI):** Dual-path DuckDB + Qdrant, Public SEC/PDF Ingestion, Hybrid Router Agent, Read-Only SQL Guardrail, Abstention, FastAPI & CLI, Unit Tests.
- [ ] **Week 2 (Production AI):** Golden Eval Suite (30–50 soal), Langfuse Observability, Semantic Caching & Model Routing Benchmark, MCP Server (`FastMCP`), Web UI.
- [ ] **Week 3 (Data Engineering):** Dagster Idempotent Pipelines (SHA-256 hashing), MinIO Bronze Storage, `dbt-core` Silver→Gold Marts, Data Quality Gates, GitHub Actions CI.
