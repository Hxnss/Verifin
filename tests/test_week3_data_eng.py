"""Week 3 tests: Validate dbt project structure & future Dagster/data quality gates."""

from pathlib import Path


def test_dbt_project_files_exist():
    dbt_root = Path(__file__).parent.parent / "dbt_verifin"
    assert (dbt_root / "dbt_project.yml").exists()
    assert (dbt_root / "models" / "staging" / "stg_financial_metrics.sql").exists()
    assert (dbt_root / "models" / "marts" / "mart_financial_ratios.sql").exists()
