"""DuckDB analytical warehouse: Star Schema (facts + dim_companies), dbt marts & safe SQL."""

from __future__ import annotations

import re
import threading
from pathlib import Path

import duckdb

from verifin.config import settings
from verifin.schemas import CompanyProfile, FinancialMetric

# Strict allowlist: only read-only SELECT / WITH queries are permitted from the agent.
FORBIDDEN_SQL_PATTERN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|TRUNCATE|ATTACH|DETACH|COPY|EXPORT|IMPORT|PRAGMA|CALL)\b",
    re.IGNORECASE,
)


class FinancialWarehouse:
    """Manages Star Schema tables, SHA-256 manifest, Gold dbt marts, and safe read-only SQL."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = str(db_path) if db_path is not None else str(settings.duckdb_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = duckdb.connect(self.db_path)
        self._init_schema()

    @property
    def lock(self) -> threading.RLock:
        return self._lock

    @property
    def connection(self) -> duckdb.DuckDBPyConnection:
        return self._conn

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS dim_companies (
                    company VARCHAR PRIMARY KEY,
                    company_name VARCHAR NOT NULL,
                    sector VARCHAR NOT NULL,
                    exchange VARCHAR NOT NULL,
                    currency VARCHAR NOT NULL
                );
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS financial_metrics (
                    company VARCHAR NOT NULL,
                    company_name VARCHAR NOT NULL,
                    fiscal_year INTEGER NOT NULL,
                    fiscal_period VARCHAR NOT NULL,
                    metric_name VARCHAR NOT NULL,
                    value DOUBLE NOT NULL,
                    unit VARCHAR NOT NULL,
                    source_doc VARCHAR NOT NULL,
                    source_page INTEGER,
                    PRIMARY KEY (company, fiscal_year, fiscal_period, metric_name)
                );
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS ingestion_manifest (
                    source_id VARCHAR PRIMARY KEY,
                    source_type VARCHAR NOT NULL,
                    sha256_hash VARCHAR NOT NULL,
                    row_count INTEGER NOT NULL DEFAULT 0,
                    status VARCHAR NOT NULL DEFAULT 'ingested',
                    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                """
            )

    def upsert_companies(self, companies: list[CompanyProfile]) -> int:
        """Idempotently upsert Star Schema company dimension rows."""
        if not companies:
            return 0
        rows = [
            (c.company.upper(), c.company_name, c.sector, c.exchange.upper(), c.currency.upper())
            for c in companies
        ]
        with self._lock:
            self._conn.executemany(
                """
                INSERT OR REPLACE INTO dim_companies (
                    company, company_name, sector, exchange, currency
                ) VALUES (?, ?, ?, ?, ?)
                """,
                rows,
            )
        return len(rows)

    def upsert_metrics(self, metrics: list[FinancialMetric]) -> int:
        """Idempotently insert or update financial metrics."""
        if not metrics:
            return 0
        rows = [
            (
                m.company.upper(),
                m.company_name,
                m.fiscal_year,
                m.fiscal_period.upper(),
                m.metric_name.lower(),
                m.value,
                m.unit,
                m.source_doc,
                m.source_page,
            )
            for m in metrics
        ]
        with self._lock:
            self._conn.executemany(
                """
                INSERT OR REPLACE INTO financial_metrics (
                    company, company_name, fiscal_year, fiscal_period,
                    metric_name, value, unit, source_doc, source_page
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
        return len(rows)

    def _table_exists(self, table_name: str) -> bool:
        with self._lock:
            res = self._conn.execute(
                "SELECT COUNT(*) FROM information_schema.tables "
                "WHERE table_schema = 'main' AND table_name = ?",
                [table_name],
            ).fetchone()
            return bool(res and res[0] > 0)

    def get_schema_summary(self) -> str:
        """Return Star Schema + dbt Gold mart metadata for Text-to-SQL & Router prompts."""
        with self._lock:
            companies = [
                r[0]
                for r in self._conn.execute(
                    "SELECT DISTINCT company FROM financial_metrics ORDER BY company"
                ).fetchall()
            ]
            metrics = [
                r[0]
                for r in self._conn.execute(
                    "SELECT DISTINCT metric_name FROM financial_metrics ORDER BY metric_name"
                ).fetchall()
            ]
            years = [
                r[0]
                for r in self._conn.execute(
                    "SELECT DISTINCT fiscal_year FROM financial_metrics ORDER BY fiscal_year"
                ).fetchall()
            ]
            sectors = [
                r[0]
                for r in self._conn.execute(
                    "SELECT DISTINCT sector FROM dim_companies ORDER BY sector"
                ).fetchall()
            ]
            has_ratios = self._table_exists("mart_financial_ratios")
            has_sectors = self._table_exists("mart_sector_benchmarks")

        summary = (
            "Table 1: financial_metrics (Bronze/Fact table — exact verified figures)\n"
            "  Columns: company (VARCHAR), company_name (VARCHAR), fiscal_year (INTEGER), "
            "fiscal_period (VARCHAR: 'FY'), metric_name (VARCHAR), value (DOUBLE), "
            "unit (VARCHAR: 'IDR_TRILLION' or 'USD'), source_doc (VARCHAR), source_page (INTEGER)\n"
            "Table 2: dim_companies (Dimension table — sector & exchange metadata)\n"
            "  Columns: company (VARCHAR), company_name (VARCHAR), sector (VARCHAR), "
            "exchange (VARCHAR), currency (VARCHAR)\n"
        )

        if has_ratios:
            summary += (
                "Table 3: mart_financial_ratios (Gold dbt mart — precomputed financial ratios & YoY growth)\n"
                "  Columns: company, company_name, sector, exchange, fiscal_year, unit, "
                "revenue, operating_income, net_income, total_assets, total_liabilities, "
                "stockholders_equity, operating_margin_pct, net_profit_margin_pct, "
                "roe_pct, roa_pct, debt_to_equity_ratio, revenue_yoy_growth_pct, "
                "net_income_yoy_growth_pct\n"
            )

        if has_sectors:
            summary += (
                "Table 4: mart_sector_benchmarks (Gold dbt mart — sector-level averages per year)\n"
                "  Columns: sector, exchange, fiscal_year, unit, company_count, "
                "total_sector_revenue, total_sector_net_income, avg_net_profit_margin_pct, "
                "avg_roe_pct, avg_revenue_yoy_growth_pct\n"
            )

        summary += (
            f"Available companies: {companies}\n"
            f"Available sectors: {sectors}\n"
            f"Available fiscal_years: {years}\n"
            f"Available metric_names: {metrics}\n"
        )
        return summary

    def execute_readonly_sql(self, sql: str, max_rows: int = 50) -> list[dict]:
        """Validate and execute a read-only SQL query safely."""
        cleaned = sql.strip().rstrip(";")
        if not cleaned:
            raise ValueError("SQL query is empty.")
        if ";" in cleaned:
            raise ValueError("Multiple SQL statements are not allowed.")
        upper_start = cleaned.lstrip("(").upper()
        if not upper_start.startswith(("SELECT", "WITH")):
            raise ValueError("Only SELECT or WITH read-only queries are allowed.")
        if FORBIDDEN_SQL_PATTERN.search(cleaned):
            raise ValueError("Query contains forbidden write/DDL SQL keywords.")

        with self._lock:
            cursor = self._conn.execute(cleaned)
            columns = [desc[0] for desc in cursor.description]
            rows = cursor.fetchmany(max_rows)
            return [dict(zip(columns, row, strict=False)) for row in rows]

    def close(self) -> None:
        with self._lock:
            self._conn.close()
