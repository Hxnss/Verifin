"""VeriFin Interactive Demo UI — Research, Market Explorer, Traces & Eval Benchmarks.

Run locally:
    pip install -e ".[prod-ai]"
    streamlit run ui/app.py
"""

from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from verifin.agent.orchestrator import VeriFinAgent
from verifin.config import settings
from verifin.observability.tracer import QueryTracer
from verifin.pipelines.manifest import IngestionManifest
from verifin.pipelines.quality_gate import run_data_quality_gate
from verifin.pipelines.runner import run_end_to_end_pipeline
from verifin.storage.vector_store import NarrativeVectorStore
from verifin.storage.warehouse import FinancialWarehouse

st.set_page_config(
    page_title="VeriFin — Verified Financial Intelligence",
    page_icon="📊",
    layout="wide",
)


@st.cache_resource
def get_runtime() -> tuple[FinancialWarehouse, NarrativeVectorStore, VeriFinAgent]:
    """Initialize shared DuckDB, Qdrant, and VeriFinAgent once per server process."""
    settings.ensure_dirs()
    warehouse = FinancialWarehouse()
    vector_store = NarrativeVectorStore()
    agent = VeriFinAgent(warehouse=warehouse, vector_store=vector_store)
    return warehouse, vector_store, agent


warehouse, vector_store, agent = get_runtime()

# ==========================================
# Sidebar — System Status & Quick Controls
# ==========================================
with st.sidebar:
    st.title("📊 VeriFin")
    st.caption("Verified Financial & Regulatory Intelligence Engine")
    st.divider()

    use_cache = st.toggle("Enable Semantic Cache", value=True)

    col_a, col_b = st.columns(2)
    with col_a:
        if st.button("Run Pipeline", use_container_width=True):
            try:
                res_pipe = run_end_to_end_pipeline(
                    warehouse=warehouse, vector_store=vector_store, use_dbt=False
                )
                if res_pipe.idx_seed_skipped and not res_pipe.pdfs_processed:
                    st.info("SHA-256 unchanged — skipped duplicate work (idempotent).")
                else:
                    st.success(
                        f"Synced {res_pipe.companies_upserted} stocks, "
                        f"{res_pipe.metrics_upserted} metrics, "
                        f"{res_pipe.chunks_synced_to_qdrant} chunks."
                    )
            except Exception as exc:  # noqa: BLE001
                st.error(f"Pipeline halted: {exc}")
    with col_b:
        if st.button("Clear Cache", use_container_width=True):
            if agent.cache is not None:
                agent.cache.clear()
            st.info("Semantic cache cleared.")

    st.divider()
    st.subheader("System Info")
    st.markdown(f"- **Primary Provider:** `{settings.llm_provider}`")
    st.markdown(f"- **Model Routing:** `{'ON' if settings.enable_model_routing else 'OFF'}`")
    if agent.cache is not None:
        stats = agent.cache.stats()
        st.markdown(f"- **Cached Queries:** `{stats['entries']}`")
        st.markdown(f"- **Session Hit Rate:** `{stats['hit_rate_pct']}%`")

    with st.expander("Warehouse Schema"):
        st.code(warehouse.get_schema_summary(), language="text")


# ==========================================
# Main Tabs
# ==========================================
st.header("VeriFin — Verified Financial & Regulatory Intelligence")
tab_research, tab_market, tab_traces, tab_evals = st.tabs(
    [
        "🔍 Research Assistant",
        "🏗️ Market Explorer & Quality Gate",
        "📈 Observability & Traces",
        "🏆 Evaluation Benchmarks",
    ]
)

# ---------- TAB 1: RESEARCH ASSISTANT ----------
with tab_research:
    st.caption(
        "8 Emiten Blue-Chip BEI (5 Sektor) + SEC EDGAR Global. Angka dihitung deterministik "
        "via Read-Only DuckDB/dbt SQL; narasi dicari via Hybrid Qdrant RAG dengan sitasi halaman."
    )

    presets = {
        "Big 4 Banks ROE": "Bandingkan ROE dan Net Profit Margin BBCA, BBRI, BMRI, dan BBNI di tahun 2024.",
        "Sector Leaderboard": "Sektor mana di BEI yang memiliki rata-rata ROE dan Net Profit Margin tertinggi pada 2024?",
        "Hybrid (ADRO Green)": (
            "Bagaimana tren revenue dan net income ADRO dari 2022 ke 2024, dan apa strategi transisi hijaunya?"
        ),
        "Hybrid (TLKM & ASII)": (
            "Bandingkan revenue dan net income TLKM dan ASII pada 2024 serta jelaskan risiko utama keduanya."
        ),
        "Abstention Test": "Berikan resep rendang daging khas Padang yang empuk.",
    }

    p_cols = st.columns(len(presets))
    for col, (label, q_text) in zip(p_cols, presets.items(), strict=True):
        if col.button(label, use_container_width=True):
            st.session_state["question_input"] = q_text

    question = st.text_input(
        "Ajukan pertanyaan keuangan atau regulasi:",
        key="question_input",
        placeholder="Contoh: Bandingkan ROE 4 bank besar BEI 2024 atau strategi digital BMRI & TLKM...",
    )

    if st.button("Analyze with VeriFin", type="primary") and question.strip():
        with st.spinner("Menjalankan Hybrid SQL + RAG pipeline..."):
            try:
                res = agent.query(question.strip(), use_cache=use_cache)
                st.session_state["last_response"] = res
            except Exception as exc:  # noqa: BLE001
                st.error(f"Query gagal: {exc}")

    res = st.session_state.get("last_response")
    if res is not None:
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Route", res.route_used.upper())
        m2.metric("Latency", f"{res.latency_ms:.1f} ms")
        cache_label = f"HIT ({res.cache_similarity:.2f})" if res.cache_hit else "MISS"
        m3.metric("Semantic Cache", cache_label)
        provider_label = f"{res.provider}{' (Failover)' if res.fallback_used else ''}"
        m4.metric("Provider", provider_label)

        st.subheader("Verified Answer")
        if res.abstained:
            st.warning(res.answer)
        else:
            st.success(res.answer)

        if res.sql_query:
            with st.expander("🧮 SQL Executed & Verified Table", expanded=True):
                st.code(res.sql_query, language="sql")
                if res.sql_result:
                    st.dataframe(res.sql_result, use_container_width=True)

        if res.citations:
            with st.expander(f"📚 Source Citations ({len(res.citations)})", expanded=True):
                for c in res.citations:
                    page_str = f"p. {c.page_number}" if c.page_number else "table"
                    st.markdown(
                        f"**[{c.source_doc}, {page_str}]** — `{c.company}` FY{c.fiscal_year} "
                        f"(`{c.section}`)"
                    )
                    if c.excerpt:
                        st.caption(c.excerpt)

        if res.spans:
            with st.expander(f"⏱️ Execution Trace Waterfall (trace_id={res.trace_id})"):
                span_rows = [
                    {
                        "Step": s.name,
                        "Duration (ms)": s.duration_ms,
                        "Status": s.status,
                        "Metadata": json.dumps(s.metadata, ensure_ascii=False),
                    }
                    for s in res.spans
                ]
                st.dataframe(span_rows, use_container_width=True)


# ---------- TAB 2: MARKET EXPLORER & DATA QUALITY GATE ----------
with tab_market:
    st.subheader("Gold Medallion Financial Ratios (`mart_financial_ratios`)")
    try:
        ratios = warehouse.execute_readonly_sql(
            "SELECT company, company_name, sector, exchange, fiscal_year, unit, "
            "revenue, net_income, net_profit_margin_pct, roe_pct, roa_pct, "
            "debt_to_equity_ratio, revenue_yoy_growth_pct, net_income_yoy_growth_pct "
            "FROM mart_financial_ratios ORDER BY fiscal_year DESC, roe_pct DESC",
            max_rows=200,
        )
        if not ratios:
            st.info("Klik **Run Pipeline** di sidebar untuk mengisi 8 emiten BEI & membangun Gold marts.")
        else:
            years_avail = sorted({r["fiscal_year"] for r in ratios}, reverse=True)
            sectors_avail = sorted({r["sector"] for r in ratios})
            f1, f2 = st.columns(2)
            sel_year = f1.selectbox("Filter Fiscal Year:", options=["All", *years_avail])
            sel_sectors = f2.multiselect("Filter Sector:", options=sectors_avail, default=sectors_avail)

            filtered = [
                r
                for r in ratios
                if (sel_year == "All" or r["fiscal_year"] == sel_year)
                and r["sector"] in sel_sectors
            ]
            st.dataframe(filtered, use_container_width=True)

            st.subheader("Sector Benchmarks (`mart_sector_benchmarks`)")
            benchmarks = warehouse.execute_readonly_sql(
                "SELECT * FROM mart_sector_benchmarks ORDER BY fiscal_year DESC, avg_roe_pct DESC",
                max_rows=100,
            )
            st.dataframe(benchmarks, use_container_width=True)
    except Exception:  # noqa: BLE001
        st.info(
            "Gold marts belum dibangun. Klik **Run Pipeline** di sidebar atau jalankan "
            "`verifin pipeline-run` di terminal."
        )

    st.divider()
    q_col, m_col = st.columns(2)
    with q_col:
        st.subheader("🛡️ Data Quality Gate Status")
        report = run_data_quality_gate(warehouse, raise_on_failure=False)
        if report.passed:
            st.success(f"ALL {report.total_checks} ACCOUNTING & SCHEMA CHECKS PASSED")
        else:
            st.error(f"FAILED CHECKS: {', '.join(report.failed_checks)}")
        st.dataframe([c.model_dump() for c in report.checks], use_container_width=True)

    with m_col:
        st.subheader("🔐 SHA-256 Ingestion Manifest (Idempotency)")
        manifest_rows = IngestionManifest(warehouse).list_entries()
        if manifest_rows:
            st.dataframe(manifest_rows, use_container_width=True)
        else:
            st.info("Manifest masih kosong. Jalankan `verifin pipeline-run` atau klik **Run Pipeline**.")


# ---------- TAB 3: OBSERVABILITY & TRACES ----------
with tab_traces:
    traces = QueryTracer.load_recent_traces(limit=100)
    if not traces:
        st.info("Belum ada trace tersimpan. Jalankan beberapa pertanyaan di tab Research Assistant.")
    else:
        total_q = len(traces)
        hits_q = sum(1 for t in traces if t.get("cache_hit"))
        failovers_q = sum(1 for t in traces if t.get("fallback_used"))
        avg_lat = sum(float(t.get("latency_ms", 0.0)) for t in traces) / total_q

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Traced Queries", total_q)
        c2.metric("Cache Hit Rate", f"{(hits_q / total_q) * 100:.1f}%")
        c3.metric("Auto-Failovers", failovers_q)
        c4.metric("Avg Latency", f"{avg_lat:.1f} ms")

        summary_rows = [
            {
                "Trace ID": t.get("trace_id"),
                "Time (UTC)": str(t.get("timestamp_utc", ""))[:19],
                "Route": t.get("route_used"),
                "Cache": "HIT" if t.get("cache_hit") else "MISS",
                "Provider": t.get("provider"),
                "Latency (ms)": t.get("latency_ms"),
                "Question": str(t.get("question", ""))[:70],
            }
            for t in traces
        ]
        st.dataframe(summary_rows, use_container_width=True)

        st.subheader("Latency Trend (Newest → Oldest)")
        st.bar_chart([float(t.get("latency_ms", 0.0)) for t in reversed(traces[:30])])


# ---------- TAB 4: EVALUATION BENCHMARKS ----------
with tab_evals:
    eval_dir = Path("data/evals")
    report_files = (
        sorted(eval_dir.glob("eval_report_*.json"), reverse=True) if eval_dir.exists() else []
    )
    if not report_files:
        st.info(
            "Belum ada file eval report di `data/evals/`. Jalankan "
            "`python evals/run_eval.py --benchmark-cache`."
        )
    else:
        selected = st.selectbox(
            "Pilih Laporan Benchmark:",
            options=report_files,
            format_func=lambda p: p.name,
        )
        data = json.loads(selected.read_text(encoding="utf-8"))

        e1, e2, e3, e4 = st.columns(4)
        e1.metric(
            "Cold Pass Rate",
            f"{data.get('passed_cases', 0)}/{data.get('total_cases', 0)} ({data.get('pass_rate_pct', 0)}%)",
        )
        e2.metric("Cold p95 Latency", f"{data.get('p95_latency_ms', 0)} ms")

        warm = data.get("warm_summary")
        if warm:
            e3.metric("Warm Cache Hit Rate", f"{warm.get('cache_hit_rate_pct', 0)}%")
            e4.metric(
                "Warm p95 Latency",
                f"{warm.get('p95_latency_ms', 0)} ms",
                delta=f"-{data.get('p95_latency_reduction_pct', 0)}%",
                delta_color="inverse",
            )
        else:
            e3.metric("Avg Latency", f"{data.get('avg_latency_ms', 0)} ms")
            e4.metric("Cache Hits", f"{data.get('cache_hits', 0)}")

        st.subheader("Per-Case Results (Pass 1)")
        st.dataframe(data.get("details", []), use_container_width=True)
