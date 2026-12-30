"""Public SEC EDGAR Company Facts fetcher (100% free, no API key required, 12 global stocks).

Correctly handles SEC XBRL comparative-period rows: a single 10-K filing stamps prior-year
comparative balance sheet & equity rows with the same `fy` (filing year). We filter flow
metrics to full-year durations (330-400 days) and select the latest `(end, filed)` date per
fiscal year so Assets, Liabilities, and Equity always come from the exact same balance-sheet date.
"""

from __future__ import annotations

from datetime import date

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

# Mapping from standardized metric names to prioritized US-GAAP XBRL tags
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
    "stockholders_equity": [
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
        "StockholdersEquity",
    ],
    "cash_and_equivalents": ["CashAndCashEquivalentsAtCarryingValue"],
}

FLOW_METRICS = {"revenue", "net_income", "operating_income"}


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


def _is_full_fiscal_year_duration(entry: dict) -> bool:
    """Ensure income-statement flow entries represent a full annual period (not a 90-day Q4)."""
    start_str = entry.get("start")
    end_str = entry.get("end")
    if not start_str or not end_str:
        return False
    try:
        days = (date.fromisoformat(str(end_str)) - date.fromisoformat(str(start_str))).days
    except ValueError:
        return False
    return 330 <= days <= 400


def parse_sec_companyfacts(
    payload: dict,
    ticker: str,
    company_name: str,
    years: list[int] | None = None,
) -> list[FinancialMetric]:
    """Parse SEC XBRL companyfacts JSON, picking latest `(end, filed)` date per fiscal year."""
    symbol = ticker.upper()
    us_gaap = payload.get("facts", {}).get("us-gaap", {})
    target_years = set(years) if years else {2022, 2023, 2024, 2025}
    metrics_by_key: dict[tuple[int, str], FinancialMetric] = {}

    for std_name, xbrl_tags in XBRL_METRIC_MAP.items():
        is_flow = std_name in FLOW_METRICS
        # Group valid 10-K FY entries across all fallback tags by fiscal year.
        # Pick the latest `end` date first (never mixing comparative prior-year rows into `fy`),
        # breaking ties by XBRL tag priority (`-tag_idx`) and latest `filed` date.
        best_per_fy: dict[int, tuple[tuple[str, int, str], dict]] = {}
        for tag_idx, tag in enumerate(xbrl_tags):
            tag_data = us_gaap.get(tag)
            if not tag_data:
                continue
            usd_entries = tag_data.get("units", {}).get("USD", [])

            for entry in usd_entries:
                if entry.get("form") != "10-K" or entry.get("fp") != "FY":
                    continue
                fy = entry.get("fy")
                val = entry.get("val")
                end_str = str(entry.get("end") or "")
                filed_str = str(entry.get("filed") or "")
                if fy not in target_years or val is None or not end_str:
                    continue
                if is_flow and not _is_full_fiscal_year_duration(entry):
                    continue

                fy_int = int(fy)
                sort_key = (end_str, -tag_idx, filed_str)
                prev = best_per_fy.get(fy_int)
                if prev is None or sort_key > prev[0]:
                    best_per_fy[fy_int] = (sort_key, entry)

        for fy_int, (_sort_key, best_entry) in best_per_fy.items():
            metrics_by_key[(fy_int, std_name)] = FinancialMetric(
                company=symbol,
                company_name=company_name,
                fiscal_year=fy_int,
                fiscal_period="FY",
                metric_name=std_name,
                value=float(best_entry["val"]),
                unit="USD",
                source_doc=(
                    f"SEC_10K_{symbol}_FY{fy_int}_{best_entry.get('accn', 'edgar')}"
                ),
                source_page=None,
            )

    return list(metrics_by_key.values())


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

    return parse_sec_companyfacts(
        payload=payload,
        ticker=symbol,
        company_name=company_name,
        years=years,
    )
