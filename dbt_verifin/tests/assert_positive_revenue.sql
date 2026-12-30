-- Custom dbt data quality test: fails if any company has non-positive annual revenue
SELECT
    company,
    fiscal_year,
    revenue
FROM {{ ref('mart_financial_ratios') }}
WHERE revenue IS NOT NULL AND revenue <= 0
