"""Command-line interface for VeriFin (seed, pipeline, quality-check, ingest, ask, mcp, serve)."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
import uvicorn
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from verifin.agent.orchestrator import VeriFinAgent
from verifin.cache.semantic_cache import SemanticCache
from verifin.config import settings
from verifin.ingestion.pdf_parser import parse_pdf_to_chunks
from verifin.ingestion.sample_seed import (
    get_sample_companies,
    get_sample_metrics,
    get_sample_narratives,
)
from verifin.ingestion.sec_fetcher import fetch_sec_financial_metrics, get_sec_company_profile
from verifin.pipelines.quality_gate import run_data_quality_gate
from verifin.pipelines.runner import materialize_gold_marts_sql, run_end_to_end_pipeline
from verifin.storage.vector_store import NarrativeVectorStore
from verifin.storage.warehouse import FinancialWarehouse

app = typer.Typer(help="VeriFin — Verified Financial & Regulatory Intelligence CLI")
console = Console()


@app.command()
def seed() -> None:
    """Seed DuckDB + Qdrant with 8 multi-sector IDX blue-chip stocks and build Gold marts."""
    settings.ensure_dirs()
    warehouse = FinancialWarehouse()
    vector_store = NarrativeVectorStore()
    try:
        comp_count = warehouse.upsert_companies(get_sample_companies())
        m_count = warehouse.upsert_metrics(get_sample_metrics())
        materialize_gold_marts_sql(warehouse)
        c_count = vector_store.upsert_chunks(get_sample_narratives())
        if settings.enable_semantic_cache:
            SemanticCache(vector_store=vector_store).clear()
        console.print(
            f"[green]Seeded successfully![/green] Companies: {comp_count}, "
            f"Metrics: {m_count}, Narrative chunks: {c_count} (+ Gold ratio & sector marts built)"
        )
    finally:
        warehouse.close()
        vector_store.close()


@app.command("pipeline-run")
def pipeline_run(
    no_dbt: Annotated[
        bool, typer.Option("--no-dbt", help="Use native DuckDB SQL materialization instead of dbt")
    ] = False,
) -> None:
    """Run idempotent Bronze -> Silver -> Gold -> Quality Gate -> Qdrant Vector Sync pipeline."""
    settings.ensure_dirs()
    warehouse = FinancialWarehouse()
    vector_store = NarrativeVectorStore()
    try:
        res = run_end_to_end_pipeline(
            warehouse=warehouse, vector_store=vector_store, use_dbt=not no_dbt
        )
        console.print(
            Panel(
                f"IDX Seed Skipped (SHA-256 unchanged): {res.idx_seed_skipped}\n"
                f"Companies Upserted: {res.companies_upserted} | Metrics Upserted: {res.metrics_upserted}\n"
                f"PDFs Processed: {res.pdfs_processed} | Skipped: {res.pdfs_skipped}\n"
                f"Gold Marts Mode: {res.dbt_mode}\n"
                f"Data Quality Gate: {'PASS' if res.quality_gate.passed else 'FAIL'} "
                f"({res.quality_gate.total_checks} checks)\n"
                f"Chunks Synced to Qdrant: {res.chunks_synced_to_qdrant} | "
                f"Cache Invalidated: {res.cache_invalidated}",
                title="VeriFin Idempotent Pipeline Run",
                border_style="green",
            )
        )
    finally:
        warehouse.close()
        vector_store.close()


@app.command("quality-check")
def quality_check() -> None:
    """Run deterministic accounting & schema Data Quality Gate on DuckDB warehouse."""
    settings.ensure_dirs()
    warehouse = FinancialWarehouse()
    try:
        report = run_data_quality_gate(warehouse, raise_on_failure=False)
        table = Table(title="VeriFin Data Quality Gate Report")
        table.add_column("Check")
        table.add_column("Status")
        table.add_column("Violations", justify="right")
        table.add_column("Details")
        for chk in report.checks:
            table.add_row(
                chk.name,
                "[green]PASS[/green]" if chk.passed else "[red]FAIL[/red]",
                str(chk.violation_count),
                chk.details,
            )
        console.print(table)
        if not report.passed:
            raise typer.Exit(code=1)
    finally:
        warehouse.close()


@app.command("ingest-sec")
def ingest_sec(
    tickers: Annotated[
        list[str] | None,
        typer.Argument(help="Tickers to fetch, e.g. AAPL NVDA MSFT JPM TSLA (or use --all)"),
    ] = None,
    all_builtin: Annotated[
        bool,
        typer.Option("--all", help="Fetch all 30 built-in global US stocks from SEC EDGAR"),
    ] = False,
) -> None:
    """Fetch public 10-K financial metrics from SEC EDGAR into DuckDB & rebuild Gold marts."""
    import time

    from verifin.ingestion.sec_fetcher import TICKER_TO_CIK

    target_tickers = list(TICKER_TO_CIK.keys()) if all_builtin else (tickers or [])
    if not target_tickers:
        console.print(
            "[yellow]Specify one or more tickers (e.g. `verifin ingest-sec AAPL MSFT NVDA`) "
            "or pass `--all` for all 30 built-in global tickers.[/yellow]"
        )
        raise typer.Exit(code=1)

    settings.ensure_dirs()
    warehouse = FinancialWarehouse()
    try:
        succeeded = 0
        for idx, ticker in enumerate(target_tickers):
            try:
                profile = get_sec_company_profile(ticker)
                warehouse.upsert_companies([profile])
                metrics = fetch_sec_financial_metrics(ticker)
                count = warehouse.upsert_metrics(metrics)
                succeeded += 1
                console.print(
                    f"[cyan]{ticker.upper()}[/cyan] ({profile.sector}): "
                    f"upserted {count} verified metrics."
                )
            except Exception as exc:  # noqa: BLE001
                console.print(f"[red]{ticker.upper()}[/red]: skipped ({exc})")
            if idx < len(target_tickers) - 1:
                time.sleep(0.2)

        materialize_gold_marts_sql(warehouse)
        report = run_data_quality_gate(warehouse, raise_on_failure=False)
        status = (
            f"[green]PASS ({report.total_checks}/{report.total_checks} checks)[/green]"
            if report.passed
            else f"[yellow]FAIL ({', '.join(report.failed_checks)}) — run `verifin quality-check`[/yellow]"
        )
        console.print(
            f"[green]Ingested {succeeded}/{len(target_tickers)} SEC tickers & refreshed Gold marts.[/green] "
            f"Data Quality Gate: {status}"
        )
    finally:
        warehouse.close()


@app.command("ingest-pdf")
def ingest_pdf(
    pdf_path: Annotated[Path, typer.Argument(help="Path to local PDF file")],
    company: Annotated[
        str, typer.Option("--company", "-c", help="Company ticker/code, e.g. BBCA")
    ],
    year: Annotated[int, typer.Option("--year", "-y", help="Fiscal year, e.g. 2024")],
    section: Annotated[str, typer.Option("--section", "-s")] = "annual_report",
) -> None:
    """Parse a local PDF annual report and index page-cited chunks into Qdrant."""
    settings.ensure_dirs()
    vector_store = NarrativeVectorStore()
    try:
        chunks = parse_pdf_to_chunks(pdf_path, company=company, fiscal_year=year, section=section)
        count = vector_store.upsert_chunks(chunks)
        if settings.enable_semantic_cache:
            SemanticCache(vector_store=vector_store).clear()
        console.print(f"[green]Indexed {count} chunks[/green] from {pdf_path.name}.")
    finally:
        vector_store.close()


@app.command()
def ask(
    question: Annotated[str, typer.Argument(help="Question to ask VeriFin")],
    no_cache: Annotated[
        bool, typer.Option("--no-cache", help="Bypass semantic cache for this query")
    ] = False,
) -> None:
    """Query the Hybrid SQL + RAG Agent from the terminal."""
    settings.ensure_dirs()
    warehouse = FinancialWarehouse()
    vector_store = NarrativeVectorStore()
    try:
        agent = VeriFinAgent(warehouse=warehouse, vector_store=vector_store)
        res = agent.query(question, use_cache=not no_cache)
        cache_tag = f" | CACHE HIT ({res.cache_similarity:.2f})" if res.cache_hit else ""
        fb_tag = " | FAILOVER" if res.fallback_used else ""
        title = (
            f"VeriFin [{res.route_used.upper()} | {res.provider} | "
            f"{res.latency_ms:.0f} ms{cache_tag}{fb_tag}]"
        )
        console.print(
            Panel(
                res.answer,
                title=title,
                border_style="cyan"
                if res.cache_hit
                else ("green" if not res.abstained else "yellow"),
            )
        )
        if res.sql_query:
            console.print(f"[bold]SQL Executed:[/bold]\n{res.sql_query}")
        if res.citations:
            console.print("[bold]Citations:[/bold]")
            for c in res.citations:
                console.print(
                    f"  - {c.source_doc} (p. {c.page_number}, {c.company} FY{c.fiscal_year})"
                )
    finally:
        warehouse.close()
        vector_store.close()


@app.command("cache-clear")
def cache_clear() -> None:
    """Clear all entries in the local Qdrant semantic cache."""
    settings.ensure_dirs()
    vector_store = NarrativeVectorStore()
    try:
        SemanticCache(vector_store=vector_store).clear()
        console.print("[green]Semantic cache cleared.[/green]")
    finally:
        vector_store.close()


@app.command()
def mcp() -> None:
    """Start VeriFin as a Model Context Protocol (MCP) stdio server for AI clients."""
    from verifin.mcp_server.server import main as run_mcp

    run_mcp()


@app.command()
def serve(host: str = "0.0.0.0", port: int = 8000) -> None:
    """Start the FastAPI server with built-in VeriFin Web Studio UI."""
    console.print(
        Panel(
            f"[bold green]VeriFin Web Studio UI:[/bold green] http://localhost:{port}\n"
            f"[bold cyan]Swagger API Docs:[/bold cyan]      http://localhost:{port}/docs",
            title="Starting VeriFin Server",
            border_style="green",
        )
    )
    uvicorn.run("verifin.api.main:app", host=host, port=port, reload=True)


if __name__ == "__main__":
    app()
