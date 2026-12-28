# Panduan Eksekusi End-to-End (Sprint Guide): VeriFin

Panduan ini disusun sebagai **checklist eksekusi step-by-step dari nol sampai siap dipajang di GitHub, CV, dan portofolio freelance**. Seluruh direktori, kerangka modul, Makefile, CI workflow, dan starter file sudah disiapkan agar kamu bisa langsung *ngebut* hari ini juga.

---

## Peta Direktori Lengkap (Sudah Disiapkan)

```text
verifin/
├── .github/workflows/ci.yml           # GitHub Actions CI (Ruff + Pytest)
├── .env.example                       # Template konfigurasi Free-Tier LLM & Storage
├── Makefile                           # Shortcut perintah cepat (make seed, test, eval, serve)
├── Dockerfile & docker-compose.yml    # Container API + Qdrant (+ siap tambah MinIO/Langfuse)
├── data/
│   ├── raw/                           # [Bronze] Taruh file PDF laporan tahunan / JSON mentah di sini
│   ├── processed/                     # Hasil parsing Docling (Markdown / JSON tabel)
│   ├── warehouse/                     # File database DuckDB (verifin.duckdb)
│   └── evals/                         # Output JSON laporan evaluasi & benchmark
├── dbt_verifin/                       # [Fase 3] Proyek dbt-core (Silver & Gold + Data Quality)
│   ├── dbt_project.yml
│   ├── profiles.yml.example
│   ├── models/staging/                # Silver: stg_financial_metrics.sql + schema.yml
│   ├── models/marts/                  # Gold: mart_financial_ratios.sql + schema.yml
│   └── tests/                         # Custom SQL data quality assertions
├── docs/
│   ├── PROJECT_OVERVIEW.md            # Deskripsi judul, tujuan, dan arsitektur (Bahasa Indonesia)
│   └── STEP_BY_STEP_GUIDE.md          # Dokumen panduan ini
├── evals/
│   ├── golden_dataset.json            # Starter 12 soal uji (perluas ke 30–50 soal di Fase 2)
│   └── run_eval.py                    # Script runner evaluasi otomatis + metrik p95 latency
├── scripts/                           # Script utilitas tambahan (misal scraper/downloader)
├── src/verifin/
│   ├── agent/orchestrator.py          # [Fase 1] Router, Safe Text-to-SQL, Hybrid RAG, Abstention
│   ├── api/main.py                    # [Fase 1] FastAPI REST endpoints
│   ├── cache/                         # [Fase 2] Semantic Cache & Cost-Aware Model Router
│   ├── ingestion/                     # [Fase 1] SEC EDGAR API, PDF Parser (+ upgrade Docling)
│   ├── mcp_server/                    # [Fase 2] FastMCP Server (tools untuk Claude/Cursor/IDE)
│   ├── observability/                 # [Fase 2] Langfuse / Arize Phoenix tracing
│   ├── pipelines/                     # [Fase 3] Dagster asset pipeline + SHA-256 idempotency
│   └── storage/                       # [Fase 1] DuckDB Warehouse & Qdrant Vector Store
├── tests/
│   ├── test_week1_core.py             # Unit test Fase 1 (lulus 100% offline)
│   ├── test_week2_prod_ai.py          # Unit test Fase 2 (eval dataset, cache, MCP)
│   └── test_week3_data_eng.py         # Unit test Fase 3 (dbt, Dagster, quality gates)
└── ui/
    └── README.md                      # [Fase 2] Tempat Demo Web UI (Streamlit / Next.js)
```

---

## Fase 0: Setup Git, GitHub dari Awal & Lingkungan (Estimasi: 15–20 Menit)

### Langkah 0.1 — Konfigurasi Git di Laptop *(Lewati jika sudah pernah)*
Pastikan Git sudah terpasang (`git --version`), lalu atur nama, email GitHub, dan default branch `main`:
```bash
git config --global user.name "Nama Kamu"
git config --global user.email "email-github-kamu@example.com"
git config --global init.defaultBranch main
```

### Langkah 0.2 — Buat Repository Baru di GitHub
Pilih salah satu cara berikut:

**Opsi A — Lewat Browser (Paling Mudah):**
1. Buka `https://github.com/new`.
2. Isi **Repository name**: `verifin`.
3. Isi **Description**: `VeriFin — Hybrid Text-to-SQL & RAG Financial Intelligence Engine`.
4. Pilih **Public** (agar bisa dilihat recruiter dan GitHub Actions CI gratis penuh).
5. **PENTING:** Biarkan kosong (jangan centang) opsi *Add a README file*, *.gitignore*, maupun *License* agar tidak terjadi konflik saat push pertama.
6. Klik **Create repository**, lalu salin URL repo (contoh: `https://github.com/<username>/verifin.git`).

**Opsi B — Lewat GitHub CLI (`gh`), jika sudah terpasang:**
```bash
gh auth login
gh repo create verifin --public --description "VeriFin — Hybrid Text-to-SQL & RAG Financial Intelligence Engine"
```

### Langkah 0.3 — Inisialisasi Git Lokal & Push Pertama ke GitHub
Masuk ke folder proyek `verifin` di laptopmu (jika baru mulai dari folder kosong, buat dulu `mkdir verifin && cd verifin`):
```bash
cd verifin

# 1. Inisialisasi repository Git lokal dengan branch utama 'main'
git init -b main

# 2. Pastikan file rahasia (.env) TIDAK masuk daftar commit
git status

# 3. Stage semua file & buat commit pertama
git add .
git commit -m "chore: initial end-to-end project scaffold for VeriFin"

# 4. Hubungkan ke repository GitHub (ganti <username> dengan username GitHub-mu)
git remote add origin https://github.com/<username>/verifin.git

# 5. Verifikasi remote sudah benar
git remote -v

# 6. Push pertama kali ke GitHub
git push -u origin main
```

> **Catatan Autentikasi Push (HTTPS vs SSH):**
> - Jika diminta password saat `git push` lewat HTTPS, GitHub tidak lagi menerima password akun biasa—gunakan **Personal Access Token (PAT)** atau login via `gh auth login`.
> - Jika sudah memakai SSH key di laptop, gunakan URL `git@github.com:<username>/verifin.git`.

> **Workflow Profesional (Nilai Plus di Mata Recruiter):**  
> Untuk setiap fase, biasakan membuat branch terpisah agar histori commit & GitHub Actions CI terlihat seperti engineer profesional:
> ```bash
> git checkout -b feat/week1-core-ai
> # ... coding & test ...
> git add .
> git commit -m "feat(week1): real public data ingestion and verified hybrid agent"
> git push -u origin feat/week1-core-ai
> # Lalu buka Pull Request ke 'main' di GitHub dan merge setelah CI hijau!
> ```

### Langkah 0.4 — Setup Python Environment & Free-Tier LLM API Key
1. Buat virtual environment & install dependency awal:
   ```bash
   make setup
   # Atau manual tanpa make:
   # uv venv && uv pip install --python .venv/bin/python -e ".[dev]"
   ```
2. Pilih **salah satu** provider LLM gratis:
   - **Google Gemini Free Tier (Direkomendasikan — cepat & akurat untuk JSON/SQL):**  
     Ambil API key gratis di Google AI Studio (`aistudio.google.com/apikey`).
   - **Groq Free Tier (Alternatif super cepat):**  
     Ambil API key gratis di Groq Console (`console.groq.com/keys`).
   - **Ollama Lokal (100% offline & gratis):**  
     Jalankan `ollama pull qwen2.5:7b` di laptop.
3. Salin `.env.example` menjadi `.env` lalu isi API key milikmu (**jangan pernah commit file `.env`!**):
   ```bash
   cp .env.example .env
   # Edit .env dan masukkan GEMINI_API_KEY (atau GROQ_API_KEY)
   ```

### Langkah 0.5 — Verifikasi Environment & CI
```bash
make lint
make test
```
**Target Selesai Fase 0 (DoD):**
- [ ] Repo publik `verifin` aktif di GitHub dengan commit awal di branch `main`.
- [ ] Tab **Actions** di GitHub menampilkan workflow `VeriFin CI` berstatus hijau (*Passing*).
- [ ] File `.env` sudah terisi API key gratis dan terkonfirmasi tidak terlacak Git (`git status` bersih).
- [ ] `make lint` dan `make test` lulus 100% di lokal.

---

## Fase 1: Core AI Engineering & Data Publik Nyata (Hari 1 — Estimasi: 3–4 Jam)

### Langkah 1.1 — Uji Pipeline End-to-End dengan Data Sampel
```bash
make seed
.venv/bin/verifin ask "Berapa laba bersih BBCA pada 2024?"
.venv/bin/verifin ask "Apa faktor risiko utama BBCA tahun 2024?"
.venv/bin/verifin ask "Bandingkan pertumbuhan laba bersih BBCA dan BBRI 2023-2024 beserta risikonya"
.venv/bin/verifin ask "Berikan resep nasi goreng kampung"
```
Pastikan kamu melihat 4 rute berbeda bekerja sesuai fungsinya: **`SQL`**, **`RAG`**, **`HYBRID`**, dan **`ABSTAIN`**.

### Langkah 1.2 — Tarik Data Keuangan Publik Nyata dari SEC EDGAR (Gratis, Tanpa API Key)
```bash
make ingest-sec
# Atau pilih ticker spesifik:
.venv/bin/verifin ingest-sec AAPL NVDA MSFT GOOGL AMZN
```
Uji pertanyaan lintas emiten global:
```bash
.venv/bin/verifin ask "Bandingkan pertumbuhan revenue NVDA dan MSFT dari 2023 ke 2024"
```

### Langkah 1.3 — Ingest PDF Laporan Tahunan Publik (IDX/BEI atau SEC)
1. Unduh 2–4 file PDF laporan tahunan publik (misal dari situs Investor Relations BBCA, BBRI, BMRI, TLKM, atau SEC 10-K PDF) dan simpan di folder `data/raw/`.
   Contoh nama file: `data/raw/BBCA_AR_2024.pdf`.
2. Index ke Qdrant dengan metadata perusahaan dan tahun:
   ```bash
   .venv/bin/verifin ingest-pdf data/raw/BBCA_AR_2024.pdf --company BBCA --year 2024 --section annual_report
   ```
3. **Upgrade Parser ke Docling (Opsional tapi sangat bernilai di portofolio):**
   - Install extra parsing: `uv pip install --python .venv/bin/python -e ".[parsing]"`
   - Tambahkan fungsi `parse_pdf_with_docling()` di `src/verifin/ingestion/pdf_parser.py` yang menyimpan hasil Markdown + tabel ke `data/processed/` dan mengekstrak metrik utama (revenue, net_income, assets, equity) menggunakan `FreeLLMClient.generate_structured()` ke DuckDB.

### Langkah 1.4 — Uji REST API Server
```bash
make serve
```
Buka dokumentasi Swagger di `/docs` (port 8000) dan uji endpoint `GET /health` dan `POST /query`.

**Target Selesai Fase 1 (DoD):**
- [ ] Data sampel + minimal 3 emiten SEC EDGAR + minimal 2 PDF laporan tahunan berhasil terindeks.
- [ ] Pertanyaan SQL, RAG, Hybrid, dan Abstention bekerja akurat via CLI maupun FastAPI.
- [ ] Commit hasil: `git commit -m "feat(week1): real public data ingestion and verified hybrid agent"`.

---

## Fase 2: Production AI Engineering — Eval, Cache, Observability, MCP & UI (Hari 2–4)

Ini adalah fase yang membedakan **AI Engineer profesional** dari sekadar pembuat demo chatbot.

### Langkah 2.1 — Jalankan Baseline Evaluation Suite
1. Jalankan starter eval (12 soal):
   ```bash
   make eval
   ```
2. Perluas `evals/golden_dataset.json` menjadi **30–50 soal** mencakup data SEC & PDF yang sudah kamu ingest (misal: 15 soal SQL, 15 soal RAG, 10 soal Hybrid, 5–10 soal Abstention).
3. Tambahkan **LLM-as-a-Judge** di `evals/run_eval.py` untuk menilai *Faithfulness* (apakah setiap klaim didukung bukti) dan *Citation Precision* (skor 0–1).
4. **Catat angka Baseline** dari laporan JSON di `data/evals/` (Pass Rate %, Route Accuracy %, p95 Latency ms).

### Langkah 2.2 — Implementasi Semantic Cache & Model Routing (`src/verifin/cache/`)
1. Buat `src/verifin/cache/semantic_cache.py`:
   - Gunakan Qdrant collection khusus `verifin_semantic_cache`.
   - Saat pertanyaan masuk, cek kemiripan vektor pertanyaan terhadap cache. Jika `cosine_similarity >= 0.92`, langsung kembalikan jawaban cache (`latency < 50 ms`, biaya token `0`).
2. Buat `src/verifin/cache/router.py`:
   - Gunakan model cepat/ringan (misal `gemini-2.5-flash-lite` atau `qwen2.5:7b` lokal) untuk step `route_question`, dan model lebih kuat untuk sintesis `hybrid`.
3. Hubungkan ke `VeriFinAgent.query()` di `src/verifin/agent/orchestrator.py` dan tambahkan field `cache_hit: bool = False` di `QueryResponse`.
4. Jalankan ulang `make eval` (2 putaran untuk menguji cache hit) dan **bandingkan hasil Baseline vs Optimized**!

### Langkah 2.3 — Pasang Observability (`src/verifin/observability/`)
1. Install dependensi Production AI:
   ```bash
   uv pip install --python .venv/bin/python -e ".[prod-ai]"
   ```
2. Buat `src/verifin/observability/tracer.py` menggunakan **Langfuse** (cloud free tier atau self-hosted Docker) atau **Arize Phoenix** (100% lokal via OpenTelemetry).
3. Bungkus 4 tahap utama di `VeriFinAgent` (`route`, `sql_tool`, `rag_tool`, `synthesize`) agar setiap request menampilkan *trace tree*, *token usage*, dan *latency breakdown*.

### Langkah 2.4 — Bangun MCP Server (`src/verifin/mcp_server/server.py`)
1. Buat server berbasis `FastMCP` yang mengekspos 3 tool:
   - `run_verified_financial_sql(question: str)`
   - `search_financial_narratives(query: str, company: str | None, fiscal_year: int | None)`
   - `ask_verifin(question: str)`
2. Tambahkan unit test di `tests/test_week2_prod_ai.py` untuk memastikan schema tool MCP valid dan cache hit berfungsi.

### Langkah 2.5 — Buat Demo Web UI (`ui/app.py`)
1. Install Streamlit (`uv pip install --python .venv/bin/python streamlit`).
2. Buat `ui/app.py` yang memanggil `POST http://localhost:8000/query` dan menampilkan:
   - Kolom chat / input pertanyaan + contoh pertanyaan cepat (*preset buttons*).
   - Badge **Route** (`SQL` / `RAG` / `HYBRID` / `ABSTAIN`), **Cache Hit**, dan **Latency (ms)**.
   - Expander **"SQL Executed & Verified Table"** (menampilkan query + DataFrame hasil DuckDB).
   - Kartu **"Citations"** (nama PDF, nomor halaman, dan potongan kutipan).

**Target Selesai Fase 2 (DoD):**
- [ ] Golden Eval ≥ 30 soal berjalan otomatis dengan laporan JSON/Markdown tersimpan.
- [ ] Ada bukti angka *before vs after* dari Semantic Cache + Model Routing.
- [ ] Tracing observability tampil per langkah agent.
- [ ] MCP Server dapat dijalankan (`python -m verifin.mcp_server.server`).
- [ ] UI Streamlit berjalan mulus menampilkan jawaban, SQL, dan sitasi.
- [ ] Commit: `git commit -m "feat(week2): eval suite, semantic cache, observability, MCP server, and demo UI"`.

---

## Fase 3: Data Engineering Upgrade — Medallion dbt, Dagster & Quality Gates (Hari 5–7)

Fase ini mengubah VeriFin menjadi **AI-Ready Data Platform** yang sangat kuat di mata recruiter Data Engineer.

### Langkah 3.1 — Aktifkan Transformasi Medallion dengan `dbt-core` (`dbt_verifin/`)
1. Install dependensi Data Engineering:
   ```bash
   uv pip install --python .venv/bin/python -e ".[data-eng]"
   cp dbt_verifin/profiles.yml.example dbt_verifin/profiles.yml
   ```
2. Jalankan transformasi Silver (`stg_financial_metrics`) & Gold (`mart_financial_ratios`):
   ```bash
   cd dbt_verifin
   ../.venv/bin/dbt run --profiles-dir .
   ../.venv/bin/dbt test --profiles-dir .
   cd ..
   ```
3. Tambahkan **Custom Data Quality Tests** di `dbt_verifin/tests/`:
   - `assert_positive_revenue.sql`: gagal jika ada `revenue <= 0`.
   - `assert_valid_fiscal_year.sql`: gagal jika tahun fiskal di luar rentang wajar.
4. Perbarui `FinancialWarehouse.get_schema_summary()` di `src/verifin/storage/warehouse.py` agar Agent dapat membaca tabel Gold `mart_financial_ratios` (sehingga query rasio margin & YoY growth jadi jauh lebih pendek dan akurat!).

### Langkah 3.2 — Bangun Pipeline Idempoten Berbasis Dagster (`src/verifin/pipelines/`)
1. Buat `src/verifin/pipelines/manifest.py`:
   - Tambahkan tabel `ingestion_manifest (source_id PRIMARY KEY, sha256_hash, status, updated_at)` di DuckDB.
   - Setiap file PDF/JSON dihitung hash SHA-256-nya; jika hash sama dengan yang sudah tersimpan, proses parsing & embedding otomatis **di-skip** (*idempotent & incremental*).
2. Buat `src/verifin/pipelines/assets.py` dengan 5 Dagster Assets berantai:
   - `bronze_raw_files` (scan `data/raw/` & SEC API)
   - `silver_structured_metrics` (ekstraksi metrik ke DuckDB + Pydantic contract)
   - `gold_dbt_financial_marts` (jalankan `dbt run` + `dbt test` sebagai **Data Quality Gate**)
   - `silver_narrative_chunks` (parsing PDF ke chunk bernomor halaman)
   - `gold_qdrant_vector_sync` (**hanya berjalan jika Data Quality Gate lulus**, mencegah data cacat masuk ke Vector DB!)
3. Jalankan Dagster UI lokal:
   ```bash
   .venv/bin/dagster dev -m verifin.pipelines.assets
   ```
   Ambil screenshot grafik *Asset Lineage* Dagster untuk dimasukkan ke README!

### Langkah 3.3 — Tambahkan MinIO (Bronze Object Storage) & Update CI
1. Opsional tapi sangat bagus: tambahkan container `minio` ke `docker-compose.yml` untuk menyimpan raw PDF layaknya AWS S3 di produksi.
2. Perbarui `.github/workflows/ci.yml` agar selain `ruff` dan `pytest`, CI juga menjalankan `verifin seed` + `dbt run` + `dbt test`.
3. Lengkapi unit test di `tests/test_week3_data_eng.py` untuk menguji SHA-256 deduplication dan quality gate rejection.

**Target Selesai Fase 3 (DoD):**
- [ ] `dbt run` & `dbt test` lulus 100% membangun layer Silver & Gold di DuckDB.
- [ ] Pipeline Dagster berjalan idempoten (run ke-2 men-skip file yang tidak berubah) dan menampilkan lineage graph.
- [ ] Quality gate terbukti memblokir data rusak sebelum menyentuh Qdrant.
- [ ] `docker compose up --build` berhasil menghidupkan seluruh stack.
- [ ] Commit: `git commit -m "feat(week3): Dagster idempotent pipeline, dbt Medallion marts, and data quality gates"`.

---

## Fase 4: Packaging Portofolio & Showcase (Estimasi: 2–3 Jam)

Jangan lewatkan fase ini—di sinilah proyek teknis berubah menjadi **undangan interview dan klien freelance**.

### Checklist Final Sebelum Publish ke GitHub
1. **Lengkapi `README.md` dengan 4 elemen wajib:**
   - **Demo GIF / Video 60–90 detik** di bagian atas README (tunjukkan: pertanyaan Hybrid → muncul SQL + tabel + sitasi halaman → lanjut tes pertanyaan *out-of-scope* → sistem menolak menjawab).
   - **Diagram Arsitektur End-to-End** + screenshot **Dagster Lineage** dan **Trace Observability**.
   - **Tabel Benchmark Nyata (Contoh format):**
     | Metrik | Baseline (Pure RAG) | VeriFin (SQL + Hybrid RAG + Cache) |
     | :--- | :---: | :---: |
     | Exact Numeric Accuracy | ~55% | **96%+** |
     | Citation Precision | ~70% | **94%+** |
     | Abstention Rate (Out-of-Scope) | ~40% | **100%** |
     | p95 Latency (Cache Miss / Hit) | 2,800 ms | **1,400 ms / 45 ms** |
   - **Engineering Decisions & Trade-offs:** Jelaskan singkat kenapa memilih DuckDB + Qdrant, kenapa angka lewat SQL bukan LLM, kenapa pakai SHA-256 manifest, dan bagaimana arsitektur ini bisa di-scale ke cloud (Snowflake/BigQuery + S3 + Managed Qdrant).
2. **Push ke GitHub Publik & Pastikan Badge CI Hijau:**
   - Buat repository publik `verifin` di GitHub, push semua commit dengan history yang rapi, lalu pastikan workflow `.github/workflows/ci.yml` berstatus **Passing (Hijau)**.
3. **Publikasi & CV Bullet Points:**
   - Tulis 1 post teknis singkat di LinkedIn (masalah → arsitektur → 1 demo video + 1 grafik benchmark + link GitHub).
   - Siapkan 2 versi bullet CV (versi **AI Engineer** & versi **Data Engineer**) memakai angka asli dari laporan `data/evals/`.
