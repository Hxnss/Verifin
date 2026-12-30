"""Model Context Protocol (MCP) server exposing VeriFin's verified SQL & Hybrid RAG tools.

Start via CLI:
    verifin mcp
or:
    python -m verifin.mcp_server.server
"""

from __future__ import annotations

from typing import Any

from verifin.agent.orchestrator import VeriFinAgent
from verifin.config import settings
from verifin.storage.vector_store import NarrativeVectorStore
from verifin.storage.warehouse import FinancialWarehouse


class VeriFinToolService:
    """Stateless-friendly tool facade shared between FastMCP and unit tests."""

    def __init__(
        self,
        warehouse: FinancialWarehouse,
        vector_store: NarrativeVectorStore,
        agent: VeriFinAgent | None = None,
    ) -> None:
        self.warehouse = warehouse
        self.vector_store = vector_store
        self.agent = agent or VeriFinAgent(warehouse=warehouse, vector_store=vector_store)

    def list_indexed_companies(self) -> dict[str, Any]:
        """List available companies, fiscal years, metric names, and warehouse schema."""
        return {
            "schema_summary": self.warehouse.get_schema_summary(),
            "cache_stats": self.agent.cache.stats() if self.agent.cache else None,
        }

    def query_financial_warehouse(self, sql: str) -> dict[str, Any]:
        """Execute a strictly read-only DuckDB SELECT/WITH query against verified metrics."""
        rows = self.warehouse.execute_readonly_sql(sql)
        return {"sql": sql, "row_count": len(rows), "rows": rows}

    def search_financial_narratives(
        self,
        query: str,
        company: str | None = None,
        fiscal_year: int | None = None,
        top_k: int = 4,
    ) -> dict[str, Any]:
        """Hybrid dense+lexical search over indexed annual report & regulatory narratives."""
        hits = self.vector_store.hybrid_search(
            query=query,
            top_k=max(1, min(top_k, 10)),
            companies=[company.upper()] if company else None,
            fiscal_years=[int(fiscal_year)] if fiscal_year else None,
        )
        return {"query": query, "hit_count": len(hits), "hits": hits}

    def ask_verifin(self, question: str, use_cache: bool = True) -> dict[str, Any]:
        """Run VeriFin's full verified Hybrid SQL + RAG agent with citations and trace."""
        res = self.agent.query(question, use_cache=use_cache)
        return res.model_dump()


def create_mcp_server(service: VeriFinToolService | None = None):
    """Build a FastMCP server instance with VeriFin's 4 verified financial tools."""
    try:
        from fastmcp import FastMCP
    except ImportError as exc:
        raise RuntimeError(
            "fastmcp belum terinstall. Jalankan: pip install -e '.[prod-ai]'"
        ) from exc

    if service is None:
        settings.ensure_dirs()
        warehouse = FinancialWarehouse()
        vector_store = NarrativeVectorStore()
        service = VeriFinToolService(warehouse=warehouse, vector_store=vector_store)

    mcp = FastMCP(
        name="verifin",
        instructions=(
            "VeriFin provides verified financial & regulatory research backed by read-only "
            "DuckDB SQL calculations and page-cited Hybrid RAG over annual reports."
        ),
    )

    @mcp.tool()
    def list_indexed_companies() -> dict[str, Any]:
        """Inspect available companies, fiscal years, metrics, and cache stats in VeriFin."""
        return service.list_indexed_companies()

    @mcp.tool()
    def query_financial_warehouse(sql: str) -> dict[str, Any]:
        """Run a read-only DuckDB SELECT/WITH query over verified financial_metrics."""
        return service.query_financial_warehouse(sql)

    @mcp.tool()
    def search_financial_narratives(
        query: str,
        company: str | None = None,
        fiscal_year: int | None = None,
        top_k: int = 4,
    ) -> dict[str, Any]:
        """Search annual report narratives (strategy, risks, commentary) with page citations."""
        return service.search_financial_narratives(
            query=query, company=company, fiscal_year=fiscal_year, top_k=top_k
        )

    @mcp.tool()
    def ask_verifin(question: str, use_cache: bool = True) -> dict[str, Any]:
        """Ask a financial/regulatory question using VeriFin's Hybrid SQL + RAG verified agent."""
        return service.ask_verifin(question=question, use_cache=use_cache)

    return mcp


def main() -> None:
    mcp = create_mcp_server()
    mcp.run()


if __name__ == "__main__":
    main()
