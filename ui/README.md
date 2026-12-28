# VeriFin Demo UI (Week 2)

Folder ini disiapkan untuk membangun antarmuka demo (pilih salah satu):
1. **Streamlit (`ui/app.py`)** — tercepat (30–60 menit) untuk menampilkan:
   - Input pertanyaan + filter emiten/tahun
   - Jawaban AI terverifikasi
   - Panel **SQL Executed** + tabel hasil query DuckDB
   - Panel **Citations** (nama dokumen, nomor halaman, kutipan)
   - Badge **Route (`SQL` / `RAG` / `HYBRID` / `ABSTAIN`)**, **Cache Hit**, dan **Latency (ms)**
2. **Next.js (`ui/web/`)** — opsional jika ingin tampilan dashboard lebih custom.

> UI cukup memanggil endpoint FastAPI `POST http://localhost:8000/query` dan `GET http://localhost:8000/health`.
