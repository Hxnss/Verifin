-- Gold layer: sector-level benchmark aggregations per exchange & fiscal year
SELECT
    sector,
    exchange,
    fiscal_year,
    unit,
    COUNT(DISTINCT company) AS company_count,
    ROUND(SUM(revenue), 2) AS total_sector_revenue,
    ROUND(SUM(net_income), 2) AS total_sector_net_income,
    ROUND(AVG(operating_margin_pct), 2) AS avg_operating_margin_pct,
    ROUND(AVG(net_profit_margin_pct), 2) AS avg_net_profit_margin_pct,
    ROUND(AVG(roe_pct), 2) AS avg_roe_pct,
    ROUND(AVG(revenue_yoy_growth_pct), 2) AS avg_revenue_yoy_growth_pct,
    ROUND(AVG(net_income_yoy_growth_pct), 2) AS avg_net_income_yoy_growth_pct
FROM {{ ref('mart_financial_ratios') }}
GROUP BY sector, exchange, fiscal_year, unit
ORDER BY fiscal_year DESC, avg_roe_pct DESC
