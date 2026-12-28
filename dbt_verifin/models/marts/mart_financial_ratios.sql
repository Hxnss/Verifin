-- Gold layer: analytical financial ratios & YoY growth mart ready for verified Text-to-SQL
WITH pivoted AS (
    SELECT
        company,
        company_name,
        fiscal_year,
        unit,
        MAX(CASE WHEN metric_name = 'revenue' THEN metric_value END) AS revenue,
        MAX(CASE WHEN metric_name = 'net_income' THEN metric_value END) AS net_income
    FROM {{ ref('stg_financial_metrics') }}
    WHERE fiscal_period = 'FY'
    GROUP BY company, company_name, fiscal_year, unit
),
with_lag AS (
    SELECT
        *,
        LAG(revenue) OVER (PARTITION BY company ORDER BY fiscal_year) AS prev_revenue,
        LAG(net_income) OVER (PARTITION BY company ORDER BY fiscal_year) AS prev_net_income
    FROM pivoted
)
SELECT
    company,
    company_name,
    fiscal_year,
    unit,
    revenue,
    net_income,
    CASE
        WHEN revenue IS NOT NULL AND revenue <> 0
        THEN ROUND((net_income / revenue) * 100.0, 2)
    END AS net_profit_margin_pct,
    CASE
        WHEN prev_revenue IS NOT NULL AND prev_revenue <> 0
        THEN ROUND(((revenue - prev_revenue) / prev_revenue) * 100.0, 2)
    END AS revenue_yoy_growth_pct,
    CASE
        WHEN prev_net_income IS NOT NULL AND prev_net_income <> 0
        THEN ROUND(((net_income - prev_net_income) / prev_net_income) * 100.0, 2)
    END AS net_income_yoy_growth_pct
FROM with_lag
ORDER BY company, fiscal_year
