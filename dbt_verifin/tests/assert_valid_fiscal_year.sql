-- Custom dbt data quality test: fails if any fiscal year is outside [1995, 2035]
SELECT
    company,
    fiscal_year
FROM {{ ref('stg_financial_metrics') }}
WHERE fiscal_year < 1995 OR fiscal_year > 2035
