# VeriFin Demo UI (Streamlit)

Antarmuka demo interaktif di `ui/app.py` memiliki **3 tab**:
1. **🔍 Research Assistant:** Preset pertanyaan (SQL, Compare, Hybrid, Abstention), jawaban terverifikasi, panel **SQL Executed & Verified Table**, kartu **Citations + Nomor Halaman**, dan **Execution Trace Waterfall**.
2. **📈 Observability & Traces:** Membaca `data/traces/traces.jsonl` secara real-time (total query, cache hit rate, auto-failover count, trend latency).
3. **🏆 Evaluation Benchmarks:** Memvisualisasikan laporan JSON dari `data/evals/` (Cold vs Warm Semantic Cache benchmark).

## Cara Menjalankan
```powershell
pip install -e ".[prod-ai]"
streamlit run ui/app.py
```
