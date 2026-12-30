-- Gold layer: analytical financial ratios & YoY growth mart ready for verified Text-to-SQL
WITH pivoted AS (
    SELECT
        company,
        company_name,
        sector,
        exchange,
        fiscal_year,
        unit,
        MAX(CASE WHEN metric_name = 'revenue' THEN metric_value END) AS revenue,
        MAX(CASE WHEN metric_name = 'operating_income' THEN metric_value END) AS operating_income,
        MAX(CASE WHEN metric_name = 'net_income' THEN metric_value END) AS net_income,
        MAX(CASE WHEN metric_name = 'total_assets' THEN metric_value END) AS total_assets,
        MAX(CASE WHEN metric_name = 'total_liabilities' THEN metric_value END) AS total_liabilities,
        MAX(CASE WHEN metric_name = 'stockholders_equity' THEN metric_value END) AS stockholders_equity
    FROM {{ ref('stg_financial_metrics') }}
    WHERE fiscal_period = 'FY'
    GROUP BY company, company_name, sector, exchange, fiscal_year, unit
),
with_lag AS (
    SELECT
        *,
        LAG(revenue) OVER (PARTITION BY company, unit ORDER BY fiscal_year) AS prev_revenue,
        LAG(net_income) OVER (PARTITION BY company, unit ORDER BY fiscal_year) AS prev_net_income
    FROM pivoted
)
SELECT
    company,
    company_name,
    sector,
    exchange,
    fiscal_year,
    unit,
    revenue,
    operating_income,
    net_income,
    total_assets,
    total_liabilities,
    stockholders_equity,
    CASE
        WHEN revenue IS NOT NULL AND revenue <> 0 AND operating_income IS NOT NULL
        THEN ROUND((operating_income / revenue) * 100.0, 2)
    END AS operating_margin_pct,
    CASE
        WHEN revenue IS NOT NULL AND revenue <> 0 AND net_income IS NOT NULL
        THEN ROUND((net_income / revenue) * 100.0, 2)
    END AS net_profit_margin_pct,
    CASE
        WHEN stockholders_equity IS NOT NULL AND stockholders_equity <> 0 AND net_income IS NOT NULL
        THEN ROUND((net_income / stockholders_equity) * 100.0, 2)
    END AS roe_pct,
    CASE
        WHEN total_assets IS NOT NULL AND total_assets <> 0 AND net_income IS NOT NULL
        THEN ROUND((net_income / total_assets) * 100.0, 2)
    END AS roa_pct,
    CASE
        WHEN stockholders_equity IS NOT NULL AND stockholders_equity <> 0 AND total_liabilities IS NOT NULL
        THEN ROUND(total_liabilities / stockholders_equity, 2)
    END AS debt_to_equity_ratio,
    CASE
        WHEN prev_revenue IS NOT NULL AND prev_revenue <> 0 AND revenue IS NOT NULL
        THEN ROUND(((revenue - prev_revenue) / prev_revenue) * 100.0, 2)
    END AS revenue_yoy_growth_pct,
    CASE
        WHEN prev_net_income IS NOT NULL AND prev_net_income <> 0 AND net_income IS NOT NULL
        THEN ROUND(((net_income - prev_net_income) / prev_net_income) * 100.0, 2)
    END AS net_income_yoy_growth_pct
FROM with_lag
ORDER BY sector, company, fiscal_year
