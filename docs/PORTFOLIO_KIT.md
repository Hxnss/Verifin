# VeriFin — Portfolio & Career Readiness Kit (Intern / Full-Time / Freelance)

Dokumen ini adalah panduan siap pakai untuk memaketkan proyek **VeriFin** (`https://github.com/Hxnss/Verifin`) ke dalam **CV/Resume**, **LinkedIn**, **Video Demo 90 Detik**, **GitHub Showcase**, **Technical Interview**, dan **Proposal Freelance**. Semua angka di bawah ini 100% nyata berdasarkan hasil eksekusi & benchmark proyek Anda.

---

## 1. ATS-Ready CV / Resume Bullets

Pilih versi yang paling cocok dengan posisi yang Anda lamar (gunakan **English** untuk perusahaan multinasional/startup tech, atau **Bahasa Indonesia** untuk BUMN/korporasi lokal).

### A. Track: AI Engineer (English — ATS Optimized)
**VeriFin — Hybrid Text-to-SQL & RAG Financial Intelligence Engine** | *Python, DuckDB, Qdrant, FastEmbed, FastAPI, FastMCP, Vanilla JS/SVG* | [GitHub](https://github.com/Hxnss/Verifin)
- Architected a dual-path anti-hallucination financial research agent separating **self-healing read-only Text-to-SQL (DuckDB)** for deterministic arithmetic from **Hybrid RAG (Qdrant + local FastEmbed + lexical reranking)** with strict document/page citations, deterministic multi-turn follow-up resolution, and out-of-scope abstention.
- Improved automated Golden Eval pass rate from **83.3% (10/12) to 100% (12/12)** across 3 measurable iterations by adding native JSON schema unwrapping, DuckDB error self-healing retries, deterministic multi-company `LIMIT 1` removal, inventory SQL routing, and SQL citation provenance fallback (expanded to 18 multi-sector eval cases).
- Engineered a **Qdrant Semantic Cache** (`11.5 ms avg` / `13.5 ms p95` warm cache latency, zero LLM calls on hit) with automatic invalidation on data/PDF updates, paired with a **Fast/Strong Model Router** and cross-provider auto-failover (**Groq <-> Gemini**).
- Built full observability, tool integration, and a custom **Dark Financial Terminal SPA** (`FastAPI` + zero-CDN SVG charts): browser drag-and-drop PDF upload with SHA-256 deduplication, Head-to-Head Base-100 stock comparator, CSV/Markdown export, Trace Waterfall (`traces.jsonl` + Langfuse hook), and a **Model Context Protocol (`FastMCP`) server**.

### B. Track: Data Engineer (English — ATS Optimized)
**VeriFin — AI-Ready Financial Medallion Data Platform & Quality Gate** | *Python, DuckDB, dbt-core, Dagster, SEC EDGAR XBRL, Qdrant, GitHub Actions* | [GitHub](https://github.com/Hxnss/Verifin)
- Designed an end-to-end **Bronze -> Silver -> Gold Medallion Star Schema** (`dim_companies`, `financial_metrics`, `stg_financial_metrics`, `mart_financial_ratios`, `mart_sector_benchmarks`) covering **50 built-in public companies** (**20 IDX blue-chips across 8 sectors** + **30 curated SEC EDGAR 10-K tickers** + dynamic ~10k US lookup) using thread-safe **DuckDB** and **dbt-core**.
- Implemented **SHA-256 content-hashed idempotent ingestion manifests** (covering structured seeds and browser PDF uploads) and **Dagster Software-Defined Asset lineage**, skipping redundant parsing/embedding runs on unchanged sources while automatically invalidating downstream vector caches on new data.
- Built a deterministic **5-contract Accounting Data Quality Gate** (plus **18 automated dbt tests** in CI) that halts Qdrant vector synchronization on schema or accounting violations; caught **11 real balance-sheet discrepancies** (up to **USD 62.25B** on MSFT FY2025) from live SEC EDGAR XBRL comparative-period tags and reconciled bank revenues, split liabilities, and mezzanine equity deterministically (`0 violations`, `5/5 PASS`).
- Automated dual-job **GitHub Actions CI** running `ruff`, **25 pytest unit/integration tests**, `dbt run`, `dbt test` (18/18), and `verifin quality-check` (5/5) on every push and pull request.

### C. Track: Hybrid AI / Data Engineer (Bahasa Indonesia)
**VeriFin — Platform Riset Keuangan Hybrid AI & Data Engineering** | *Python, DuckDB, dbt, Dagster, Qdrant, FastAPI, FastMCP* | [GitHub](https://github.com/Hxnss/Verifin)
- Membangun arsitektur *dual-path* anti-halusinasi yang memisahkan **Self-Healing Read-Only Text-to-SQL (DuckDB + dbt Gold Marts)** untuk akurasi angka deterministik dan **Hybrid RAG (Qdrant + FastEmbed)** untuk narasi bersitasi nomor halaman, mencakup **50 saham publik built-in** (**20 blue-chip BEI lintas 8 sektor** + **30 ticker utama SEC EDGAR** + lookup dinamis ~10.000 emiten AS).
- Menaikkan akurasi *Golden Evaluation Suite* dari **83,3% menjadi 100% (12/12)** melalui *self-healing SQL*, *deterministic provenance fallback*, *multi-turn context resolver*, dan *guardrail* perbandingan multi-emiten, serta memangkas latensi query berulang hingga **13,5 ms p95** lewat *Qdrant Semantic Cache* & *cross-provider failover* (Groq ↔ Gemini).
- Mengimplementasikan pipeline **Bronze → Silver → Gold** dengan **dbt-core (18/18 tests)**, **SHA-256 idempotent manifest**, **Dagster Asset Lineage**, **Accounting Data Quality Gate** (menangkap 11 anomali neraca asli hingga USD 62,25 miliar di SEC EDGAR XBRL), serta **Dark Terminal Web UI** (upload PDF drag-and-drop, Head-to-Head Base-100 Comparator, Sector Scorecard, & ekspor CSV/Markdown).

---

## 2. LinkedIn Technical Launch Post (Siap Posting)

> **Tips Posting LinkedIn:** Lampirkan **video demo 60–90 detik** atau **screenshot dark-mode UI** yang sudah otomatis tersimpan di `docs/assets/verifin_overview_dark.png` dan `docs/assets/verifin_market_dark.png` + terminal `verifin quality-check` 5/5 PASS. Taruh link GitHub di isi post atau komentar pertama.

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
1️⃣ Dual-Path Anti-Hallucination Engine: Self-healing Read-Only Text-to-SQL (DuckDB) untuk angka deterministik + Hybrid RAG (Qdrant + FastEmbed) untuk narasi bersitasi nomor halaman + Multi-turn follow-up + Abstention Guardrail.
2️⃣ Eval-Driven Engineering: Menaikkan akurasi Golden Eval dari 83,3% → 100% (12/12) lewat 3 iterasi terukur (diperluas ke 18 kasus lintas sektor).
3️⃣ Production AI & Dark Terminal Web UI: Qdrant Semantic Cache (p95 turun ke 13,5 ms!), Fast/Strong Model Router + auto-failover Groq ↔ Gemini, Trace Waterfall, FastMCP Server, serta Dark Terminal SPA (FastAPI + zero-CDN SVG charts: Base-100 Stock Comparator, Sector Scorecard, Drag-and-Drop PDF Upload, & CSV/Markdown export).
4️⃣ AI-Ready Data Engineering: Star Schema 50 saham built-in (20 blue-chip BEI lintas 8 sektor + 30 ticker utama SEC EDGAR + lookup dinamis ~10k emiten AS), dbt Medallion (Silver → Gold ratios & sector benchmarks + 18/18 dbt tests), SHA-256 idempotent manifest, Dagster Asset Lineage, dan dual-job GitHub Actions CI (25 pytest + 18 dbt tests).

Full source code, arsitektur, dan dokumentasi ada di GitHub:
🔗 https://github.com/Hxnss/Verifin

Terbuka untuk diskusi teknis, masukan arsitektur, maupun peluang intern / full-time / freelance di bidang AI Engineering & Data Engineering! 🚀

#AIEngineering #DataEngineering #DuckDB #dbt #Qdrant #RAG #TextToSQL #MCP #Dagster #Python #Portfolio
```

### Versi English (Global / International Tech Recruiters)
```text
Most "Chat with your PDF" demos break on day one in finance: LLMs hallucinate arithmetic, and pipelines silently push corrupted data into vector databases.

This break, I built VeriFin — an end-to-end Hybrid AI + Data Engineering platform for verifiable financial research using DuckDB, dbt, Dagster, Qdrant, FastAPI, FastMCP, and a custom zero-dependency Dark Terminal Web UI (running 100% on free-tier/open-source infrastructure).

The best engineering moment happened right after turning on our Accounting Data Quality Gate (Assets = Liabilities + Equity) against live SEC EDGAR 10-K filings (AAPL, MSFT, NVDA):

🚨 The gate immediately blocked downstream vector sync after catching 11 real balance-sheet violations — including a USD 62.25B discrepancy on Microsoft FY2025.

Root cause? SEC EDGAR `companyfacts` stamps prior-year comparative columns inside a FY2025 10-K with the same `"fy": 2025` field, ordered before the actual 2025 row. A naive parser mixes FY2024 Assets/Liabilities with FY2023 Equity. Enforcing `(end_date, -tag_priority, filed_date)` alignment, full-year duration filters, and US-GAAP bank/mezzanine equity reconciliation dropped violations from 11 to 0 (5/5 PASS), locked in with regression tests.

What's inside VeriFin:
• Dual-path Agent: Self-healing read-only Text-to-SQL (DuckDB Gold marts) + Qdrant Hybrid RAG (FastEmbed + lexical reranking) with exact page citations, multi-turn follow-ups & abstention guardrail.
• Measurable Eval Iterations: Golden Eval improved from 83.3% (10/12) → 100% (12/12), expanded to 18 multi-sector test cases.
• Production AI Serving & Custom Dark Terminal UI: Qdrant Semantic Cache (13.5 ms p95 on warm hits), Fast/Strong Model Routing + Groq ↔ Gemini auto-failover, Trace Waterfall, FastMCP Server, browser drag-and-drop PDF upload, Head-to-Head Base-100 growth comparator, Sector Scorecard, and CSV/Markdown exports.
• AI-Ready Data Pipeline: 50 built-in public stocks (20 IDX blue-chips across 8 sectors + 30 SEC EDGAR tickers + ~10k dynamic US lookup), dbt Medallion (18/18 tests), SHA-256 idempotent manifest, Dagster lineage, and dual-job GitHub Actions CI (25 pytest + 18 dbt tests).

Explore the codebase & architecture here:
🔗 https://github.com/Hxnss/Verifin

Open to AI Engineering / Data Engineering internships, roles, and freelance collaborations!

#AIEngineer #DataEngineer #LLM #RAG #DuckDB #dbt #Dagster #Qdrant #MCP #Python
```

---

## 3. Skrip Video Demo 90 Detik (OBS / Loom)

Rekam layar 1080p dengan 2 jendela siap buka: **Terminal PowerShell** dan **Browser (`verifin serve` → `http://localhost:8000`)**.

| Detik | Visual di Layar | Narasi / Voiceover Singkat |
| :---: | :--- | :--- |
| **0:00 – 0:12** | Buka halaman GitHub `Hxnss/Verifin` (tunjukkan badge hijau CI + screenshot dark terminal + diagram Mermaid). | *"Halo, ini VeriFin — platform Hybrid AI & Data Engineering untuk analisis laporan keuangan tanpa halusinasi angka, mencakup 20 blue-chip BEI dan 30+ emiten global SEC EDGAR."* |
| **0:12 – 0:28** | PowerShell: jalankan `verifin pipeline-run` (tunjukkan SHA-256 skip idempoten) lalu `verifin quality-check` (5/5 hijau). | *"Di sisi Data Engineering, pipeline Bronze-Silver-Gold dibangun dengan DuckDB, dbt, dan SHA-256 manifest. Sebelum masuk ke Vector DB, Data Quality Gate memverifikasi 5 kontrak akuntansi termasuk `Assets = Liabilities + Equity` — yang bahkan sempat menangkap bug real USD 62 miliar di API SEC EDGAR."* |
| **0:28 – 0:52** | Browser **`http://localhost:8000` — Menu `Pasar & Emiten`**: tunjukkan grafik **Bandingkan 2–4 Saham (Base 100)** (`BBCA`, `BRIS`, `ADRO`) + **Perbandingan Lintas Sektor**, lalu klik **Minta Kesimpulan AI**. | *"Antarmuka dark terminal ini dilayani langsung dari FastAPI tanpa Node.js. Orang awam bisa langsung membandingkan pertumbuhan lintas saham dengan skala Base 100, membaca kartu rasio yang ramah pemula, lalu minta kesimpulan AI dalam satu klik."* |
| **0:52 – 1:12** | Menu **`Tanya Data`**: tampil jawaban lengkap + Query SQL transparan + tombol **Unduh CSV / Ekspor .md** + tanyakan follow-up singkat *"apa risiko utamanya?"* lalu tunjukkan **CACHE HIT (~13 ms)**. | *"Perhitungan angka dijalankan lewat Read-Only Self-Healing Text-to-SQL di DuckDB, narasi dikutip dari Qdrant dengan nomor halaman, mendukung pertanyaan lanjutan multi-turn, dan query berulang dilayani Semantic Cache dalam belasan milidetik."* |
| **1:12 – 1:25** | Klik **`Kualitas Data`** (tunjukkan kotak drag-and-drop **Unggah PDF** + 5/5 PASS + Manifest SHA-256) lalu sekilas **`Log & Evaluasi`** (Trace Waterfall). | *"Pengguna juga bisa drag-and-drop laporan PDF baru langsung dari browser dengan deduplikasi SHA-256, sementara setiap langkah eksekusi tercatat durasinya di Trace Waterfall."* |
| **1:25 – 1:30** | Kembali ke halaman GitHub repo. | *"VeriFin juga menyediakan FastMCP Server untuk Claude/Cursor dan dual-job CI (25 pytest + 18 dbt tests). Link repo ada di deskripsi — terima kasih!"* |

---

## 4. Checklist Poles GitHub & Screenshot

Lakukan 3 hal cepat ini di halaman web `https://github.com/Hxnss/Verifin` (butuh ~2 menit):

1. **Edit Bagian "About" (ikon gir di kanan atas repo):**
   - **Description:**
     `Hybrid AI + Data Engineering financial research engine: Self-Healing Text-to-SQL (DuckDB + dbt Medallion), Qdrant Hybrid RAG & Semantic Cache, Accounting Quality Gate, Dagster Lineage, FastMCP & Dark Terminal Web UI.`
   - **Topics (isi 10 tag SEO recruiter):**
     `ai-engineering`, `data-engineering`, `duckdb`, `dbt`, `dagster`, `qdrant`, `rag`, `text-to-sql`, `mcp`, `python`
2. **Pin Repositori di Profil GitHub Anda:** Jadikan `Verifin` sebagai **Pinned Repo #1** di profil `github.com/Hxnss`.
3. **Screenshot Dark Mode Sudah Tersemat Otomatis di `README.md`:**
   - `docs/assets/verifin_overview_dark.png`: Halaman `Ringkasan VeriFin` (Carbon-Obsidian Dark Terminal, live watchlist tape, 20 emiten BEI, 5/5 Quality Gate).
   - `docs/assets/verifin_market_dark.png`: Halaman `Pasar & Emiten` menampilkan **Head-to-Head Base-100 Comparator** + grafik peringkat & sebaran rasio.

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
