-- Silver layer: standardized, cleaned financial metrics from Bronze DuckDB table
SELECT
    UPPER(TRIM(company)) AS company,
    TRIM(company_name) AS company_name,
    CAST(fiscal_year AS INTEGER) AS fiscal_year,
    UPPER(TRIM(fiscal_period)) AS fiscal_period,
    LOWER(TRIM(metric_name)) AS metric_name,
    CAST(value AS DOUBLE) AS metric_value,
    UPPER(TRIM(unit)) AS unit,
    source_doc,
    source_page
FROM main.financial_metrics
WHERE value IS NOT NULL
