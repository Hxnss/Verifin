"""Public SEC EDGAR Company Facts fetcher (100% free, no API key required).

Built-in catalog covers 30 major global US companies across 9 sectors, plus dynamic live
ticker resolution via SEC EDGAR's public `company_tickers.json` (~10,000+ US public tickers).

US-GAAP XBRL Balance Sheet & Flow Hardening:
1. Selects latest `(end, -tag_priority, filed)` per fiscal year so comparative prior-year rows
   inside a 10-K filing are never mixed into current `fy`.
2. Aligns `Assets`, `Liabilities`, and `StockholdersEquity` to the exact same balance-sheet date.
3. Supports bank revenue tag (`RevenuesNetOfInterestExpense`), `LiabilitiesCurrent + Noncurrent`
   reconstruction when the `Liabilities` subtotal tag is omitted, and mezzanine/temporary equity
   reconciliation (`Assets = Liabilities + Total Equity`) so `balance_sheet_identity` passes cleanly.
4. Enforces full-year duration (330–400 days) on income-statement flow metrics.
"""

from __future__ import annotations

from datetime import date

import httpx

from verifin.config import settings
from verifin.schemas import CompanyProfile, FinancialMetric

# 30 major US public companies across 9 sectors (all 10-digit CIKs verified directly on sec.gov)
TICKER_TO_CIK: dict[str, tuple[str, str, str, str]] = {
    # Technology (7)
    "AAPL": ("0000320193", "Apple Inc.", "Technology", "NASDAQ"),
    "MSFT": ("0000789019", "Microsoft Corporation", "Technology", "NASDAQ"),
    "GOOGL": ("0001652044", "Alphabet Inc.", "Technology", "NASDAQ"),
    "META": ("0001326801", "Meta Platforms, Inc.", "Technology", "NASDAQ"),
    "ORCL": ("0001341439", "Oracle Corporation", "Technology", "NYSE"),
    "CRM": ("0001108524", "Salesforce, Inc.", "Technology", "NYSE"),
    "ADBE": ("0000796343", "Adobe Inc.", "Technology", "NASDAQ"),
    # Semiconductors & AI (5)
    "NVDA": ("0001045810", "NVIDIA Corporation", "Semiconductors & AI", "NASDAQ"),
    "AMD": ("0000002488", "Advanced Micro Devices, Inc.", "Semiconductors & AI", "NASDAQ"),
    "AVGO": ("0001730168", "Broadcom Inc.", "Semiconductors & AI", "NASDAQ"),
    "QCOM": ("0000804328", "Qualcomm Incorporated", "Semiconductors & AI", "NASDAQ"),
    "INTC": ("0000050863", "Intel Corporation", "Semiconductors & AI", "NASDAQ"),
    # E-Commerce, Media & EV (3)
    "AMZN": ("0001018724", "Amazon.com, Inc.", "E-Commerce & Cloud", "NASDAQ"),
    "NFLX": ("0001065280", "Netflix, Inc.", "Media & Entertainment", "NASDAQ"),
    "TSLA": ("0001318605", "Tesla, Inc.", "Automotive & EV", "NASDAQ"),
    # Banking (3)
    "JPM": ("0000019617", "JPMorgan Chase & Co.", "Banking", "NYSE"),
    "BAC": ("0000070858", "Bank of America Corporation", "Banking", "NYSE"),
    "GS": ("0000886982", "The Goldman Sachs Group, Inc.", "Banking", "NYSE"),
    # Financial Services (3)
    "V": ("0001403161", "Visa Inc.", "Financial Services", "NYSE"),
    "MA": ("0001141391", "Mastercard Incorporated", "Financial Services", "NYSE"),
    "AXP": ("0000004962", "American Express Company", "Financial Services", "NYSE"),
    # Healthcare (3)
    "JNJ": ("0000200406", "Johnson & Johnson", "Healthcare", "NYSE"),
    "LLY": ("0000059478", "Eli Lilly and Company", "Healthcare", "NYSE"),
    "PFE": ("0000078003", "Pfizer Inc.", "Healthcare", "NYSE"),
    # Consumer Retail & Goods (5)
    "WMT": ("0000104169", "Walmart Inc.", "Consumer Retail", "NYSE"),
    "COST": ("0000909832", "Costco Wholesale Corporation", "Consumer Retail", "NASDAQ"),
    "PG": ("0000080424", "The Procter & Gamble Company", "Consumer Goods", "NYSE"),
    "KO": ("0000021344", "The Coca-Cola Company", "Consumer Goods", "NYSE"),
    "PEP": ("0000077476", "PepsiCo, Inc.", "Consumer Goods", "NASDAQ"),
    # Energy & Mining (1)
    "XOM": ("0000034088", "Exxon Mobil Corporation", "Energy & Mining", "NYSE"),
}

# Prioritized US-GAAP XBRL tags per standardized metric
XBRL_METRIC_MAP: dict[str, list[str]] = {
    "revenue": [
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "RevenuesNetOfInterestExpense",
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

_TEMP_EQUITY_TAGS = (
    "TemporaryEquityCarryingAmountIncludingPortionAttributableToNoncontrollingInterests",
    "TemporaryEquityCarryingAmountAttributableToParent",
    "RedeemableNoncontrollingInterestEquityCarryingAmount",
    "RedeemableNoncontrollingInterestEquityCommonCarryingAmount",
)

FLOW_METRICS = {"revenue", "net_income", "operating_income"}

_DYNAMIC_TICKER_CACHE: dict[str, tuple[str, str]] | None = None


def resolve_sec_ticker(
    ticker: str,
    user_agent: str | None = None,
) -> tuple[str, str, str, str]:
    """Resolve ticker -> (10-digit CIK, company_name, sector, exchange).

    Uses built-in 30-stock map first; falls back to live SEC EDGAR `company_tickers.json`
    so any of ~10,000 US public companies can be ingested dynamically.
    """
    global _DYNAMIC_TICKER_CACHE
    symbol = ticker.upper().strip()
    if symbol in TICKER_TO_CIK:
        return TICKER_TO_CIK[symbol]

    if _DYNAMIC_TICKER_CACHE is None:
        url = "https://www.sec.gov/files/company_tickers.json"
        headers = {"User-Agent": user_agent or settings.sec_user_agent}
        with httpx.Client(timeout=20.0) as client:
            resp = client.get(url, headers=headers)
            resp.raise_for_status()
            raw = resp.json()
        _DYNAMIC_TICKER_CACHE = {
            str(item["ticker"]).upper(): (
                str(item["cik_str"]).zfill(10),
                str(item["title"]),
            )
            for item in raw.values()
            if item.get("ticker") and item.get("cik_str") is not None
        }

    found = _DYNAMIC_TICKER_CACHE.get(symbol)
    if not found:
        raise ValueError(
            f"Ticker '{symbol}' not found in SEC EDGAR. Built-in 30 tickers: {sorted(TICKER_TO_CIK)}"
        )
    cik, title = found
    return (cik, title, "US Equities", "US")


def get_sec_company_profile(
    ticker: str,
    user_agent: str | None = None,
) -> CompanyProfile:
    """Return Star Schema CompanyProfile metadata for a built-in or dynamic SEC ticker."""
    symbol = ticker.upper().strip()
    _cik, company_name, sector, exchange = resolve_sec_ticker(symbol, user_agent=user_agent)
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


def _pick_best_entry(
    us_gaap: dict,
    tags: list[str] | tuple[str, ...],
    target_years: set[int],
    is_flow: bool = False,
    preferred_end_by_fy: dict[int, str] | None = None,
) -> dict[int, dict]:
    """Select the best 10-K FY entry per fiscal year across prioritized US-GAAP XBRL tags."""
    best_per_fy: dict[int, tuple[tuple[int, str, int, str], dict]] = {}
    for tag_idx, tag in enumerate(tags):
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
            # Prefer exact same balance-sheet date as Assets when aligning balance-sheet items
            date_match = (
                1
                if (preferred_end_by_fy and preferred_end_by_fy.get(fy_int) == end_str)
                else 0
            )
            sort_key = (date_match, end_str, -tag_idx, filed_str)
            prev = best_per_fy.get(fy_int)
            if prev is None or sort_key > prev[0]:
                best_per_fy[fy_int] = (sort_key, entry)

    return {fy_int: entry for fy_int, (_k, entry) in best_per_fy.items()}


def parse_sec_companyfacts(
    payload: dict,
    ticker: str,
    company_name: str,
    years: list[int] | None = None,
) -> list[FinancialMetric]:
    """Parse SEC XBRL companyfacts JSON with aligned balance-sheet dates & GAAP reconciliation."""
    symbol = ticker.upper()
    us_gaap = payload.get("facts", {}).get("us-gaap", {})
    target_years = set(years) if years else {2022, 2023, 2024, 2025}
    metrics_by_key: dict[tuple[int, str], FinancialMetric] = {}

    # 1. Resolve Assets first so Liabilities & Equity lock to the exact same balance-sheet `end` date
    assets_entries = _pick_best_entry(us_gaap, XBRL_METRIC_MAP["total_assets"], target_years)
    assets_end_by_fy = {
        fy: str(entry.get("end") or "") for fy, entry in assets_entries.items()
    }

    selected: dict[str, dict[int, dict]] = {"total_assets": assets_entries}
    for std_name, xbrl_tags in XBRL_METRIC_MAP.items():
        if std_name == "total_assets":
            continue
        is_flow = std_name in FLOW_METRICS
        pref_ends = None if is_flow else assets_end_by_fy
        selected[std_name] = _pick_best_entry(
            us_gaap,
            xbrl_tags,
            target_years,
            is_flow=is_flow,
            preferred_end_by_fy=pref_ends,
        )

    # Helper tags for GAAP balance-sheet completeness (missing Liabilities subtotal or temporary equity)
    liab_curr = _pick_best_entry(
        us_gaap, ["LiabilitiesCurrent"], target_years, preferred_end_by_fy=assets_end_by_fy
    )
    liab_noncurr = _pick_best_entry(
        us_gaap, ["LiabilitiesNoncurrent"], target_years, preferred_end_by_fy=assets_end_by_fy
    )
    temp_eq = _pick_best_entry(
        us_gaap, _TEMP_EQUITY_TAGS, target_years, preferred_end_by_fy=assets_end_by_fy
    )

    for fy_int in sorted(target_years):
        a_entry = selected["total_assets"].get(fy_int)
        l_entry = selected["total_liabilities"].get(fy_int)
        e_entry = selected["stockholders_equity"].get(fy_int)

        # Reconstruct total_liabilities if SEC filing omitted subtotal but gave Current + Noncurrent
        if a_entry and not l_entry:
            lc = liab_curr.get(fy_int)
            lnc = liab_noncurr.get(fy_int)
            if lc and lnc and lc.get("end") == a_entry.get("end") and lnc.get("end") == a_entry.get("end"):
                l_entry = {
                    "val": float(lc["val"]) + float(lnc["val"]),
                    "end": a_entry.get("end"),
                    "accn": a_entry.get("accn", "edgar"),
                }
                selected["total_liabilities"][fy_int] = l_entry
            elif e_entry and e_entry.get("end") == a_entry.get("end"):
                te_val = (
                    float(temp_eq[fy_int]["val"])
                    if fy_int in temp_eq and temp_eq[fy_int].get("end") == a_entry.get("end")
                    else 0.0
                )
                derived_liab = float(a_entry["val"]) - float(e_entry["val"]) - te_val
                if derived_liab > 0:
                    l_entry = {
                        "val": derived_liab,
                        "end": a_entry.get("end"),
                        "accn": a_entry.get("accn", "edgar"),
                    }
                    selected["total_liabilities"][fy_int] = l_entry

        # Reconcile US-GAAP mezzanine / temporary equity when Assets = Liabilities + TempEq + Equity
        if a_entry and l_entry and e_entry:
            a_val = float(a_entry["val"])
            l_val = float(l_entry["val"])
            e_val = float(e_entry["val"])
            tol = max(0.5, abs(a_val) * 0.01)
            if abs(a_val - (l_val + e_val)) > tol and fy_int in temp_eq:
                te_entry = temp_eq[fy_int]
                if te_entry.get("end") == a_entry.get("end"):
                    adjusted_e = e_val + float(te_entry["val"])
                    if abs(a_val - (l_val + adjusted_e)) <= tol:
                        selected["stockholders_equity"][fy_int] = {
                            **e_entry,
                            "val": adjusted_e,
                        }

    for std_name, fy_map in selected.items():
        for fy_int, best_entry in fy_map.items():
            metrics_by_key[(fy_int, std_name)] = FinancialMetric(
                company=symbol,
                company_name=company_name,
                fiscal_year=fy_int,
                fiscal_period="FY",
                metric_name=std_name,
                value=float(best_entry["val"]),
                unit="USD",
                source_doc=f"SEC_10K_{symbol}_FY{fy_int}_{best_entry.get('accn', 'edgar')}",
                source_page=None,
            )

    return list(metrics_by_key.values())


def fetch_sec_financial_metrics(
    ticker: str,
    years: list[int] | None = None,
    user_agent: str | None = None,
) -> list[FinancialMetric]:
    """Fetch verified annual (10-K) financial metrics directly from SEC EDGAR public JSON API."""
    symbol = ticker.upper().strip()
    cik, company_name, _sector, _exchange = resolve_sec_ticker(symbol, user_agent=user_agent)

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
