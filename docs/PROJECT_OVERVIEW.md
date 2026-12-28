# Detail Proyek: VeriFin — Verified Financial & Regulatory Intelligence Engine

Dokumen ini menjelaskan secara lengkap konsep, makna judul, tujuan bisnis dan teknis, arsitektur, rincian komponen kode, strategi data gratis, serta rencana pengembangan 3 minggu untuk proyek portofolio **VeriFin**.

---

## 1. Deskripsi Judul Proyek

### Nama Singkat (Brand / Repo)
**VeriFin** *(Verified Financial & Regulatory Intelligence Engine)*

### Makna di Balik Judul
* **Veri (*Verified / Verifiable*):** Setiap jawaban yang dihasilkan sistem **wajib dapat diverifikasi**. Tidak ada angka karangan (*hallucination*)—semua perhitungan dieksekusi oleh mesin SQL deterministik, dan setiap klaim narasi menyertakan sitasi sumber dokumen serta nomor halaman persis. Jika data tidak tersedia, sistem memilih menolak menjawab (*abstention*).
* **Fin (*Financial & Regulatory*):** Domain fokus pada dokumen bernilai tinggi dan kompleks, yaitu **laporan keuangan/tahunan perusahaan** (seperti emiten BEI/IDX dan filing publik SEC 10-K) serta **dokumen regulasi** (OJK, pajak, kebijakan publik) yang memadukan tabel numerik dan narasi panjang.
* **Intelligence Engine:** Menegaskan bahwa ini bukan sekadar "chatbot PDF sederhana", melainkan sebuah **mesin analitik & riset menyeluruh** yang menggabungkan pipeline data terstruktur (Data Engineering) dengan orkestrasi agen AI (AI Engineering).

### Alternatif Judul untuk CV / LinkedIn / Portofolio
* **Untuk melamar AI Engineer:**  
  *VeriFin: Hybrid Text-to-SQL & RAG Financial Research Agent with Citation Verification, Automated Evals, and MCP Server*
* **Untuk melamar Data Engineer:**  
  *VeriFin: End-to-End AI-Ready Financial Data Pipeline (Medallion Lakehouse, dbt Quality Gates, and Incremental Warehouse-to-Vector Sync)*
* **Untuk penawaran Freelance / Klien Bisnis:**  
  *VeriFin: Sistem Riset & Audit Dokumen Keuangan Otomatis Berbasis AI Tanpa Halusinasi Angka*

---

## 2. Latar Belakang Masalah (*Problem Statement*)

Perusahaan keuangan, analis investasi, konsultan pajak/legal, hingga tim operasional menghadapi tiga masalah besar saat mencoba memakai AI untuk membaca laporan ratusan halaman:

1. **Chatbot RAG Biasa Gagal pada Angka & Tabel:**  
   Jika tabel laporan keuangan langsung dipecah menjadi potongan teks (*chunk*) dan dimasukkan ke Vector Database, struktur baris/kolom sering rusak dan LLM kerap salah menjumlahkan atau menghitung pertumbuhan *Year-over-Year (YoY)*.
2. **Kurangnya Kepercayaan (*Trust & Auditability*):**  
   Di dunia keuangan dan regulasi, jawaban tanpa rujukan halaman dan tanpa transparansi cara perhitungan tidak bisa dipakai mengambil keputusan bisnis.
3. **Prototipe AI Sering Rapuh di Produksi:**  
   Banyak proyek AI berhenti di Jupyter Notebook—tanpa pengaman SQL, tanpa evaluasi akurasi terukur, tanpa pemantauan biaya/latency, dan tanpa pipeline data yang bersih (*garbage-in, garbage-out*).

---

## 3. Tujuan Proyek

### A. Tujuan Teknis & Produk (Solusi Nyata)
1. **Menghilangkan halusinasi angka** dengan memisahkan jalur penyimpanan: data numerik masuk ke *analytical warehouse* (**DuckDB**) dan dihitung menggunakan **Read-Only Text-to-SQL**, sedangkan teks narasi (strategi, risiko, komentar manajemen) dicari melalui **Hybrid RAG (Qdrant)**.
2. **Menyediakan jawaban yang 100% dapat diaudit (*auditable*)** dengan menampilkan query SQL yang dijalankan, hasil tabel mentah, serta sitasi nama dokumen dan nomor halaman.
3. **Menjaga keamanan & keandalan sistem** melalui validasi skema ketat (**Pydantic**), guardrail anti-DDL/SQL injection, serta mekanisme *abstention* saat pertanyaan berada di luar cakupan dokumen.
4. **Membangun sistem hemat biaya (*cost-aware*)** yang bisa dijalankan 100% gratis saat pengembangan (Gemini Free Tier / Groq / Ollama lokal + embedding lokal FastEmbed) dan tetap siap dioptimalkan dengan *semantic caching* serta *model routing* di tahap berikutnya.
5. **Menyatukan dunia AI Engineering dan Data Engineering** dalam satu repositori (*AI-Ready Data Pipeline*), sehingga perubahan dokumen baru di hulu otomatis tervalidasi kualitasnya sebelum masuk ke database analitik maupun Vector DB.

### B. Tujuan Strategis untuk Karier (Intern / Job / Freelance)
* **AI Engineer:** Membuktikan penguasaan *Compound AI Architecture* (Router → SQL + Hybrid RAG → Verifier), *structured outputs*, *automated LLM evaluation*, *observability*, dan standar modern **MCP (Model Context Protocol)**.
* **Data Engineer:** Membuktikan penguasaan *idempotent incremental ingestion*, *Medallion architecture (Bronze → Silver → Gold)*, *dbt transformations*, *data quality gates*, dan sinkronisasi data warehouse dengan sistem AI.
* **Freelance:** Memiliki fondasi sistem *production-grade* yang mudah diadaptasi ke kebutuhan klien (cukup ganti sumber PDF: laporan keuangan → SOP perusahaan, kontrak hukum, katalog produk, atau laporan audit).

---

## 4. Arsitektur & Alur Kerja Sistem

### Diagram Arsitektur End-to-End

```mermaid
flowchart TD
    S["Sumber Data Publik\n(SEC EDGAR API & PDF Laporan Tahunan IDX/OJK)"] --> I["Layer Ingestion & Parsing\n(sec_fetcher, pdf_parser, Docling)"]

    I -->|"Data Numerik Terstruktur"| W["DuckDB Analytical Warehouse\n(Tabel financial_metrics - Idempoten)"]
    I -->|"Narasi + Metadata Halaman"| V["Qdrant Vector Store\n(Dense Embedding + Lexical Reranking)"]

    U["Pertanyaan Pengguna\n(CLI / FastAPI / UI / MCP)"] --> R["Query Router Agent\n(sql / rag / hybrid / abstain)"]

    R -->|"sql / hybrid"| T1["Safe Read-Only Text-to-SQL\n(Hitung YoY, Rasio, Komparasi)"]
    R -->|"rag / hybrid"| T2["Hybrid Search + Metadata Filter\n(Filter Emiten & Tahun Fiskal)"]
    R -->|"abstain"| AB["Abstention Guardrail\n(Tolak Pertanyaan di Luar Domain)"]

    W <--> T1
    V <--> T2

    T1 --> SYN["Synthesis & Citation Layer\n(Gabung Bukti SQL + Narasi + Sitasi Halaman)"]
    T2 --> SYN
    SYN --> OUT["Response JSON Terverifikasi\n(Jawaban, SQL, Hasil Tabel, Sitasi, Latency)"]
```

### Cara Kerja Saat Menerima Pertanyaan
Contoh pertanyaan pengguna:  
> *"Bandingkan pertumbuhan laba bersih BBCA dan BBRI dari 2023 ke 2024, lalu jelaskan risiko utama masing-masing bank."*

1. **Routing (`RouteDecision`):** Agent menganalisis pertanyaan dan memutuskan rute **`hybrid`** (butuh angka dan narasi) serta mengekstrak filter metadata `companies=["BBCA", "BBRI"]`, `fiscal_years=[2023, 2024]`.
2. **Jalur SQL (`FinancialWarehouse`):** LLM menghasilkan query `SELECT` DuckDB untuk menghitung selisih dan persentase pertumbuhan YoY laba bersih secara deterministik. Sebelum dieksekusi, validator memastikan tidak ada perintah berbahaya (`DROP`, `DELETE`, `INSERT`, multi-statement).
3. **Jalur RAG (`NarrativeVectorStore`):** Sistem mencari potongan teks paling relevan dengan filter emiten & tahun, lalu menggabungkan skor semantik (*cosine similarity*) dan skor kecocokan kata kunci (*lexical overlap*).
4. **Sintesis & Sitasi:** LLM menyusun jawaban akhir **hanya dari bukti hasil SQL dan potongan narasi**, menyertakan sitasi seperti `[BBCA_Annual_Report_2024.pdf, p. 89]`, serta mencatat waktu eksekusi (`latency_ms`).

---

## 5. Rincian Modul Proyek Saat Ini (Minggu 1)

| File / Direktori | Peran Utama |
| :--- | :--- |
| `src/verifin/config.py` | Pengaturan terpusat berbasis `pydantic-settings` (pilihan provider LLM gratis, path DuckDB, mode Qdrant lokal/Docker). |
| `src/verifin/schemas.py` | Kontrak data (`FinancialMetric`, `NarrativeChunk`, `RouteDecision`, `Citation`, `QueryResponse`) agar seluruh alur *type-safe*. |
| `src/verifin/llm.py` | Abstraksi `FreeLLMClient` yang mendukung **Google Gemini Free Tier**, **Groq Free Tier**, dan **Ollama Lokal**, termasuk *structured JSON output*. |
| `src/verifin/storage/warehouse.py` | Gudang data analitik **DuckDB** dengan *idempotent upsert* (anti-duplikat) dan guardrail ketat *read-only SQL*. |
| `src/verifin/storage/vector_store.py` | Integrasi **Qdrant** + embedding gratis lokal (`FastEmbed`) dengan filter metadata dan *hybrid reranking*. |
| `src/verifin/ingestion/sec_fetcher.py` | Pengambil data laporan 10-K publik langsung dari **SEC EDGAR API** (gratis, resmi, tanpa API key). |
| `src/verifin/ingestion/pdf_parser.py` | Parser PDF laporan tahunan/regulasi menjadi chunk teks dengan metadata nomor halaman yang akurat. |
| `src/verifin/ingestion/sample_seed.py` | Dataset sampel publik (BBCA & BBRI) untuk pengujian instan tanpa perlu download manual. |
| `src/verifin/agent/orchestrator.py` | Otak utama `VeriFinAgent`: query router, eksekusi Text-to-SQL, Hybrid RAG, sintesis jawaban, dan *abstention guardrail*. |
| `src/verifin/api/main.py` | REST API berbasis **FastAPI** (`/health`, `/ingest/seed-sample`, `/ingest/sec`, `/ingest/pdf`, `/query`) lengkap dengan Swagger UI. |
| `src/verifin/cli.py` | Antarmuka terminal (`verifin seed`, `verifin ingest-sec`, `verifin ingest-pdf`, `verifin ask`, `verifin serve`). |
| `tests/test_week1_core.py` | Automated unit test (berjalan 100% offline dengan mock LLM) untuk memverifikasi keamanan SQL, idempotency, pencarian hybrid, dan abstention. |

---

## 6. Strategi Sumber Data Publik & Biaya Nol (*Free-Tier Stack*)

Agar proyek mudah direproduksi oleh recruiter maupun dijalankan selama liburan tanpa biaya cloud:

* **Sumber Data Publik Gratis:**
  1. **SEC EDGAR Company Facts API** (resmi dari pemerintah AS, gratis tanpa API key) untuk data keuangan numerik terstandar perusahaan global (`AAPL`, `NVDA`, `MSFT`, `GOOGL`, `AMZN`).
  2. **PDF Laporan Tahunan Emiten BEI (IDX) / Regulasi OJK** yang tersedia terbuka di situs investor relations masing-masing perusahaan, diparsing menjadi chunk bernomor halaman.
* **Model AI Gratis:**
  * **LLM:** Google Gemini Free Tier (`gemini-2.5-flash`), Groq Free Tier (`llama-3.3-70b-versatile`), atau Ollama lokal (`qwen2.5:7b`).
  * **Embedding:** 100% lokal & gratis menggunakan `FastEmbed` (`BAAI/bge-small-en-v1.5`).
* **Database & Vector Store Gratis:**
  * **DuckDB** (embedded, super cepat untuk analitik SQL lokal).
  * **Qdrant** (bisa jalan mode *embedded local* langsung di folder `data/` maupun via `docker compose up`).

---

## 7. Roadmap Pengembangan 3 Minggu & Target Benchmark

| Fase | Fokus Utama | Deliverable Kunci | Target Metrik Portofolio |
| :--- | :--- | :--- | :--- |
| **Minggu 1** *(Selesai Scaffolding)* | **Core AI Engineering** | Dual-path DuckDB + Qdrant, Ingestion SEC/PDF, Hybrid Router Agent, Read-Only SQL Guardrail, Abstention, FastAPI & CLI, Unit Tests. | 100% unit test lulus; 0 eksekusi SQL berbahaya; 100% jawaban menyertakan sitasi. |
| **Minggu 2** *(Berikutnya)* | **Production AI Engineering** | Parsing tabel PDF lanjutan (`Docling`), Golden Eval Suite (30–50 soal uji), Observability (`Langfuse` / `Phoenix`), Semantic Cache & Model Routing, **MCP Server (`FastMCP`)**, Web UI Demo. | Benchmark terukur: *Exact Numeric Accuracy* ≥ 95%, *Citation Faithfulness* ≥ 90%, *Abstention Rate* 100%, penghematan latency & token via caching. |
| **Minggu 3** *(Data Eng Upgrade)* | **AI-Ready Data Engineering** | Orkestrasi pipeline **Dagster** (idempoten berbasis SHA-256 hash), **MinIO** (Bronze), **`dbt-core`** (Silver → Gold rasio keuangan), **Data Quality Gates** (blokir data rusak sebelum masuk Vector DB), GitHub Actions CI. | Pipeline inkremental 0 duplikasi; kualitas data teruji otomatis via `dbt test`; siap dijalankan 1 perintah `docker compose up`. |

---

## 8. Cara Menjelaskan Proyek Ini Saat Interview

Jika ditanya *"Ceritakan proyek terbaik yang pernah kamu buat"*, kamu bisa menjawab dengan struktur **Masalah → Keputusan Arsitektur → Dampak Terukur**:

1. **Masalah:** *"RAG standar sering salah menghitung angka laporan keuangan dan rentan halusinasi tanpa rujukan jelas."*
2. **Keputusan Arsitektur (Trade-offs):** *"Saya memisahkan data menjadi dua jalur: fakta numerik disimpan di DuckDB dan dihitung lewat Read-Only Text-to-SQL, sedangkan narasi disimpan di Qdrant dengan hybrid search dan filter metadata. Saya memilih DuckDB karena ringan dan sangat cepat untuk beban analitik lokal, lalu melapisinya dengan Dagster dan dbt agar hulu datanya idempoten dan lolos uji kualitas sebelum menyentuh sistem AI."*
3. **Dampak Terukur:** *(Diisi dari hasil benchmark Minggu 2 & 3, misalnya akurasi numerik, persentase penurunan biaya/latency setelah semantic caching, dan hasil automated eval CI).*
