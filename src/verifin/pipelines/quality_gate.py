"""Deterministic Data Quality Gate blocking corrupted financial data before Vector Sync."""

from __future__ import annotations

from pydantic import BaseModel, Field

from verifin.storage.warehouse import FinancialWarehouse


class DataQualityGateError(RuntimeError):
    """Raised when one or more data quality contracts fail, halting downstream sync."""

    def __init__(self, report: QualityGateReport) -> None:
        self.report = report
        failed = ", ".join(report.failed_checks)
        super().__init__(f"Data Quality Gate FAILED ({failed}). Downstream vector sync blocked.")


class QualityCheckResult(BaseModel):
    name: str
    passed: bool
    violation_count: int = 0
    details: str = ""


class QualityGateReport(BaseModel):
    passed: bool
    total_checks: int
    failed_checks: list[str] = Field(default_factory=list)
    checks: list[QualityCheckResult] = Field(default_factory=list)


def run_data_quality_gate(
    warehouse: FinancialWarehouse,
    raise_on_failure: bool = True,
) -> QualityGateReport:
    """Run accounting & schema quality contracts against DuckDB financial_metrics."""
    checks: list[QualityCheckResult] = []

    # 1. Non-empty metrics table
    cnt_rows = warehouse.execute_readonly_sql("SELECT COUNT(*) AS cnt FROM financial_metrics")
    total_rows = int(cnt_rows[0]["cnt"]) if cnt_rows else 0
    checks.append(
        QualityCheckResult(
            name="non_empty_metrics",
            passed=total_rows > 0,
            violation_count=0 if total_rows > 0 else 1,
            details=f"Total financial_metrics rows: {total_rows}",
        )
    )

    # 2. Positive revenue check
    bad_rev = warehouse.execute_readonly_sql(
        "SELECT company, fiscal_year, value FROM financial_metrics "
        "WHERE LOWER(metric_name) = 'revenue' AND value <= 0"
    )
    checks.append(
        QualityCheckResult(
            name="positive_revenue",
            passed=len(bad_rev) == 0,
            violation_count=len(bad_rev),
            details="All revenue values > 0" if not bad_rev else f"Violations: {bad_rev[:5]}",
        )
    )

    # 3. Valid fiscal year range
    bad_years = warehouse.execute_readonly_sql(
        "SELECT company, fiscal_year FROM financial_metrics "
        "WHERE fiscal_year < 1995 OR fiscal_year > 2035"
    )
    checks.append(
        QualityCheckResult(
            name="valid_fiscal_year_range",
            passed=len(bad_years) == 0,
            violation_count=len(bad_years),
            details=(
                "All fiscal years in [1995, 2035]"
                if not bad_years
                else f"Violations: {bad_years[:5]}"
            ),
        )
    )

    # 4. Source document provenance non-empty
    bad_src = warehouse.execute_readonly_sql(
        "SELECT company, fiscal_year, metric_name FROM financial_metrics "
        "WHERE TRIM(COALESCE(source_doc, '')) = ''"
    )
    checks.append(
        QualityCheckResult(
            name="non_empty_source_provenance",
            passed=len(bad_src) == 0,
            violation_count=len(bad_src),
            details=(
                "All rows have source_doc provenance"
                if not bad_src
                else f"Missing source_doc: {bad_src[:5]}"
            ),
        )
    )

    # 5. Accounting Balance Sheet Identity: Assets ≈ Liabilities + Equity (<= 1% relative tolerance)
    bad_bs = warehouse.execute_readonly_sql(
        """
        WITH bs AS (
            SELECT
                company,
                fiscal_year,
                MAX(CASE WHEN LOWER(metric_name) = 'total_assets' THEN value END) AS assets,
                MAX(CASE WHEN LOWER(metric_name) = 'total_liabilities' THEN value END) AS liabilities,
                MAX(CASE WHEN LOWER(metric_name) = 'stockholders_equity' THEN value END) AS equity
            FROM financial_metrics
            WHERE fiscal_period = 'FY'
            GROUP BY company, fiscal_year
        )
        SELECT
            company,
            fiscal_year,
            assets,
            liabilities,
            equity,
            ROUND(ABS(assets - (liabilities + equity)), 4) AS diff
        FROM bs
        WHERE assets IS NOT NULL
          AND liabilities IS NOT NULL
          AND equity IS NOT NULL
          AND ABS(assets - (liabilities + equity)) > GREATEST(0.5, ABS(assets) * 0.01)
        """
    )
    checks.append(
        QualityCheckResult(
            name="balance_sheet_identity",
            passed=len(bad_bs) == 0,
            violation_count=len(bad_bs),
            details=(
                "Assets = Liabilities + Equity verified across all complete balance sheets"
                if not bad_bs
                else f"Imbalanced rows: {bad_bs[:5]}"
            ),
        )
    )

    failed_names = [c.name for c in checks if not c.passed]
    report = QualityGateReport(
        passed=len(failed_names) == 0,
        total_checks=len(checks),
        failed_checks=failed_names,
        checks=checks,
    )
    if raise_on_failure and not report.passed:
        raise DataQualityGateError(report)
    return report
