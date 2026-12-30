# VeriFin — Portfolio & Career Readiness Kit (Intern / Full-Time / Freelance)

Dokumen ini adalah panduan siap pakai untuk memaketkan proyek **VeriFin** (`https://github.com/Hxnss/Verifin`) ke dalam **CV/Resume**, **LinkedIn**, **Video Demo 90 Detik**, **GitHub Showcase**, **Technical Interview**, dan **Proposal Freelance**. Semua angka di bawah ini 100% nyata berdasarkan hasil eksekusi & benchmark proyek Anda.

---

## 1. ATS-Ready CV / Resume Bullets

Pilih versi yang paling cocok dengan posisi yang Anda lamar (gunakan **English** untuk perusahaan multinasional/startup tech, atau **Bahasa Indonesia** untuk BUMN/korporasi lokal).

### A. Track: AI Engineer (English — ATS Optimized)
**VeriFin — Hybrid Text-to-SQL & RAG Financial Intelligence Engine** | *Python, DuckDB, Qdrant, FastEmbed, FastAPI, FastMCP, Streamlit* | [GitHub](https://github.com/Hxnss/Verifin)
- Architected a dual-path anti-hallucination financial research agent separating **self-healing read-only Text-to-SQL (DuckDB)** for deterministic arithmetic from **Hybrid RAG (Qdrant + local FastEmbed + lexical reranking)** with strict document/page citations and out-of-scope abstention.
- Improved automated Golden Eval pass rate from **83.3% (10/12) to 100% (12/12)** across 3 measurable iterations by adding native JSON schema unwrapping, DuckDB error self-healing retries, deterministic multi-company `LIMIT 1` removal, and SQL citation provenance fallback (later expanded to 18 multi-sector eval cases).
- Engineered a **Qdrant Semantic Cache** (`11.5 ms avg` / `13.5 ms p95` warm cache latency, zero LLM calls on hit) with automatic invalidation on data updates, paired with a **Fast/Strong Model Router** and cross-provider auto-failover (**Groq <-> Gemini**).
- Built full observability and tool integration: step-by-step latency trace waterfall (`traces.jsonl` + optional Langfuse export + `GET /traces`), a **Model Context Protocol (`FastMCP`) server** exposing 4 verified financial tools to AI clients, and a 4-tab **Streamlit** dashboard.

### B. Track: Data Engineer (English — ATS Optimized)
**VeriFin — AI-Ready Financial Medallion Data Platform & Quality Gate** | *Python, DuckDB, dbt-core, Dagster, SEC EDGAR XBRL, Qdrant, GitHub Actions* | [GitHub](https://github.com/Hxnss/Verifin)
- Designed an end-to-end **Bronze -> Silver -> Gold Medallion Star Schema** (`dim_companies`, `financial_metrics`, `stg_financial_metrics`, `mart_financial_ratios`, `mart_sector_benchmarks`) covering **20 public companies across 9+ sectors** (8 IDX blue-chips + 12 live SEC EDGAR 10-K tickers) using **DuckDB** and **dbt-core**.
- Implemented **SHA-256 content-hashed idempotent ingestion manifests** and **Dagster Software-Defined Asset lineage**, skipping redundant parsing/embedding runs on unchanged sources while automatically invalidating downstream vector caches on new data.
- Built a deterministic **5-contract Accounting Data Quality Gate** (plus **18 automated dbt tests** in CI) that halts Qdrant vector synchronization on schema or accounting violations; caught **11 real balance-sheet discrepancies** (up to **USD 62.25B** on MSFT FY2025) from live SEC EDGAR XBRL comparative-period tags and resolved them deterministically via `(end_date, -tag_priority, filed_date)` alignment and full-year duration filtering.
- Automated dual-job **GitHub Actions CI** running `ruff`, **19 pytest unit/integration tests**, `dbt run`, `dbt test` (18/18), and `verifin quality-check` (5/5) on every push and pull request.

### C. Track: Hybrid AI / Data Engineer (Bahasa Indonesia)
**VeriFin — Platform Riset Keuangan Hybrid AI & Data Engineering** | *Python, DuckDB, dbt, Dagster, Qdrant, FastAPI, FastMCP, Streamlit* | [GitHub](https://github.com/Hxnss/Verifin)
- Membangun arsitektur *dual-path* anti-halusinasi yang memisahkan **Self-Healing Read-Only Text-to-SQL (DuckDB + dbt Gold Marts)** untuk akurasi angka deterministik dan **Hybrid RAG (Qdrant + FastEmbed)** untuk narasi bersitasi nomor halaman, mencakup **20 saham publik lintas sektor** (8 blue-chip BEI + 12 saham global SEC EDGAR).
- Menaikkan akurasi *Golden Evaluation Suite* dari **83,3% menjadi 100% (12/12)** melalui *self-healing SQL*, *deterministic provenance fallback*, dan *guardrail* perbandingan multi-emiten, serta memangkas latensi query berulang hingga **13,5 ms p95** lewat *Qdrant Semantic Cache* & *cross-provider failover* (Groq ↔ Gemini).
- Mengimplementasikan pipeline **Bronze → Silver → Gold** dengan **dbt-core (18/18 tests)**, **SHA-256 idempotent manifest**, **Dagster Asset Lineage**, dan **Accounting Data Quality Gate** yang sukses mendeteksi & memperbaiki 11 anomali neraca asli (selisih hingga USD 62,25 miliar) pada data publik SEC EDGAR XBRL sebelum masuk ke Vector DB.

---

## 2. LinkedIn Technical Launch Post (Siap Posting)

> **Tips Posting LinkedIn:** Lampirkan **video demo 60–90 detik** atau **4 screenshot carousel** (1. Diagram arsitektur, 2. Streamlit 4-tab UI, 3. Terminal `verifin quality-check` sebelum vs sesudah menangkap bug SEC XBRL, 4. Trace Waterfall & Warm Cache 13.5 ms). Taruh link GitHub di isi post atau komentar pertama.

### Versi Bahasa Indonesia (Rekomendasi Utama)
```text
Kebanyakan proyek "Chat with PDF" gagal di 1 hal paling krusial untuk bisnis keuangan: LLM sering halusinasi saat menghitung angka, dan pipeline datanya jarang punya validasi akuntansi.

Selama liburan ini, saya membangun VeriFin — sebuah platform Hybrid AI + Data Engineering (100% pakai free-tier & open-source stack) untuk riset laporan keuangan yang bisa diaudit.

Yang paling menarik justru terjadi saat saya baru menyalakan Accounting Data Quality Gate (Assets = Liabilities + Equity) pada data publik 10-K SEC EDGAR (AAPL, MSFT, NVDA):

🚨 Pipeline langsung STOP otomatis dan menangkap 11 pelanggaran neraca asli — termasuk selisih USD 62,25 MILIAR pada laporan Microsoft FY2025!

Setelah ditelusuri ke JSON XBRL SEC EDGAR:
Satu dokumen 10-K FY2025 ternyata menempelkan tag "fy": 2025 juga ke kolom komparatif FY2024 dan saldo awal ekuitas FY2023. Fetcher naive yang mengambil baris pertama per `fy` otomatis mencampur Assets 2024 dengan Equity 2023!

Kalau tidak ada Data Quality Gate sebelum sinkronisasi Vector DB, angka rusak itu bakal langsung dikonsumsi AI dan menghasilkan analisis yang terlihat meyakinkan tapi salah total.

Beberapa hal yang saya bangun di VeriFin:
1️⃣ Dual-Path Anti-Hallucination Engine: Self-healing Read-Only Text-to-SQL (DuckDB) untuk angka deterministik + Hybrid RAG (Qdrant + FastEmbed) untuk narasi bersitasi nomor halaman + Abstention Guardrail.
2️⃣ Eval-Driven Engineering: Menaikkan akurasi Golden Eval dari 83,3% → 100% (12/12) lewat 3 iterasi terukur (diperluas ke 18 kasus lintas sektor).
3️⃣ Production AI Stack: Qdrant Semantic Cache (p95 turun ke 13,5 ms!), Fast/Strong Model Router + auto-failover Groq ↔ Gemini, Trace Waterfall (JSONL + Langfuse hook), FastMCP Server, dan 4-tab Streamlit UI.
4️⃣ AI-Ready Data Engineering: Star Schema 20 saham (8 blue-chip BEI lintas 5 sektor + 12 saham global SEC EDGAR), dbt Medallion (Silver → Gold ratios & sector benchmarks + 18/18 dbt tests), SHA-256 idempotent manifest, Dagster Asset Lineage, dan dual-job GitHub Actions CI.

Full source code, arsitektur, dan dokumentasi ada di GitHub:
🔗 https://github.com/Hxnss/Verifin

Terbuka untuk diskusi teknis, masukan arsitektur, maupun peluang intern / full-time / freelance di bidang AI Engineering & Data Engineering! 🚀

#AIEngineering #DataEngineering #DuckDB #dbt #Qdrant #RAG #TextToSQL #MCP #Dagster #Python #Portfolio
```

### Versi English (Global / International Tech Recruiters)
```text
Most "Chat with your PDF" demos break on day one in finance: LLMs hallucinate arithmetic, and pipelines silently push corrupted data into vector databases.

This break, I built VeriFin — an end-to-end Hybrid AI + Data Engineering platform for verifiable financial research using DuckDB, dbt, Dagster, Qdrant, FastAPI, FastMCP, and Streamlit (running 100% on free-tier/open-source infrastructure).

The best engineering moment happened right after turning on our Accounting Data Quality Gate (Assets = Liabilities + Equity) against live SEC EDGAR 10-K filings (AAPL, MSFT, NVDA):

🚨 The gate immediately blocked downstream vector sync after catching 11 real balance-sheet violations — including a USD 62.25B discrepancy on Microsoft FY2025.

Root cause? SEC EDGAR `companyfacts` stamps prior-year comparative columns inside a FY2025 10-K with the same `"fy": 2025` field, ordered before the actual 2025 row. A naive parser mixes FY2024 Assets/Liabilities with FY2023 Equity. Enforcing `(end_date, -tag_priority, filed_date)` alignment + 330–400 day full-year duration filters dropped violations from 11 to 0 (5/5 PASS), locked in with regression tests.

What's inside VeriFin:
• Dual-path Agent: Self-healing read-only Text-to-SQL (DuckDB Gold marts) + Qdrant Hybrid RAG (FastEmbed + lexical reranking) with exact page citations & abstention guardrail.
• Measurable Eval Iterations: Golden Eval improved from 83.3% (10/12) → 100% (12/12), expanded to 18 multi-sector test cases.
• Production AI Serving: Qdrant Semantic Cache (13.5 ms p95 on warm hits), Fast/Strong Model Routing + Groq ↔ Gemini auto-failover, step-by-step Trace Waterfall (JSONL + Langfuse hook), FastMCP Server, and 4-tab Streamlit UI.
• AI-Ready Data Pipeline: 20 public stocks across 9+ sectors (8 IDX blue-chips + 12 SEC tickers), dbt Medallion (`mart_financial_ratios`, `mart_sector_benchmarks`, 18/18 tests), SHA-256 idempotent manifest, Dagster lineage, and dual-job GitHub Actions CI.

Explore the codebase & architecture here:
🔗 https://github.com/Hxnss/Verifin

Open to AI Engineering / Data Engineering internships, roles, and freelance collaborations!

#AIEngineer #DataEngineer #LLM #RAG #DuckDB #dbt #Dagster #Qdrant #MCP #Python
```

---

## 3. Skrip Video Demo 90 Detik (OBS / Loom)

Rekam layar 1080p dengan 2 jendela siap buka: **Terminal PowerShell** dan **Browser (`streamlit run ui/app.py`)**.

| Detik | Visual di Layar | Narasi / Voiceover Singkat |
| :---: | :--- | :--- |
| **0:00 – 0:12** | Buka halaman GitHub `Hxnss/Verifin` (tunjukkan badge hijau CI + diagram Mermaid). | *"Halo, ini VeriFin — platform Hybrid AI & Data Engineering untuk analisis laporan keuangan tanpa halusinasi angka, mencakup 20 saham BEI dan global SEC EDGAR."* |
| **0:12 – 0:30** | PowerShell: jalankan `verifin pipeline-run` (tunjukkan SHA-256 skip idempoten) lalu `verifin quality-check` (5/5 hijau). | *"Di sisi Data Engineering, pipeline Bronze-Silver-Gold dibangun dengan DuckDB, dbt, dan SHA-256 manifest agar idempoten. Sebelum masuk ke Vector DB, Data Quality Gate memverifikasi 5 kontrak akuntansi termasuk `Assets = Liabilities + Equity` — yang bahkan sempat menangkap bug real USD 62 miliar di API SEC EDGAR."* |
| **0:30 – 0:55** | Browser Streamlit **Tab 1 (Research Assistant)**: ketik *"Bandingkan ROE dan Net Profit Margin BBCA, BBRI, BMRI, dan BBNI di 2024"* → tampil jawaban + SQL transparan + tabel + sitasi. | *"Saat pengguna bertanya soal angka dan rasio, Router mengirimkannya ke Read-Only Self-Healing Text-to-SQL di atas Gold Mart dbt — bukan menebak dari teks. Semua SQL, tabel hasil, dan sitasi dokumen ditampilkan transparan."* |
| **0:55 – 1:10** | Kirim ulang pertanyaan yang sama/mirip → tunjukkan badge **CACHE HIT (~12 ms)**, lalu pindah ke **Tab 3 (Trace Waterfall)**. | *"Untuk pertanyaan berulang atau mirip secara semantik, Qdrant Semantic Cache merespons dalam belasan milidetik tanpa memanggil API LLM. Di Tab Trace Waterfall, setiap langkah tercatat lengkap durasi dan provider-nya."* |
| **1:10 – 1:25** | Klik **Tab 2 (Market Explorer & Quality Gate)** tunjukkan grafik perbandingan rasio 8 saham BEI & saham AS, lalu sekilas tunjukkan **Tab 4 (Eval & Benchmarks)**. | *"Tab Market Explorer memvisualisasikan perbandingan rasio lintas sektor dari Gold Marts, sementara Tab Benchmarks mencatat progres evaluasi dari 83% ke 100% dan perbandingan Cold vs Warm Cache."* |
| **1:25 – 1:30** | Kembali ke halaman GitHub repo. | *"VeriFin juga menyediakan FastMCP Server untuk Claude/Cursor dan CI otomatis untuk Pytest + dbt tests. Link repo ada di deskripsi — terima kasih!"* |

---

## 4. Checklist Poles GitHub & Screenshot

Lakukan 4 hal cepat ini di halaman web `https://github.com/Hxnss/Verifin` (butuh ~3 menit):

1. **Edit Bagian "About" (ikon gir di kanan atas repo):**
   - **Description:**
     `Hybrid AI + Data Engineering financial research engine: Self-Healing Text-to-SQL (DuckDB + dbt Medallion), Qdrant Hybrid RAG & Semantic Cache, Accounting Data Quality Gate, Dagster Lineage, FastMCP & Streamlit UI.`
   - **Topics (isi 10 tag SEO recruiter):**
     `ai-engineering`, `data-engineering`, `duckdb`, `dbt`, `dagster`, `qdrant`, `rag`, `text-to-sql`, `mcp`, `python`
2. **Pin Repositori di Profil GitHub Anda:** Jadikan `Verifin` sebagai **Pinned Repo #1** di profil `github.com/Hxnss`.
3. **Ambil 4 Screenshot Terbaik (opsional simpan di `docs/screenshots/` atau pakai langsung di LinkedIn):**
   - `01_streamlit_research.png`: Tab 1 menampilkan jawaban multi-bank + panel SQL + Citations.
   - `02_market_explorer_quality.png`: Tab 2 menampilkan chart perbandingan sektor + tabel 5/5 Data Quality Gate PASS.
   - `03_trace_waterfall.png`: Tab 3 menampilkan Trace Waterfall + latency breakdown.
   - `04_ci_green_checks.png`: Tab GitHub Actions menampilkan kedua job CI hijau (`Ruff Lint & Pytest` + `dbt Medallion & Accounting Quality Gate`).

---

## 5. Technical Interview Cheat-Sheet (8 Pertanyaan Favorit + Jawaban STAR)

1. **"Kenapa tidak pakai pure RAG saja untuk laporan keuangan?"**
   - *Jawaban:* Dense vector retrieval hebat untuk narasi (strategi, faktor risiko, catatan kaki), tapi buruk untuk agregasi, selisih YoY, dan rasio lintas perusahaan karena angka terpotong di berbagai chunk dan LLM rawan salah aritmetika. VeriFin memakai **Compound Router** yang memisahkan jalur **Read-Only Text-to-SQL (DuckDB Gold Marts)** untuk determinisme numerik dan **Hybrid RAG (Qdrant + FastEmbed)** untuk konteks naratif bersitasi halaman.

2. **"Bagaimana Anda mencegah SQL Injection atau query berbahaya dari LLM?"**
   - *Jawaban:* *Defense-in-depth* di [`FinancialWarehouse.execute_readonly_sql`](../src/verifin/storage/warehouse.py): (1) menolak multi-statement (`;`), (2) wajib diawali `SELECT` atau `WITH`, (3) regex blocklist keras untuk keyword DDL/DML (`DROP`, `DELETE`, `INSERT`, `UPDATE`, `ALTER`, `ATTACH`, `COPY`, `EXPORT`, `PRAGMA`), dan (4) `ValueError` keamanan tidak pernah masuk *self-healing retry loop* — hanya `duckdb.Error` (seperti syntax/BinderException) yang boleh diperbaiki ulang.

3. **"Ceritakan bug tersulit yang Anda temukan dan bagaimana menyelesaikannya (STAR)."**
   - **Situation:** Setelah menambahkan *Accounting Data Quality Gate* (`Assets = Liabilities + Equity`) di Fase 3 dan menjalankannya pada data live SEC EDGAR (`AAPL`, `MSFT`, `NVDA`), pipeline memblokir sinkronisasi dengan **11 pelanggaran neraca** (selisih hingga USD 62,25B pada MSFT FY2025).
   - **Task:** Menemukan penyebab ketidakseimbangan neraca pada data resmi pemerintah AS dan memastikan parser aman untuk semua 12 emiten SEC.
   - **Action:** Menginspeksi payload `companyfacts` XBRL dan menemukan bahwa dokumen 10-K FY2025 melabeli angka komparatif FY2024 dan FY2023 dengan `"fy": 2025` yang sama, diurutkan sebelum baris 2025. Saya refactor parser ke [`parse_sec_companyfacts`](../src/verifin/ingestion/sec_fetcher.py) dengan seleksi maksimum `(end_date, -tag_priority, filed_date)` lintas tag XBRL plus filter durasi 330–400 hari untuk metrik *flow*, serta menambah unit regression test.
   - **Result:** Pelanggaran turun dari **11 → 0 (`5/5 PASS`)** pada data live SEC EDGAR tanpa menurunkan kualitas validasi akuntansi.

4. **"Bagaimana Anda mengukur kualitas sistem AI, bukan cuma 'kelihatannya bagus'?"**
   - *Jawaban:* Membangun *Golden Evaluation Suite* ([`evals/run_eval.py`](../evals/run_eval.py)) yang menguji 4 dimensi deterministik: akurasi routing, ketepatan abstention, kesesuaian angka (mendukung format desimal `.` dan `,` Indonesia), serta keberadaan sitasi. Melalui 3 iterasi, akurasi starter eval naik dari **83,33% → 100% (12/12)**, lalu diperluas menjadi **18 kasus lintas sektor** plus benchmark otomatis Cold vs Warm Cache.

5. **"Bagaimana cara menekan biaya & latensi LLM di produksi?"**
   - *Jawaban:* Tiga lapis: (1) **Qdrant Semantic Cache** (`cosine >= 0.92`, memangkas latensi p95 ke **13,5 ms** dengan 0 call LLM pada cache hit, otomatis di-invalidate saat data baru masuk), (2) **Fast/Strong Model Router** (routing & JSON ringan pakai model kecil/cepat seperti `gpt-oss-20b` / `gemini-3.5-flash-lite`; sintesis & perbaikan SQL rumit pakai model kuat), dan (3) **Cross-Provider Auto-Failover** (otomatis pindah Groq ↔ Gemini saat kena limit HTTP `429`/`503`).

6. **"Kenapa memakai dbt + DuckDB + Dagster di proyek AI?"**
   - *Jawaban:* Kualitas LLM sangat ditentukan oleh kualitas tabel yang di-query ("garbage in, hallucination out"). Dengan **Medallion Star Schema** di `dbt`, rasio finansial kompleks (`net_profit_margin_pct`, `roe_pct`, `debt_to_equity_ratio`, `yoy_growth`) dihitung **sekali secara deterministik dan teruji (18 dbt tests)** di layer Gold, sehingga SQL yang ditulis LLM jauh lebih pendek, cepat, dan akurat. **SHA-256 manifest** + **Dagster** memastikan pipeline idempoten dan punya *asset lineage* yang jelas.

7. **"Apa peran MCP Server (`FastMCP`) di VeriFin?"**
   - *Jawaban:* Standar industri modern (Model Context Protocol) agar sistem riset finansial tidak terkunci di satu UI saja. Lewat `verifin mcp`, AI client eksternal seperti Claude Desktop atau Cursor bisa langsung memanggil 4 tool terverifikasi (`list_indexed_companies`, `query_financial_warehouse`, `search_financial_narratives`, `ask_verifin`) dengan guardrail keamanan & sitasi yang sama.

8. **"Kalau VeriFin harus di-scale ke 10.000 perusahaan dan ribuan user bersamaan, apa yang Anda ubah?"**
   - *Jawaban:* Karena arsitekturnya sudah *decoupled*: (1) pindahkan DuckDB lokal ke **MotherDuck / BigQuery / Snowflake** (model SQL `dbt` tinggal ganti adapter tanpa ubah logika bisnis), (2) ganti Qdrant embedded local ke **Qdrant Cloud / managed cluster** untuk konkurensi tinggi, (3) jalankan Dagster di **Kubernetes / Dagster Cloud** dengan jadwal cron harian saat musim rilis laporan keuangan, dan (4) aktifkan **Langfuse** + **Redis/Qdrant distributed cache** untuk observability & rate limiting multi-tenant.

---

## 6. Template Singkat Pitch Freelance (Klien Bisnis / Konsultan / Analis)

Bisa dipakai untuk menawarkan jasa di Upwork, Fastwork, LinkedIn DM, atau ke firma riset/konsultan lokal:

> *"Halo [Nama], saya membangun sistem AI riset dokumen keuangan & regulasi yang **anti-halusinasi angka** — menggabungkan database analitik (SQL) untuk perhitungan otomatis dan pencarian dokumen PDF dengan sitasi nomor halaman persis (seperti demo portofolio saya: `github.com/Hxnss/Verifin`). Untuk tim Anda yang rutin mengaudit laporan keuangan, kontrak, atau data operasional, saya bisa membantu membangun asisten riset internal + pipeline data otomatis lengkap dengan validasi kualitas data dan dashboard interaktif dalam 2–3 minggu. Boleh saya kirimkan demo singkat 90 detiknya?"*
