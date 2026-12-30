-- Silver layer: standardized financial metrics enriched with Star Schema dim_companies
SELECT
    UPPER(TRIM(f.company)) AS company,
    COALESCE(TRIM(d.company_name), TRIM(f.company_name)) AS company_name,
    COALESCE(TRIM(d.sector), 'Other') AS sector,
    COALESCE(UPPER(TRIM(d.exchange)), 'UNKNOWN') AS exchange,
    CAST(f.fiscal_year AS INTEGER) AS fiscal_year,
    UPPER(TRIM(f.fiscal_period)) AS fiscal_period,
    LOWER(TRIM(f.metric_name)) AS metric_name,
    CAST(f.value AS DOUBLE) AS metric_value,
    UPPER(TRIM(f.unit)) AS unit,
    f.source_doc,
    f.source_page
FROM main.financial_metrics AS f
LEFT JOIN main.dim_companies AS d
    ON UPPER(TRIM(f.company)) = UPPER(TRIM(d.company))
WHERE f.value IS NOT NULL
