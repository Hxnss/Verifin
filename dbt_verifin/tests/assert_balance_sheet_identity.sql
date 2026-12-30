-- Custom dbt accounting test: Assets must equal Liabilities + Equity within 1% tolerance
SELECT
    company,
    fiscal_year,
    total_assets,
    total_liabilities,
    stockholders_equity,
    ROUND(ABS(total_assets - (total_liabilities + stockholders_equity)), 4) AS balance_diff
FROM {{ ref('mart_financial_ratios') }}
WHERE total_assets IS NOT NULL
  AND total_liabilities IS NOT NULL
  AND stockholders_equity IS NOT NULL
  AND ABS(total_assets - (total_liabilities + stockholders_equity))
      > GREATEST(0.5, ABS(total_assets) * 0.01)
