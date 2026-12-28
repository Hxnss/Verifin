"""DuckDB analytical warehouse for verified structured financial metrics."""

from __future__ import annotations

import re
from pathlib import Path

import duckdb

from verifin.config import settings
from verifin.schemas import FinancialMetric

# Strict allowlist: only read-only SELECT / WITH queries are permitted from the agent.
FORBIDDEN_SQL_PATTERN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|TRUNCATE|ATTACH|DETACH|COPY|EXPORT|IMPORT|PRAGMA|CALL)\b",
    re.IGNORECASE,
)


class FinancialWarehouse:
    """Manages structured financial metrics in DuckDB with idempotent upserts & safe SQL."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = str(db_path) if db_path is not None else str(settings.duckdb_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = duckdb.connect(self.db_path)
        self._init_schema()

    def _init_schema(self) -> None:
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

    def get_schema_summary(self) -> str:
        """Return table schema and available companies/metrics for the Text-to-SQL prompt."""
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
        return (
            "Table: financial_metrics\n"
            "Columns:\n"
            "  - company (VARCHAR): ticker/code, e.g. 'BBCA', 'BBRI', 'AAPL', 'NVDA'\n"
            "  - company_name (VARCHAR): full legal name\n"
            "  - fiscal_year (INTEGER): e.g. 2023, 2024, 2025\n"
            "  - fiscal_period (VARCHAR): 'FY', 'Q1', 'Q2', 'Q3', 'Q4'\n"
            "  - metric_name (VARCHAR): standardized metric key\n"
            "  - value (DOUBLE): numeric value\n"
            "  - unit (VARCHAR): e.g. 'IDR_BILLION', 'USD', 'PERCENT'\n"
            "  - source_doc (VARCHAR): source filing/PDF filename\n"
            "  - source_page (INTEGER): page number if available\n"
            f"Available companies: {companies}\n"
            f"Available fiscal_years: {years}\n"
            f"Available metric_names: {metrics}\n"
        )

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

        cursor = self._conn.execute(cleaned)
        columns = [desc[0] for desc in cursor.description]
        rows = cursor.fetchmany(max_rows)
        return [dict(zip(columns, row, strict=False)) for row in rows]

    def close(self) -> None:
        self._conn.close()
