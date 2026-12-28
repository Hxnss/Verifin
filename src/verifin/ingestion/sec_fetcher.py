"""Public SEC EDGAR Company Facts fetcher (100% free, no API key required)."""

from __future__ import annotations

import httpx

from verifin.config import settings
from verifin.schemas import FinancialMetric

# Well-known public CIKs for quick onboarding (extensible via SEC company_tickers.json)
TICKER_TO_CIK: dict[str, tuple[str, str]] = {
    "AAPL": ("0000320193", "Apple Inc."),
    "MSFT": ("0000789019", "Microsoft Corporation"),
    "NVDA": ("0001045810", "NVIDIA Corporation"),
    "GOOGL": ("0001652044", "Alphabet Inc."),
    "AMZN": ("0001018724", "Amazon.com, Inc."),
}

# Mapping from XBRL US-GAAP tags to standardized metric names
XBRL_METRIC_MAP: dict[str, list[str]] = {
    "revenue": [
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Revenues",
        "SalesRevenueNet",
    ],
    "net_income": ["NetIncomeLoss"],
    "operating_income": ["OperatingIncomeLoss"],
    "total_assets": ["Assets"],
    "total_liabilities": ["Liabilities"],
    "stockholders_equity": ["StockholdersEquity"],
    "cash_and_equivalents": ["CashAndCashEquivalentsAtCarryingValue"],
}


def fetch_sec_financial_metrics(
    ticker: str,
    years: list[int] | None = None,
    user_agent: str | None = None,
) -> list[FinancialMetric]:
    """Fetch verified annual (10-K) financial metrics directly from SEC EDGAR public JSON API."""
    symbol = ticker.upper()
    if symbol not in TICKER_TO_CIK:
        raise ValueError(
            f"Ticker '{symbol}' not in built-in map. Supported: {sorted(TICKER_TO_CIK)}"
        )

    cik, company_name = TICKER_TO_CIK[symbol]
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
    headers = {"User-Agent": user_agent or settings.sec_user_agent}

    with httpx.Client(timeout=30.0) as client:
        resp = client.get(url, headers=headers)
        resp.raise_for_status()
        payload = resp.json()

    us_gaap = payload.get("facts", {}).get("us-gaap", {})
    target_years = set(years) if years else {2022, 2023, 2024, 2025}
    metrics_by_key: dict[tuple[int, str], FinancialMetric] = {}

    for std_name, xbrl_tags in XBRL_METRIC_MAP.items():
        for tag in xbrl_tags:
            tag_data = us_gaap.get(tag)
            if not tag_data:
                continue
            usd_entries = tag_data.get("units", {}).get("USD", [])
            for entry in usd_entries:
                if entry.get("form") != "10-K" or entry.get("fp") != "FY":
                    continue
                fy = entry.get("fy")
                val = entry.get("val")
                if fy not in target_years or val is None:
                    continue
                key = (int(fy), std_name)
                if key not in metrics_by_key:
                    metrics_by_key[key] = FinancialMetric(
                        company=symbol,
                        company_name=company_name,
                        fiscal_year=int(fy),
                        fiscal_period="FY",
                        metric_name=std_name,
                        value=float(val),
                        unit="USD",
                        source_doc=f"SEC_10K_{symbol}_FY{fy}_{entry.get('accn', 'edgar')}",
                        source_page=None,
                    )
            # Stop checking fallback XBRL tags if we found data for this metric
            if any(k[1] == std_name for k in metrics_by_key):
                break

    return list(metrics_by_key.values())
