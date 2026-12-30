# Detail Proyek: VeriFin — Verified Financial & Regulatory Intelligence Engine

Dokumen ini menjelaskan secara lengkap konsep, makna judul, tujuan bisnis dan teknis, arsitektur terkini, rincian peningkatan keandalan (*engineering hardening*), strategi *free-tier*, serta hasil evaluasi dan rencana pengembangan proyek portofolio **VeriFin**.

---

## 1. Deskripsi Judul Proyek

### Nama Singkat (Brand / Repo)
**VeriFin** *(Verified Financial & Regulatory Intelligence Engine)*

### Makna di Balik Judul
* **Veri (*Verified / Verifiable*):** Setiap jawaban sistem **wajib dapat diverifikasi**. Semua perhitungan angka dieksekusi oleh mesin SQL deterministik (anti-halusinasi), setiap fakta menyertakan sitasi sumber dokumen & nomor halaman persis, dan pertanyaan di luar cakupan ditolak secara aman (*abstention*).
* **Fin (*Financial & Regulatory*):** Fokus pada dokumen bernilai tinggi yang menggabungkan tabel numerik kompleks dan narasi panjang—seperti laporan keuangan/tahunan perusahaan (emiten BEI/IDX dan filing publik SEC 10-K) serta dokumen regulasi (OJK, pajak, kebijakan publik).
* **Intelligence Engine:** Bukan sekadar "chatbot PDF sederhana", melainkan **mesin analitik & riset end-to-end** yang menyatukan *AI Engineering* dan *Data Engineering*.

### Variasi Judul untuk CV / LinkedIn / Freelance
* **AI Engineer:** *VeriFin: Self-Healing Hybrid Text-to-SQL & RAG Financial Research Engine with Automated Evals and MCP Server*
* **Data Engineer:** *VeriFin: End-to-End AI-Ready Financial Data Pipeline (DuckDB/dbt Medallion, Dagster Idempotency, & Vector Sync Quality Gates)*
* **Freelance / Klien Bisnis:** *VeriFin: Sistem Riset & Audit Dokumen Keuangan Otomatis Berbasis AI Tanpa Halusinasi Angka*

---

## 2. Masalah Nyata (*Problem Statement*) & Tujuan Proyek

### Masalah yang Diselesaikan
1. **RAG standar gagal pada tabel & hitungan angka** (sering salah hitung YoY, rasio, atau perbandingan lintas tahun).
2. **Kurangnya auditabilitas** (jawaban tanpa query transparan dan tanpa nomor halaman tidak dapat dipercaya di sektor keuangan/legal).
3. **LLM di produksi rentan gagal diam-diam** (output JSON terbungkus schema, `LIMIT 1` memotong data pembanding, SQL `BinderException`, serta error HTTP `429`/`503`/timeout pada API).

### Tujuan Utama
* **Teknis:** Menghadirkan arsitektur *dual-path* (DuckDB SQL + Qdrant Hybrid RAG) dengan *guardrail* keamanan, *self-healing SQL*, *deterministic citation provenance*, dan evaluasi otomatis terukur.
* **Karier:** Menjadi 1 proyek *flagship* yang kuat untuk melamar **AI Engineer**, **Data Engineer**, maupun sebagai fondasi proyek **Freelance** automasi dokumen.

---

## 3. Arsitektur Terkini & Mekanisme Keandalan (*Engineering Hardening*)

```mermaid
flowchart TD
    S["Sumber Data Publik\n(SEC EDGAR API & PDF Laporan Tahunan IDX/OJK)"] --> I["Ingestion & Parsing\n(sec_fetcher, pdf_parser)"]

    I -->|"Data Numerik Terstruktur"| W["DuckDB Analytical Warehouse\n(Tabel financial_metrics - Idempoten)"]
    I -->|"Narasi + Metadata Halaman"| V["Qdrant Vector Store\n(FastEmbed + Lexical Reranking)"]

    U["Pertanyaan Pengguna\n(CLI / FastAPI / UI / MCP)"] --> R["Query Router Agent\n(Native Structured Output)"]

    R -->|"sql / hybrid"| T1["Self-Healing Read-Only Text-to-SQL\n(Anti-DDL + Anti-LIMIT-1 + Auto-Repair + Provenance)"]
    R -->|"rag / hybrid"| T2["Hybrid Search + Metadata Filter\n(Filter Emiten & Tahun Fiskal)"]
    R -->|"abstain"| AB["Abstention Guardrail\n(Tolak Pertanyaan di Luar Domain)"]

    W <--> T1
    V <--> T2

    T1 --> SYN["Synthesis & Verified Citation Layer\n(SQL Evidence + Verified Sources + Excerpts)"]
    T2 --> SYN
    SYN --> OUT["Response JSON Terverifikasi\n(Jawaban, SQL, Hasil Tabel, Sitasi, Latency)"]
```

### 6 Upgrade Produksi yang Sudah Diterapkan (Hasil Iterasi Nyata)
1. **Native Structured Outputs + JSON Auto-Unwrap & Repair (`src/verifin/llm.py`):**  
   Mengaktifkan `response_schema` (Gemini) dan `json_object` (Groq/Ollama), menggunakan panduan field datar agar model tidak membungkus output dalam key `"properties"`, ditambah *unwrap* otomatis & 1x *validation repair retry*.
2. **Resilient API Client (`src/verifin/llm.py`):**  
   *Exponential backoff* otomatis untuk HTTP `429` (rate limit), `502`/`503`/`504` (high demand), `ConnectTimeout`, dan `RemoteProtocolError`, serta pembatasan `max_tokens` (`512` JSON / `800` sintesis) agar aman di kuota OTPM free tier.
3. **Self-Healing Text-to-SQL Loop (`src/verifin/agent/orchestrator.py`):**  
   Jika DuckDB melempar `duckdb.Error` (misal `BinderException` akibat `GROUP BY`), pesan error persis dari DuckDB dikirim kembali ke LLM untuk memperbaiki query secara otomatis (tetap memblokir keras `ValueError` keamanan anti-DDL/SQL injection).
4. **Deterministic Multi-Company Comparison Guardrail (`src/verifin/agent/orchestrator.py`):**  
   Menghapus `LIMIT 1` secara deterministik pada query perbandingan multi-emiten (misal `IN ('BBCA', 'BBRI')`) sehingga semua perusahaan yang dibandingkan selalu tampil dan mencegah *false abstention*.
5. **Deterministic SQL Provenance Fallback (`src/verifin/agent/orchestrator.py`):**  
   Membaca semua kolom `source_doc*` (termasuk `source_doc_2023`/`source_doc_2024` pada *self-join*) dan otomatis menarik metadata dokumen dari DuckDB jika query agregasi tidak menyertakan kolom sumber.
6. **Resilient Eval Runner (`evals/run_eval.py`):**  
   Mendukung pencocokan angka format titik (`.`) maupun koma Indonesia (`,`), isolasi error per soal agar evaluasi tidak berhenti di tengah jalan, serta pencatatan laporan JSON dan p95 latency di `data/evals/`.

---

## 4. Rincian Modul Proyek

| File / Direktori | Peran Utama |
| :--- | :--- |
| `src/verifin/config.py` | Konfigurasi terpusat (`pydantic-settings`): provider LLM gratis, Model Routing, Semantic Cache, Tracing/Langfuse, DuckDB & Qdrant. |
| `src/verifin/schemas.py` | Kontrak data Pydantic (`CompanyProfile`, `FinancialMetric`, `NarrativeChunk`, `RouteDecision`, `Citation`, `SpanRecord`, `QueryResponse`). |
| `src/verifin/llm.py` | `FreeLLMClient` untuk **Groq**, **Gemini**, & **Ollama** dengan *native structured output*, *auto-unwrap*, *repair retry*, `max_tokens` cap, *fast/strong routing*, & *cross-provider auto-failover*. |
| `src/verifin/storage/warehouse.py` | DuckDB Star Schema (`dim_companies` + `financial_metrics` + `ingestion_manifest`) + deteksi otomatis Gold dbt marts + guardrail ketat *read-only SQL*. |
| `src/verifin/storage/vector_store.py` | Qdrant + embedding lokal gratis (`FastEmbed`) dengan filter metadata dan *hybrid lexical+dense reranking*. |
| `src/verifin/ingestion/` | `sec_fetcher.py` (30 ticker utama SEC EDGAR + lookup dinamis ~10.000 emiten AS + 20 narasi 10-K terkurasi), `pdf_parser.py` (chunk PDF bernomor halaman), `sample_seed.py` (20 emiten blue-chip BEI lintas 8 sektor, 360 metrik FY2022–2024 & 40 narasi). |
| `src/verifin/cache/` | `semantic_cache.py` (Qdrant Semantic Cache ~11,5 ms avg / 13,5 ms p95 + auto-invalidation) & `router.py` (Fast/Strong Model Router + Failover Chain). |
| `src/verifin/observability/` | `tracer.py`: step-by-step timed spans ke `data/traces/traces.jsonl` + opsional auto-export ke **Langfuse**. |
| `src/verifin/mcp_server/` | `server.py`: **FastMCP Server** (`verifin mcp`) mengekspos 4 tool terverifikasi ke Claude Desktop / Cursor / AI client. |
| `src/verifin/agent/orchestrator.py` | `VeriFinAgent`: Cache, Multi-Turn Follow-up Context Resolver, Inventory SQL Fast-Path, Self-Healing Text-to-SQL, Multi-Company Guardrail, Provenance Fallback, Hybrid RAG, Tracing, & Abstention. |
| `src/verifin/pipelines/` & `dbt_verifin/` | `manifest.py` (SHA-256 deduplication), `quality_gate.py` (validasi akuntansi `Assets = Liabilities + Equity`), `runner.py`, `assets.py` (Dagster Lineage), dan `dbt_verifin/` (Silver → Gold `mart_financial_ratios` & `mart_sector_benchmarks`). |
| `src/verifin/api/` & `cli.py` | FastAPI REST & **Carbon-Obsidian Dark Terminal Web UI** (`verifin serve` → `http://localhost:8000` + `/api/upload-pdf`, Head-to-Head Base-100 Comparator, Sector Scorecard, CSV/Markdown export, Live Watchlist Tape, Trace Waterfall), plus CLI `verifin` dan legacy `ui/app.py`. |
| `evals/` & `tests/` | `golden_dataset.json` (18 soal multi-sektor) + Cold vs Warm benchmark runner + 25 unit/integration tests offline + dual-job GitHub Actions CI (Pytest + dbt tests). |

---

## 5. Progres Evaluasi Terverifikasi

| Tahap | Pass Rate | Temuan & Perbaikan Kunci |
| :--- | :---: | :--- |
| **Baseline Awal** | **10/12 (83.33%)** | `sql-02` gagal sitasi pada query YoY; `sql-03` gagal angka karena LLM menulis `LIMIT 1`. |
| **Iterasi 2** | **11/12 (91.67%)** | SQL provenance fallback + deterministic `LIMIT 1` guardrail + self-healing SQL membuat **SQL 4/4 (100%)**. |
| **Iterasi 3 (Hardened + Cache)** | **12/12 (100%)** | YoY base values + Indonesian comma-decimal matching + Semantic Cache (**~11.5 ms avg / 13.5 ms p95** saat Warm Cache Hit) + diperluas ke **18 kasus multi-sektor**. |

---

## 6. Strategi *Free-Tier Stack* (Relevan Akhir 2026)

* **LLM Gratis:**
  * **Groq Free Tier:** `openai/gpt-oss-20b` (fast tier) & `openai/gpt-oss-120b` (strong tier).
  * **Google Gemini Free Tier:** `gemini-3.5-flash-lite` (fast tier) & `gemini-helium` (strong tier).
  * **Lokal 100% Offline:** Ollama (`qwen2.5:7b`).
* **Embedding:** `FastEmbed` (`BAAI/bge-small-en-v1.5`) — 100% lokal & gratis.
* **Storage & Data Eng:** DuckDB + `dbt-core` + Dagster + Qdrant embedded local (atau Docker via `docker-compose.yml`).

---

## 7. Status Penyelesaian (End-to-End Portfolio Blueprint Complete)

1. **Fase 1 (Core AI) — Selesai:** Dual-path DuckDB + Qdrant, Hybrid Router, Self-Healing SQL, Deterministic Provenance, Abstention, FastAPI & CLI.
2. **Fase 2 (Production AI) — Selesai:** Golden Eval 100% (diperluas ke 18 soal multi-sektor), Semantic Cache (~11.5 ms avg / 13.5 ms p95), Model Routing & Auto-Failover, Step Tracing (`traces.jsonl` + Langfuse), dan MCP Server (`FastMCP`).
3. **Fase 3 (Data Engineering & Scale) — Selesai:** Star Schema **50 emiten built-in** (**20 blue-chip BEI lintas 8 sektor** + **30 ticker utama SEC EDGAR** + lookup dinamis ~10.000 emiten AS + 60 narasi bersitasi), `dbt-core` Medallion (`mart_financial_ratios` & `mart_sector_benchmarks`, 18/18 tests), SHA-256 Idempotent Manifest, Data Quality Gate (menangkap & memperbaiki 11 bug neraca komparatif SEC XBRL + rekonsiliasi bank & mezzanine equity), dan Dagster Asset Lineage.
4. **Fase 4 (Dark Terminal Web Studio & Career Kit) — Selesai:** Custom **Carbon-Obsidian Dark Financial Terminal** SPA dilayani langsung oleh FastAPI (`verifin serve`, zero Node.js, zero CDN chart) dengan **Head-to-Head Base-100 Stock Comparator**, **Sector Scorecard & Panduan Rasio Awam**, **Drag-and-Drop PDF Upload**, **Multi-Turn Follow-Up Context**, **CSV & Markdown Export**, dual-job CI (25 Pytest + 18 dbt tests + 5/5 Quality Gate), serta paket karier lengkap di [docs/PORTFOLIO_KIT.md](PORTFOLIO_KIT.md).
