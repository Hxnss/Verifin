"""Public SEC EDGAR Company Facts fetcher (100% free, no API key required, 12 global stocks)."""

from __future__ import annotations

import httpx

from verifin.config import settings
from verifin.schemas import CompanyProfile, FinancialMetric

# 12 major US public companies across Tech/AI, Finance, EV, and Consumer sectors
TICKER_TO_CIK: dict[str, tuple[str, str, str, str]] = {
    "AAPL": ("0000320193", "Apple Inc.", "Technology", "NASDAQ"),
    "MSFT": ("0000789019", "Microsoft Corporation", "Technology", "NASDAQ"),
    "NVDA": ("0001045810", "NVIDIA Corporation", "Semiconductors & AI", "NASDAQ"),
    "GOOGL": ("0001652044", "Alphabet Inc.", "Technology", "NASDAQ"),
    "AMZN": ("0001018724", "Amazon.com, Inc.", "E-Commerce & Cloud", "NASDAQ"),
    "META": ("0001326801", "Meta Platforms, Inc.", "Technology", "NASDAQ"),
    "AMD": ("0000002488", "Advanced Micro Devices, Inc.", "Semiconductors & AI", "NASDAQ"),
    "TSLA": ("0001318605", "Tesla, Inc.", "Automotive & EV", "NASDAQ"),
    "JPM": ("0000019617", "JPMorgan Chase & Co.", "Banking", "NYSE"),
    "V": ("0001403161", "Visa Inc.", "Financial Services", "NYSE"),
    "WMT": ("0000104169", "Walmart Inc.", "Consumer Retail", "NYSE"),
    "KO": ("0000021344", "The Coca-Cola Company", "Consumer Goods", "NYSE"),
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


def get_sec_company_profile(ticker: str) -> CompanyProfile:
    """Return Star Schema CompanyProfile metadata for a supported SEC ticker."""
    symbol = ticker.upper()
    if symbol not in TICKER_TO_CIK:
        raise ValueError(
            f"Ticker '{symbol}' not in built-in map. Supported: {sorted(TICKER_TO_CIK)}"
        )
    _cik, company_name, sector, exchange = TICKER_TO_CIK[symbol]
    return CompanyProfile(
        company=symbol,
        company_name=company_name,
        sector=sector,
        exchange=exchange,
        currency="USD",
    )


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

    cik, company_name, _sector, _exchange = TICKER_TO_CIK[symbol]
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
