"""Command-line interface for VeriFin (seed, ingest SEC/PDF, query, serve)."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
import uvicorn
from rich.console import Console
from rich.panel import Panel

from verifin.agent.orchestrator import VeriFinAgent
from verifin.config import settings
from verifin.ingestion.pdf_parser import parse_pdf_to_chunks
from verifin.ingestion.sample_seed import get_sample_metrics, get_sample_narratives
from verifin.ingestion.sec_fetcher import fetch_sec_financial_metrics
from verifin.storage.vector_store import NarrativeVectorStore
from verifin.storage.warehouse import FinancialWarehouse

app = typer.Typer(help="VeriFin — Verified Financial & Regulatory Intelligence CLI")
console = Console()


@app.command()
def seed() -> None:
    """Seed local DuckDB + Qdrant with built-in IDX sample financial data & narratives."""
    settings.ensure_dirs()
    warehouse = FinancialWarehouse()
    vector_store = NarrativeVectorStore()
    try:
        m_count = warehouse.upsert_metrics(get_sample_metrics())
        c_count = vector_store.upsert_chunks(get_sample_narratives())
        console.print(
            f"[green]Seeded successfully![/green] Metrics: {m_count}, Narrative chunks: {c_count}"
        )
    finally:
        warehouse.close()
        vector_store.close()


@app.command("ingest-sec")
def ingest_sec(
    tickers: Annotated[
        list[str], typer.Argument(help="Tickers to fetch, e.g. AAPL NVDA MSFT")
    ],
) -> None:
    """Fetch public 10-K financial metrics from SEC EDGAR into DuckDB."""
    settings.ensure_dirs()
    warehouse = FinancialWarehouse()
    try:
        for ticker in tickers:
            metrics = fetch_sec_financial_metrics(ticker)
            count = warehouse.upsert_metrics(metrics)
            console.print(f"[cyan]{ticker.upper()}[/cyan]: upserted {count} verified metrics.")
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
                border_style="cyan" if res.cache_hit else ("green" if not res.abstained else "yellow"),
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
    from verifin.cache.semantic_cache import SemanticCache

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
    """Start the FastAPI server."""
    uvicorn.run("verifin.api.main:app", host=host, port=port, reload=True)


if __name__ == "__main__":
    app()
