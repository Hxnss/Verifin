"""Multi-sector IDX Blue-Chip dataset (8 companies, 5 sectors, FY2022-FY2024) for local analytics."""

from __future__ import annotations

from verifin.schemas import CompanyProfile, FinancialMetric, NarrativeChunk


def get_sample_companies() -> list[CompanyProfile]:
    """8 major IDX blue-chip companies across 5 diverse sectors."""
    return [
        CompanyProfile(
            company="BBCA",
            company_name="PT Bank Central Asia Tbk",
            sector="Banking",
            exchange="IDX",
            currency="IDR",
        ),
        CompanyProfile(
            company="BBRI",
            company_name="PT Bank Rakyat Indonesia (Persero) Tbk",
            sector="Banking",
            exchange="IDX",
            currency="IDR",
        ),
        CompanyProfile(
            company="BMRI",
            company_name="PT Bank Mandiri (Persero) Tbk",
            sector="Banking",
            exchange="IDX",
            currency="IDR",
        ),
        CompanyProfile(
            company="BBNI",
            company_name="PT Bank Negara Indonesia (Persero) Tbk",
            sector="Banking",
            exchange="IDX",
            currency="IDR",
        ),
        CompanyProfile(
            company="TLKM",
            company_name="PT Telkom Indonesia (Persero) Tbk",
            sector="Telecommunications",
            exchange="IDX",
            currency="IDR",
        ),
        CompanyProfile(
            company="ASII",
            company_name="PT Astra International Tbk",
            sector="Automotive & Industrial",
            exchange="IDX",
            currency="IDR",
        ),
        CompanyProfile(
            company="ICBP",
            company_name="PT Indofood CBP Sukses Makmur Tbk",
            sector="Consumer Goods",
            exchange="IDX",
            currency="IDR",
        ),
        CompanyProfile(
            company="ADRO",
            company_name="PT Alamtri Resources Indonesia Tbk",
            sector="Energy & Mining",
            exchange="IDX",
            currency="IDR",
        ),
    ]


# Structured multi-year public annual report figures (in IDR Trillion)
# Every balance sheet satisfies Assets = Liabilities + Equity for accounting quality gates.
_RAW_ANNUAL_DATA: list[dict] = [
    # --- BANKING (Big 4 IDX Banks) ---
    {
        "company": "BBCA",
        "company_name": "PT Bank Central Asia Tbk",
        "year": 2022,
        "page": 40,
        "revenue": 87.5,
        "operating_income": 50.5,
        "net_income": 40.7,
        "total_assets": 1314.7,
        "total_liabilities": 1093.5,
        "stockholders_equity": 221.2,
    },
    {
        "company": "BBCA",
        "company_name": "PT Bank Central Asia Tbk",
        "year": 2023,
        "page": 42,
        "revenue": 99.9,
        "operating_income": 60.2,
        "net_income": 48.6,
        "total_assets": 1408.1,
        "total_liabilities": 1165.6,
        "stockholders_equity": 242.5,
    },
    {
        "company": "BBCA",
        "company_name": "PT Bank Central Asia Tbk",
        "year": 2024,
        "page": 45,
        "revenue": 107.4,
        "operating_income": 68.1,
        "net_income": 54.8,
        "total_assets": 1449.3,
        "total_liabilities": 1186.5,
        "stockholders_equity": 262.8,
    },
    {
        "company": "BBRI",
        "company_name": "PT Bank Rakyat Indonesia (Persero) Tbk",
        "year": 2022,
        "page": 48,
        "revenue": 165.2,
        "operating_income": 64.6,
        "net_income": 51.4,
        "total_assets": 1865.6,
        "total_liabilities": 1562.2,
        "stockholders_equity": 303.4,
    },
    {
        "company": "BBRI",
        "company_name": "PT Bank Rakyat Indonesia (Persero) Tbk",
        "year": 2023,
        "page": 51,
        "revenue": 178.9,
        "operating_income": 76.4,
        "net_income": 60.4,
        "total_assets": 1965.0,
        "total_liabilities": 1648.5,
        "stockholders_equity": 316.5,
    },
    {
        "company": "BBRI",
        "company_name": "PT Bank Rakyat Indonesia (Persero) Tbk",
        "year": 2024,
        "page": 54,
        "revenue": 191.2,
        "operating_income": 77.2,
        "net_income": 60.6,
        "total_assets": 1992.9,
        "total_liabilities": 1669.7,
        "stockholders_equity": 323.2,
    },
    {
        "company": "BMRI",
        "company_name": "PT Bank Mandiri (Persero) Tbk",
        "year": 2022,
        "page": 44,
        "revenue": 125.6,
        "operating_income": 56.4,
        "net_income": 41.2,
        "total_assets": 1992.5,
        "total_liabilities": 1740.3,
        "stockholders_equity": 252.2,
    },
    {
        "company": "BMRI",
        "company_name": "PT Bank Mandiri (Persero) Tbk",
        "year": 2023,
        "page": 47,
        "revenue": 139.2,
        "operating_income": 74.1,
        "net_income": 55.1,
        "total_assets": 2174.2,
        "total_liabilities": 1886.7,
        "stockholders_equity": 287.5,
    },
    {
        "company": "BMRI",
        "company_name": "PT Bank Mandiri (Persero) Tbk",
        "year": 2024,
        "page": 50,
        "revenue": 148.9,
        "operating_income": 75.8,
        "net_income": 55.8,
        "total_assets": 2427.2,
        "total_liabilities": 2113.7,
        "stockholders_equity": 313.5,
    },
    {
        "company": "BBNI",
        "company_name": "PT Bank Negara Indonesia (Persero) Tbk",
        "year": 2022,
        "page": 38,
        "revenue": 61.4,
        "operating_income": 22.7,
        "net_income": 18.3,
        "total_assets": 1029.8,
        "total_liabilities": 889.6,
        "stockholders_equity": 140.2,
    },
    {
        "company": "BBNI",
        "company_name": "PT Bank Negara Indonesia (Persero) Tbk",
        "year": 2023,
        "page": 41,
        "revenue": 62.7,
        "operating_income": 25.6,
        "net_income": 20.9,
        "total_assets": 1086.7,
        "total_liabilities": 931.9,
        "stockholders_equity": 154.8,
    },
    {
        "company": "BBNI",
        "company_name": "PT Bank Negara Indonesia (Persero) Tbk",
        "year": 2024,
        "page": 43,
        "revenue": 64.5,
        "operating_income": 26.5,
        "net_income": 21.5,
        "total_assets": 1129.8,
        "total_liabilities": 962.6,
        "stockholders_equity": 167.2,
    },
    # --- TELECOMMUNICATIONS ---
    {
        "company": "TLKM",
        "company_name": "PT Telkom Indonesia (Persero) Tbk",
        "year": 2022,
        "page": 56,
        "revenue": 147.3,
        "operating_income": 39.6,
        "net_income": 20.8,
        "total_assets": 275.2,
        "total_liabilities": 125.9,
        "stockholders_equity": 149.3,
    },
    {
        "company": "TLKM",
        "company_name": "PT Telkom Indonesia (Persero) Tbk",
        "year": 2023,
        "page": 59,
        "revenue": 149.2,
        "operating_income": 44.4,
        "net_income": 24.6,
        "total_assets": 287.0,
        "total_liabilities": 130.4,
        "stockholders_equity": 156.6,
    },
    {
        "company": "TLKM",
        "company_name": "PT Telkom Indonesia (Persero) Tbk",
        "year": 2024,
        "page": 62,
        "revenue": 150.0,
        "operating_income": 43.0,
        "net_income": 23.6,
        "total_assets": 299.7,
        "total_liabilities": 137.2,
        "stockholders_equity": 162.5,
    },
    # --- AUTOMOTIVE & INDUSTRIAL CONGLOMERATE ---
    {
        "company": "ASII",
        "company_name": "PT Astra International Tbk",
        "year": 2022,
        "page": 48,
        "revenue": 301.4,
        "operating_income": 42.2,
        "net_income": 28.9,
        "total_assets": 413.3,
        "total_liabilities": 169.6,
        "stockholders_equity": 243.7,
    },
    {
        "company": "ASII",
        "company_name": "PT Astra International Tbk",
        "year": 2023,
        "page": 52,
        "revenue": 316.6,
        "operating_income": 44.3,
        "net_income": 33.8,
        "total_assets": 445.7,
        "total_liabilities": 195.3,
        "stockholders_equity": 250.4,
    },
    {
        "company": "ASII",
        "company_name": "PT Astra International Tbk",
        "year": 2024,
        "page": 55,
        "revenue": 330.9,
        "operating_income": 42.4,
        "net_income": 34.1,
        "total_assets": 471.3,
        "total_liabilities": 199.4,
        "stockholders_equity": 271.9,
    },
    # --- CONSUMER GOODS (FMCG) ---
    {
        "company": "ICBP",
        "company_name": "PT Indofood CBP Sukses Makmur Tbk",
        "year": 2022,
        "page": 34,
        "revenue": 64.8,
        "operating_income": 13.4,
        "net_income": 4.6,
        "total_assets": 115.3,
        "total_liabilities": 57.8,
        "stockholders_equity": 57.5,
    },
    {
        "company": "ICBP",
        "company_name": "PT Indofood CBP Sukses Makmur Tbk",
        "year": 2023,
        "page": 36,
        "revenue": 67.9,
        "operating_income": 14.4,
        "net_income": 7.0,
        "total_assets": 119.3,
        "total_liabilities": 57.2,
        "stockholders_equity": 62.1,
    },
    {
        "company": "ICBP",
        "company_name": "PT Indofood CBP Sukses Makmur Tbk",
        "year": 2024,
        "page": 39,
        "revenue": 72.6,
        "operating_income": 16.2,
        "net_income": 7.1,
        "total_assets": 126.0,
        "total_liabilities": 59.0,
        "stockholders_equity": 67.0,
    },
    # --- ENERGY & GREEN TRANSITION ---
    {
        "company": "ADRO",
        "company_name": "PT Alamtri Resources Indonesia Tbk",
        "year": 2022,
        "page": 60,
        "revenue": 125.5,
        "operating_income": 69.8,
        "net_income": 38.6,
        "total_assets": 167.4,
        "total_liabilities": 66.2,
        "stockholders_equity": 101.2,
    },
    {
        "company": "ADRO",
        "company_name": "PT Alamtri Resources Indonesia Tbk",
        "year": 2023,
        "page": 63,
        "revenue": 100.5,
        "operating_income": 38.2,
        "net_income": 25.3,
        "total_assets": 161.5,
        "total_liabilities": 47.4,
        "stockholders_equity": 114.1,
    },
    {
        "company": "ADRO",
        "company_name": "PT Alamtri Resources Indonesia Tbk",
        "year": 2024,
        "page": 66,
        "revenue": 83.2,
        "operating_income": 31.4,
        "net_income": 21.8,
        "total_assets": 152.0,
        "total_liabilities": 38.5,
        "stockholders_equity": 113.5,
    },
]

_METRIC_KEYS = (
    "revenue",
    "operating_income",
    "net_income",
    "total_assets",
    "total_liabilities",
    "stockholders_equity",
)


def get_sample_metrics() -> list[FinancialMetric]:
    """Return 144 verified financial metrics (8 IDX blue-chips x 3 years x 6 metrics)."""
    metrics: list[FinancialMetric] = []
    for row in _RAW_ANNUAL_DATA:
        source_doc = f"{row['company']}_Annual_Report_{row['year']}.pdf"
        for key in _METRIC_KEYS:
            metrics.append(
                FinancialMetric(
                    company=row["company"],
                    company_name=row["company_name"],
                    fiscal_year=row["year"],
                    fiscal_period="FY",
                    metric_name=key,
                    value=float(row[key]),
                    unit="IDR_TRILLION",
                    source_doc=source_doc,
                    source_page=int(row["page"]),
                )
            )
    return metrics


def get_sample_narratives() -> list[NarrativeChunk]:
    """Return 16 metadata-rich narrative chunks across all 8 IDX blue-chip companies."""
    return [
        # --- BBCA ---
        NarrativeChunk(
            chunk_id="bbca-2024-strategy-1",
            company="BBCA",
            fiscal_year=2024,
            section="strategy_and_digital",
            page_number=18,
            source_doc="BBCA_Annual_Report_2024.pdf",
            text=(
                "In 2024, BBCA strengthened its transaction banking ecosystem through myBCA and "
                "BCA mobile, driving CASA ratio above 81% and maintaining low cost of funds. "
                "Management prioritized cloud infrastructure resilience, AI-assisted fraud "
                "monitoring, and disciplined corporate and SME credit expansion."
            ),
        ),
        NarrativeChunk(
            chunk_id="bbca-2024-risk-1",
            company="BBCA",
            fiscal_year=2024,
            section="risk_factors",
            page_number=89,
            source_doc="BBCA_Annual_Report_2024.pdf",
            text=(
                "Key risk factors identified by BBCA in 2024 include macroeconomic interest rate "
                "volatility, cybersecurity threats targeting digital payment channels, and "
                "potential asset quality pressure in export-oriented corporate segments."
            ),
        ),
        # --- BBRI ---
        NarrativeChunk(
            chunk_id="bbri-2024-strategy-1",
            company="BBRI",
            fiscal_year=2024,
            section="strategy_and_digital",
            page_number=24,
            source_doc="BBRI_Annual_Report_2024.pdf",
            text=(
                "BBRI focused on micro and ultra-micro (UMi) empowerment through Holding Ultra "
                "Mikro (BRI, Pegadaian, PNM) and expanded BRImo super-app adoption as well as "
                "AgenBRILink nationwide to deepen financial inclusion across rural Indonesia."
            ),
        ),
        NarrativeChunk(
            chunk_id="bbri-2024-risk-1",
            company="BBRI",
            fiscal_year=2024,
            section="risk_factors",
            page_number=102,
            source_doc="BBRI_Annual_Report_2024.pdf",
            text=(
                "BBRI highlighted credit quality pressures in the micro-lending segment caused by "
                "post-restructuring normalization and rising cost of living, leading management "
                "to tighten underwriting standards and increase loan loss provisioning in 2024."
            ),
        ),
        # --- BMRI ---
        NarrativeChunk(
            chunk_id="bmri-2024-strategy-1",
            company="BMRI",
            fiscal_year=2024,
            section="strategy_and_digital",
            page_number=21,
            source_doc="BMRI_Annual_Report_2024.pdf",
            text=(
                "Bank Mandiri (BMRI) accelerated wholesale and retail ecosystem growth via "
                "Kopra by Mandiri for corporate cash management and Livin' by Mandiri super-app "
                "for retail banking, achieving industry-leading asset expansion to IDR 2,427T."
            ),
        ),
        NarrativeChunk(
            chunk_id="bmri-2024-risk-1",
            company="BMRI",
            fiscal_year=2024,
            section="risk_factors",
            page_number=94,
            source_doc="BMRI_Annual_Report_2024.pdf",
            text=(
                "BMRI identified tight domestic banking liquidity, elevated funding costs in "
                "time deposits, and geopolitical commodity price swings affecting corporate "
                "borrowers as its primary risk factors in 2024."
            ),
        ),
        # --- BBNI ---
        NarrativeChunk(
            chunk_id="bbni-2024-strategy-1",
            company="BBNI",
            fiscal_year=2024,
            section="strategy_and_digital",
            page_number=19,
            source_doc="BBNI_Annual_Report_2024.pdf",
            text=(
                "BBNI launched the wondr by BNI mobile banking platform in 2024 and refocused "
                "loan origination toward blue-chip corporate clients and international trade "
                "finance corridors across Singapore, Tokyo, London, and New York."
            ),
        ),
        NarrativeChunk(
            chunk_id="bbni-2024-risk-1",
            company="BBNI",
            fiscal_year=2024,
            section="risk_factors",
            page_number=84,
            source_doc="BBNI_Annual_Report_2024.pdf",
            text=(
                "BBNI noted net interest margin (NIM) compression due to high benchmark rates "
                "and intense competition for low-cost CASA deposits as key earnings headwinds."
            ),
        ),
        # --- TLKM ---
        NarrativeChunk(
            chunk_id="tlkm-2024-strategy-1",
            company="TLKM",
            fiscal_year=2024,
            section="strategy_and_digital",
            page_number=28,
            source_doc="TLKM_Annual_Report_2024.pdf",
            text=(
                "Telkom Indonesia (TLKM) executed its Five Bold Moves strategy centered on "
                "Fixed-Mobile Convergence (FMC) integrating IndiHome into Telkomsel, while "
                "scaling hyperscale AI-ready data centers (NeutraDC) and B2B cloud services."
            ),
        ),
        NarrativeChunk(
            chunk_id="tlkm-2024-risk-1",
            company="TLKM",
            fiscal_year=2024,
            section="risk_factors",
            page_number=110,
            source_doc="TLKM_Annual_Report_2024.pdf",
            text=(
                "TLKM cited intense mobile data ARPU competition, legacy voice and SMS revenue "
                "decline, and high capital expenditure requirements for 5G and data center "
                "buildouts as its primary operational risks in 2024."
            ),
        ),
        # --- ASII ---
        NarrativeChunk(
            chunk_id="asii-2024-strategy-1",
            company="ASII",
            fiscal_year=2024,
            section="strategy_and_digital",
            page_number=26,
            source_doc="ASII_Annual_Report_2024.pdf",
            text=(
                "Astra International (ASII) maintained over 55% domestic four-wheeler market "
                "share, expanded hybrid and battery electric vehicle (EV) lineups, and "
                "diversified into healthcare, renewable energy, and digital financial services "
                "via Bank Saqu and Astra Financial."
            ),
        ),
        NarrativeChunk(
            chunk_id="asii-2024-risk-1",
            company="ASII",
            fiscal_year=2024,
            section="risk_factors",
            page_number=98,
            source_doc="ASII_Annual_Report_2024.pdf",
            text=(
                "ASII highlighted softening domestic passenger car sales volume, intensifying "
                "competition from Chinese EV entrants, and lower thermal coal prices impacting "
                "United Tractors heavy-equipment margins."
            ),
        ),
        # --- ICBP ---
        NarrativeChunk(
            chunk_id="icbp-2024-strategy-1",
            company="ICBP",
            fiscal_year=2024,
            section="strategy_and_digital",
            page_number=17,
            source_doc="ICBP_Annual_Report_2024.pdf",
            text=(
                "Indofood CBP (ICBP) expanded Pinehill international instant noodle distribution "
                "across the Middle East, Africa, and Southeastern Europe while sustaining "
                "strong domestic brand equity across Indomie, dairy, and snack categories."
            ),
        ),
        NarrativeChunk(
            chunk_id="icbp-2024-risk-1",
            company="ICBP",
            fiscal_year=2024,
            section="risk_factors",
            page_number=76,
            source_doc="ICBP_Annual_Report_2024.pdf",
            text=(
                "ICBP flagged foreign exchange volatility affecting USD-denominated global "
                "bonds and imported wheat/CPO raw material price fluctuations as primary "
                "margin and net-income risks in 2024."
            ),
        ),
        # --- ADRO ---
        NarrativeChunk(
            chunk_id="adro-2024-strategy-1",
            company="ADRO",
            fiscal_year=2024,
            section="strategy_and_esg",
            page_number=31,
            source_doc="ADRO_Annual_Report_2024.pdf",
            text=(
                "Alamtri Resources (ADRO, formerly Adaro Energy) accelerated its green "
                "transformation by spinning off thermal coal assets (Adaro Andalan Indonesia) "
                "and investing aggressively in metallurgical coal, aluminum smelting in North "
                "Kalimantan, and hydropower renewable energy projects."
            ),
        ),
        NarrativeChunk(
            chunk_id="adro-2024-risk-1",
            company="ADRO",
            fiscal_year=2024,
            section="risk_factors",
            page_number=115,
            source_doc="ADRO_Annual_Report_2024.pdf",
            text=(
                "ADRO highlighted global coal benchmark price normalization from 2022 highs, "
                "execution and capex risks on green aluminum and hydro infrastructure, and "
                "evolving global ESG carbon regulations as key risk factors."
            ),
        ),
    ]
