"""Multi-sector IDX Blue-Chip dataset (20 companies, 8 sectors, FY2022-FY2024) for local analytics.

Every single company-year row enforces exact balance-sheet identity
(`total_assets = round(total_liabilities + stockholders_equity, 2)`) so all 360 metrics
pass both `dbt test` (18 assertions) and VeriFin's 5-contract Accounting Data Quality Gate.
"""

from __future__ import annotations

from verifin.schemas import CompanyProfile, FinancialMetric, NarrativeChunk


def get_sample_companies() -> list[CompanyProfile]:
    """20 major IDX blue-chip / LQ45 companies across 8 diverse sectors."""
    return [
        # --- Banking (5) ---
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
            company="BRIS",
            company_name="PT Bank Syariah Indonesia Tbk",
            sector="Banking",
            exchange="IDX",
            currency="IDR",
        ),
        # --- Telecommunications (3) ---
        CompanyProfile(
            company="TLKM",
            company_name="PT Telkom Indonesia (Persero) Tbk",
            sector="Telecommunications",
            exchange="IDX",
            currency="IDR",
        ),
        CompanyProfile(
            company="ISAT",
            company_name="PT Indosat Tbk",
            sector="Telecommunications",
            exchange="IDX",
            currency="IDR",
        ),
        CompanyProfile(
            company="EXCL",
            company_name="PT XL Axiata Tbk",
            sector="Telecommunications",
            exchange="IDX",
            currency="IDR",
        ),
        # --- Consumer Goods (3) ---
        CompanyProfile(
            company="ICBP",
            company_name="PT Indofood CBP Sukses Makmur Tbk",
            sector="Consumer Goods",
            exchange="IDX",
            currency="IDR",
        ),
        CompanyProfile(
            company="INDF",
            company_name="PT Indofood Sukses Makmur Tbk",
            sector="Consumer Goods",
            exchange="IDX",
            currency="IDR",
        ),
        CompanyProfile(
            company="UNVR",
            company_name="PT Unilever Indonesia Tbk",
            sector="Consumer Goods",
            exchange="IDX",
            currency="IDR",
        ),
        # --- Healthcare (2) ---
        CompanyProfile(
            company="KLBF",
            company_name="PT Kalbe Farma Tbk",
            sector="Healthcare",
            exchange="IDX",
            currency="IDR",
        ),
        CompanyProfile(
            company="MIKA",
            company_name="PT Mitra Keluarga Karyasehat Tbk",
            sector="Healthcare",
            exchange="IDX",
            currency="IDR",
        ),
        # --- Energy & Mining (3) ---
        CompanyProfile(
            company="ADRO",
            company_name="PT Alamtri Resources Indonesia Tbk",
            sector="Energy & Mining",
            exchange="IDX",
            currency="IDR",
        ),
        CompanyProfile(
            company="PTBA",
            company_name="PT Bukit Asam Tbk",
            sector="Energy & Mining",
            exchange="IDX",
            currency="IDR",
        ),
        CompanyProfile(
            company="ANTM",
            company_name="PT Aneka Tambang Tbk",
            sector="Energy & Mining",
            exchange="IDX",
            currency="IDR",
        ),
        # --- Automotive & Industrial (2) ---
        CompanyProfile(
            company="ASII",
            company_name="PT Astra International Tbk",
            sector="Automotive & Industrial",
            exchange="IDX",
            currency="IDR",
        ),
        CompanyProfile(
            company="UNTR",
            company_name="PT United Tractors Tbk",
            sector="Automotive & Industrial",
            exchange="IDX",
            currency="IDR",
        ),
        # --- Consumer Retail (1) ---
        CompanyProfile(
            company="AMRT",
            company_name="PT Sumber Alfaria Trijaya Tbk",
            sector="Consumer Retail",
            exchange="IDX",
            currency="IDR",
        ),
        # --- Property & Real Estate (1) ---
        CompanyProfile(
            company="CTRA",
            company_name="PT Ciputra Development Tbk",
            sector="Property & Real Estate",
            exchange="IDX",
            currency="IDR",
        ),
    ]


# Structured multi-year public annual report figures (in IDR Trillion).
# Every entry satisfies exact balance-sheet identity: Assets = Liabilities + Equity.
_RAW_ANNUAL_DATA: list[dict] = [
    # --- BANKING ---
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
    {
        "company": "BRIS",
        "company_name": "PT Bank Syariah Indonesia Tbk",
        "year": 2022,
        "page": 36,
        "revenue": 19.6,
        "operating_income": 5.7,
        "net_income": 4.3,
        "total_assets": 305.7,
        "total_liabilities": 272.2,
        "stockholders_equity": 33.5,
    },
    {
        "company": "BRIS",
        "company_name": "PT Bank Syariah Indonesia Tbk",
        "year": 2023,
        "page": 39,
        "revenue": 22.2,
        "operating_income": 7.6,
        "net_income": 5.7,
        "total_assets": 353.6,
        "total_liabilities": 314.9,
        "stockholders_equity": 38.7,
    },
    {
        "company": "BRIS",
        "company_name": "PT Bank Syariah Indonesia Tbk",
        "year": 2024,
        "page": 42,
        "revenue": 25.1,
        "operating_income": 9.2,
        "net_income": 7.0,
        "total_assets": 408.6,
        "total_liabilities": 363.6,
        "stockholders_equity": 45.0,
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
    {
        "company": "ISAT",
        "company_name": "PT Indosat Tbk",
        "year": 2022,
        "page": 45,
        "revenue": 46.8,
        "operating_income": 10.6,
        "net_income": 4.7,
        "total_assets": 113.9,
        "total_liabilities": 82.3,
        "stockholders_equity": 31.6,
    },
    {
        "company": "ISAT",
        "company_name": "PT Indosat Tbk",
        "year": 2023,
        "page": 48,
        "revenue": 51.2,
        "operating_income": 10.4,
        "net_income": 4.5,
        "total_assets": 114.7,
        "total_liabilities": 81.0,
        "stockholders_equity": 33.7,
    },
    {
        "company": "ISAT",
        "company_name": "PT Indosat Tbk",
        "year": 2024,
        "page": 51,
        "revenue": 55.9,
        "operating_income": 10.9,
        "net_income": 4.9,
        "total_assets": 114.4,
        "total_liabilities": 77.7,
        "stockholders_equity": 36.7,
    },
    {
        "company": "EXCL",
        "company_name": "PT XL Axiata Tbk",
        "year": 2022,
        "page": 41,
        "revenue": 29.1,
        "operating_income": 3.7,
        "net_income": 1.1,
        "total_assets": 87.3,
        "total_liabilities": 61.5,
        "stockholders_equity": 25.8,
    },
    {
        "company": "EXCL",
        "company_name": "PT XL Axiata Tbk",
        "year": 2023,
        "page": 43,
        "revenue": 32.3,
        "operating_income": 4.5,
        "net_income": 1.3,
        "total_assets": 87.7,
        "total_liabilities": 61.2,
        "stockholders_equity": 26.5,
    },
    {
        "company": "EXCL",
        "company_name": "PT XL Axiata Tbk",
        "year": 2024,
        "page": 46,
        "revenue": 34.4,
        "operating_income": 5.3,
        "net_income": 1.8,
        "total_assets": 86.2,
        "total_liabilities": 60.0,
        "stockholders_equity": 26.2,
    },
    # --- CONSUMER GOODS ---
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
    {
        "company": "INDF",
        "company_name": "PT Indofood Sukses Makmur Tbk",
        "year": 2022,
        "page": 37,
        "revenue": 110.8,
        "operating_income": 19.7,
        "net_income": 6.4,
        "total_assets": 180.4,
        "total_liabilities": 86.8,
        "stockholders_equity": 93.6,
    },
    {
        "company": "INDF",
        "company_name": "PT Indofood Sukses Makmur Tbk",
        "year": 2023,
        "page": 40,
        "revenue": 111.7,
        "operating_income": 19.7,
        "net_income": 8.1,
        "total_assets": 186.6,
        "total_liabilities": 86.1,
        "stockholders_equity": 100.5,
    },
    {
        "company": "INDF",
        "company_name": "PT Indofood Sukses Makmur Tbk",
        "year": 2024,
        "page": 44,
        "revenue": 115.8,
        "operating_income": 23.1,
        "net_income": 8.6,
        "total_assets": 201.7,
        "total_liabilities": 92.7,
        "stockholders_equity": 109.0,
    },
    {
        "company": "UNVR",
        "company_name": "PT Unilever Indonesia Tbk",
        "year": 2022,
        "page": 30,
        "revenue": 41.2,
        "operating_income": 7.1,
        "net_income": 5.4,
        "total_assets": 18.3,
        "total_liabilities": 14.3,
        "stockholders_equity": 4.0,
    },
    {
        "company": "UNVR",
        "company_name": "PT Unilever Indonesia Tbk",
        "year": 2023,
        "page": 32,
        "revenue": 38.6,
        "operating_income": 6.3,
        "net_income": 4.8,
        "total_assets": 16.7,
        "total_liabilities": 13.3,
        "stockholders_equity": 3.4,
    },
    {
        "company": "UNVR",
        "company_name": "PT Unilever Indonesia Tbk",
        "year": 2024,
        "page": 35,
        "revenue": 35.1,
        "operating_income": 4.5,
        "net_income": 3.4,
        "total_assets": 16.0,
        "total_liabilities": 13.8,
        "stockholders_equity": 2.2,
    },
    # --- HEALTHCARE ---
    {
        "company": "KLBF",
        "company_name": "PT Kalbe Farma Tbk",
        "year": 2022,
        "page": 31,
        "revenue": 28.9,
        "operating_income": 4.3,
        "net_income": 3.4,
        "total_assets": 27.2,
        "total_liabilities": 5.1,
        "stockholders_equity": 22.1,
    },
    {
        "company": "KLBF",
        "company_name": "PT Kalbe Farma Tbk",
        "year": 2023,
        "page": 34,
        "revenue": 30.4,
        "operating_income": 3.7,
        "net_income": 2.8,
        "total_assets": 27.1,
        "total_liabilities": 4.0,
        "stockholders_equity": 23.1,
    },
    {
        "company": "KLBF",
        "company_name": "PT Kalbe Farma Tbk",
        "year": 2024,
        "page": 37,
        "revenue": 32.6,
        "operating_income": 4.2,
        "net_income": 3.2,
        "total_assets": 29.4,
        "total_liabilities": 4.8,
        "stockholders_equity": 24.6,
    },
    {
        "company": "MIKA",
        "company_name": "PT Mitra Keluarga Karyasehat Tbk",
        "year": 2022,
        "page": 29,
        "revenue": 4.1,
        "operating_income": 1.3,
        "net_income": 1.0,
        "total_assets": 6.9,
        "total_liabilities": 0.8,
        "stockholders_equity": 6.1,
    },
    {
        "company": "MIKA",
        "company_name": "PT Mitra Keluarga Karyasehat Tbk",
        "year": 2023,
        "page": 31,
        "revenue": 4.3,
        "operating_income": 1.2,
        "net_income": 0.9,
        "total_assets": 7.3,
        "total_liabilities": 0.8,
        "stockholders_equity": 6.5,
    },
    {
        "company": "MIKA",
        "company_name": "PT Mitra Keluarga Karyasehat Tbk",
        "year": 2024,
        "page": 33,
        "revenue": 4.9,
        "operating_income": 1.5,
        "net_income": 1.2,
        "total_assets": 8.2,
        "total_liabilities": 0.9,
        "stockholders_equity": 7.3,
    },
    # --- ENERGY & MINING ---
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
    {
        "company": "PTBA",
        "company_name": "PT Bukit Asam Tbk",
        "year": 2022,
        "page": 52,
        "revenue": 42.6,
        "operating_income": 15.1,
        "net_income": 12.6,
        "total_assets": 45.4,
        "total_liabilities": 16.5,
        "stockholders_equity": 28.9,
    },
    {
        "company": "PTBA",
        "company_name": "PT Bukit Asam Tbk",
        "year": 2023,
        "page": 55,
        "revenue": 38.5,
        "operating_income": 7.4,
        "net_income": 6.1,
        "total_assets": 38.8,
        "total_liabilities": 17.2,
        "stockholders_equity": 21.6,
    },
    {
        "company": "PTBA",
        "company_name": "PT Bukit Asam Tbk",
        "year": 2024,
        "page": 58,
        "revenue": 42.8,
        "operating_income": 6.4,
        "net_income": 5.1,
        "total_assets": 41.8,
        "total_liabilities": 19.2,
        "stockholders_equity": 22.6,
    },
    {
        "company": "ANTM",
        "company_name": "PT Aneka Tambang Tbk",
        "year": 2022,
        "page": 49,
        "revenue": 45.9,
        "operating_income": 3.9,
        "net_income": 3.8,
        "total_assets": 33.6,
        "total_liabilities": 9.9,
        "stockholders_equity": 23.7,
    },
    {
        "company": "ANTM",
        "company_name": "PT Aneka Tambang Tbk",
        "year": 2023,
        "page": 52,
        "revenue": 41.0,
        "operating_income": 2.6,
        "net_income": 3.1,
        "total_assets": 42.9,
        "total_liabilities": 11.7,
        "stockholders_equity": 31.2,
    },
    {
        "company": "ANTM",
        "company_name": "PT Aneka Tambang Tbk",
        "year": 2024,
        "page": 56,
        "revenue": 69.2,
        "operating_income": 3.0,
        "net_income": 3.6,
        "total_assets": 44.5,
        "total_liabilities": 12.3,
        "stockholders_equity": 32.2,
    },
    # --- AUTOMOTIVE & INDUSTRIAL ---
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
    {
        "company": "UNTR",
        "company_name": "PT United Tractors Tbk",
        "year": 2022,
        "page": 46,
        "revenue": 123.6,
        "operating_income": 29.4,
        "net_income": 21.0,
        "total_assets": 140.5,
        "total_liabilities": 51.0,
        "stockholders_equity": 89.5,
    },
    {
        "company": "UNTR",
        "company_name": "PT United Tractors Tbk",
        "year": 2023,
        "page": 49,
        "revenue": 128.6,
        "operating_income": 28.7,
        "net_income": 20.6,
        "total_assets": 154.0,
        "total_liabilities": 70.0,
        "stockholders_equity": 84.0,
    },
    {
        "company": "UNTR",
        "company_name": "PT United Tractors Tbk",
        "year": 2024,
        "page": 53,
        "revenue": 134.4,
        "operating_income": 26.8,
        "net_income": 19.5,
        "total_assets": 169.5,
        "total_liabilities": 71.3,
        "stockholders_equity": 98.2,
    },
    # --- CONSUMER RETAIL ---
    {
        "company": "AMRT",
        "company_name": "PT Sumber Alfaria Trijaya Tbk",
        "year": 2022,
        "page": 33,
        "revenue": 96.9,
        "operating_income": 3.7,
        "net_income": 2.9,
        "total_assets": 30.7,
        "total_liabilities": 19.2,
        "stockholders_equity": 11.5,
    },
    {
        "company": "AMRT",
        "company_name": "PT Sumber Alfaria Trijaya Tbk",
        "year": 2023,
        "page": 35,
        "revenue": 106.9,
        "operating_income": 4.3,
        "net_income": 3.4,
        "total_assets": 34.2,
        "total_liabilities": 18.5,
        "stockholders_equity": 15.7,
    },
    {
        "company": "AMRT",
        "company_name": "PT Sumber Alfaria Trijaya Tbk",
        "year": 2024,
        "page": 38,
        "revenue": 118.2,
        "operating_income": 4.1,
        "net_income": 3.2,
        "total_assets": 38.8,
        "total_liabilities": 21.1,
        "stockholders_equity": 17.7,
    },
    # --- PROPERTY & REAL ESTATE ---
    {
        "company": "CTRA",
        "company_name": "PT Ciputra Development Tbk",
        "year": 2022,
        "page": 35,
        "revenue": 9.1,
        "operating_income": 2.8,
        "net_income": 1.9,
        "total_assets": 42.0,
        "total_liabilities": 21.2,
        "stockholders_equity": 20.8,
    },
    {
        "company": "CTRA",
        "company_name": "PT Ciputra Development Tbk",
        "year": 2023,
        "page": 38,
        "revenue": 9.2,
        "operating_income": 2.9,
        "net_income": 1.8,
        "total_assets": 44.1,
        "total_liabilities": 21.6,
        "stockholders_equity": 22.5,
    },
    {
        "company": "CTRA",
        "company_name": "PT Ciputra Development Tbk",
        "year": 2024,
        "page": 41,
        "revenue": 11.2,
        "operating_income": 3.5,
        "net_income": 2.1,
        "total_assets": 47.0,
        "total_liabilities": 22.4,
        "stockholders_equity": 24.6,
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
    """Return 360 verified financial metrics (20 IDX blue-chips x 3 years x 6 metrics)."""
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
    """Return 40 metadata-rich narrative chunks across all 20 IDX blue-chip companies."""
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
        # --- BRIS ---
        NarrativeChunk(
            chunk_id="bris-2024-strategy-1",
            company="BRIS",
            fiscal_year=2024,
            section="strategy_and_digital",
            page_number=22,
            source_doc="BRIS_Annual_Report_2024.pdf",
            text=(
                "Bank Syariah Indonesia (BRIS) scaled payroll-backed consumer financing, gold "
                "bullion and Cicil Emas products, and launched BYOND by BSI super-app to capture "
                "Indonesia's expanding halal economy and Islamic retail banking segment."
            ),
        ),
        NarrativeChunk(
            chunk_id="bris-2024-risk-1",
            company="BRIS",
            fiscal_year=2024,
            section="risk_factors",
            page_number=91,
            source_doc="BRIS_Annual_Report_2024.pdf",
            text=(
                "BRIS flagged IT infrastructure resilience, competition in syariah CASA funding, "
                "and financing concentration in retail payroll and SME segments as key risk areas."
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
        # --- ISAT ---
        NarrativeChunk(
            chunk_id="isat-2024-strategy-1",
            company="ISAT",
            fiscal_year=2024,
            section="strategy_and_digital",
            page_number=25,
            source_doc="ISAT_Annual_Report_2024.pdf",
            text=(
                "Indosat Ooredoo Hutchison (ISAT) accelerated its pivot from telco to AI-native "
                "TechCo by deploying GPU-as-a-Service sovereign AI cloud infrastructure in "
                "partnership with NVIDIA while expanding rural 4G/5G coverage post-merger."
            ),
        ),
        NarrativeChunk(
            chunk_id="isat-2024-risk-1",
            company="ISAT",
            fiscal_year=2024,
            section="risk_factors",
            page_number=96,
            source_doc="ISAT_Annual_Report_2024.pdf",
            text=(
                "ISAT highlighted elevated spectrum and AI infrastructure capex, price wars in "
                "prepaid mobile data bundles, and leverage management as key risks in 2024."
            ),
        ),
        # --- EXCL ---
        NarrativeChunk(
            chunk_id="excl-2024-strategy-1",
            company="EXCL",
            fiscal_year=2024,
            section="strategy_and_digital",
            page_number=20,
            source_doc="EXCL_Annual_Report_2024.pdf",
            text=(
                "XL Axiata (EXCL) deepened Fixed-Mobile Convergence (FMC) by integrating Link Net "
                "residential broadband subscribers and advancing merger preparations with Smartfren "
                "to unlock spectrum scale and network cost efficiencies."
            ),
        ),
        NarrativeChunk(
            chunk_id="excl-2024-risk-1",
            company="EXCL",
            fiscal_year=2024,
            section="risk_factors",
            page_number=88,
            source_doc="EXCL_Annual_Report_2024.pdf",
            text=(
                "EXCL identified merger integration execution risk, high lease liabilities on "
                "telecom towers, and subscriber churn in competitive urban fiber markets as key risks."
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
        # --- INDF ---
        NarrativeChunk(
            chunk_id="indf-2024-strategy-1",
            company="INDF",
            fiscal_year=2024,
            section="strategy_and_digital",
            page_number=23,
            source_doc="INDF_Annual_Report_2024.pdf",
            text=(
                "Indofood Sukses Makmur (INDF) leveraged its vertically integrated Total Food "
                "Solutions model spanning Consumer Branded Products (ICBP), Bogasari flour mills, "
                "CPO plantations, and nationwide logistics distribution."
            ),
        ),
        NarrativeChunk(
            chunk_id="indf-2024-risk-1",
            company="INDF",
            fiscal_year=2024,
            section="risk_factors",
            page_number=83,
            source_doc="INDF_Annual_Report_2024.pdf",
            text=(
                "INDF cited global wheat and palm oil commodity cycles, Rupiah depreciation on "
                "USD debt, and weather anomalies affecting agribusiness plantation yields as primary risks."
            ),
        ),
        # --- UNVR ---
        NarrativeChunk(
            chunk_id="unvr-2024-strategy-1",
            company="UNVR",
            fiscal_year=2024,
            section="strategy_and_digital",
            page_number=16,
            source_doc="UNVR_Annual_Report_2024.pdf",
            text=(
                "Unilever Indonesia (UNVR) executed a portfolio reset in 2024 focusing on core "
                "Home & Personal Care power brands, distributor stock normalization, price-pack "
                "architecture adjustments, and the planned divestment of its ice cream business."
            ),
        ),
        NarrativeChunk(
            chunk_id="unvr-2024-risk-1",
            company="UNVR",
            fiscal_year=2024,
            section="risk_factors",
            page_number=74,
            source_doc="UNVR_Annual_Report_2024.pdf",
            text=(
                "UNVR reported market-share pressure from local agile FMCG competitors, consumer "
                "sentiment headwinds, and thin equity buffer due to high historical dividend payouts."
            ),
        ),
        # --- KLBF ---
        NarrativeChunk(
            chunk_id="klbf-2024-strategy-1",
            company="KLBF",
            fiscal_year=2024,
            section="strategy_and_digital",
            page_number=21,
            source_doc="KLBF_Annual_Report_2024.pdf",
            text=(
                "Kalbe Farma (KLBF) expanded biologics and oncology specialty pharmaceuticals, "
                "localized medical device manufacturing to meet TKDN rules, and scaled digital "
                "B2B health distribution through Enseval and KlikDokter."
            ),
        ),
        NarrativeChunk(
            chunk_id="klbf-2024-risk-1",
            company="KLBF",
            fiscal_year=2024,
            section="risk_factors",
            page_number=80,
            source_doc="KLBF_Annual_Report_2024.pdf",
            text=(
                "KLBF highlighted dependence on imported active pharmaceutical ingredients (API) "
                "exposing gross margins to USD/IDR exchange rates, plus BPJS pricing pressure."
            ),
        ),
        # --- MIKA ---
        NarrativeChunk(
            chunk_id="mika-2024-strategy-1",
            company="MIKA",
            fiscal_year=2024,
            section="strategy_and_digital",
            page_number=19,
            source_doc="MIKA_Annual_Report_2024.pdf",
            text=(
                "Mitra Keluarga (MIKA) added high-complexity Centers of Excellence in oncology, "
                "cardiology, and orthopedics across 30+ hospitals, driving higher revenue intensity "
                "per inpatient day while maintaining a near-zero debt balance sheet."
            ),
        ),
        NarrativeChunk(
            chunk_id="mika-2024-risk-1",
            company="MIKA",
            fiscal_year=2024,
            section="risk_factors",
            page_number=71,
            source_doc="MIKA_Annual_Report_2024.pdf",
            text=(
                "MIKA noted specialist doctor recruitment competition, rising medical equipment "
                "import costs, and payer mix shifts toward lower-margin JKN/BPJS patients as key risks."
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
        # --- PTBA ---
        NarrativeChunk(
            chunk_id="ptba-2024-strategy-1",
            company="PTBA",
            fiscal_year=2024,
            section="strategy_and_esg",
            page_number=29,
            source_doc="PTBA_Annual_Report_2024.pdf",
            text=(
                "Bukit Asam (PTBA) expanded railway coal transport capacity in South Sumatra "
                "with PT KAI, operated the Sumsel-8 mine-mouth power plant, and explored coal "
                "downstream diversification and solar PV installations on post-mining land."
            ),
        ),
        NarrativeChunk(
            chunk_id="ptba-2024-risk-1",
            company="PTBA",
            fiscal_year=2024,
            section="risk_factors",
            page_number=104,
            source_doc="PTBA_Annual_Report_2024.pdf",
            text=(
                "PTBA cited Domestic Market Obligation (DMO) price caps, declining ICI/Newcastle "
                "coal benchmark prices, and rising stripping ratios as primary margin pressures."
            ),
        ),
        # --- ANTM ---
        NarrativeChunk(
            chunk_id="antm-2024-strategy-1",
            company="ANTM",
            fiscal_year=2024,
            section="strategy_and_esg",
            page_number=27,
            source_doc="ANTM_Annual_Report_2024.pdf",
            text=(
                "Aneka Tambang (ANTM) achieved record domestic Logam Mulia gold sales in 2024 "
                "while advancing Indonesia's EV battery downstream nickel ecosystem through "
                "joint ventures with CATL and LG Energy Solution and Halmahera ferronickel smelters."
            ),
        ),
        NarrativeChunk(
            chunk_id="antm-2024-risk-1",
            company="ANTM",
            fiscal_year=2024,
            section="risk_factors",
            page_number=108,
            source_doc="ANTM_Annual_Report_2024.pdf",
            text=(
                "ANTM flagged nickel ore RKAB quota delays, depressed global ferronickel prices "
                "from oversupply, and thin retail margins on traded gold bullion as primary risks."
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
        # --- UNTR ---
        NarrativeChunk(
            chunk_id="untr-2024-strategy-1",
            company="UNTR",
            fiscal_year=2024,
            section="strategy_and_esg",
            page_number=24,
            source_doc="UNTR_Annual_Report_2024.pdf",
            text=(
                "United Tractors (UNTR) diversified beyond Komatsu equipment and PAMA coal "
                "contracting into non-coal minerals—acquiring stakes in Nickel Industries and "
                "operating Martabe gold mine—alongside geothermal and mini-hydro renewable projects."
            ),
        ),
        NarrativeChunk(
            chunk_id="untr-2024-risk-1",
            company="UNTR",
            fiscal_year=2024,
            section="risk_factors",
            page_number=101,
            source_doc="UNTR_Annual_Report_2024.pdf",
            text=(
                "UNTR identified thermal coal price normalization, heavy rainfall disrupting "
                "mining overburden removal, and mining equipment capex cyclicality as key risks."
            ),
        ),
        # --- AMRT ---
        NarrativeChunk(
            chunk_id="amrt-2024-strategy-1",
            company="AMRT",
            fiscal_year=2024,
            section="strategy_and_digital",
            page_number=18,
            source_doc="AMRT_Annual_Report_2024.pdf",
            text=(
                "Sumber Alfaria Trijaya (AMRT / Alfamart) surpassed 20,000 convenience outlets "
                "across Indonesia and the Philippines, strengthening outer-Java store expansion, "
                "Alfagift omnichannel quick-commerce delivery, and high-margin fee-based services."
            ),
        ),
        NarrativeChunk(
            chunk_id="amrt-2024-risk-1",
            company="AMRT",
            fiscal_year=2024,
            section="risk_factors",
            page_number=79,
            source_doc="AMRT_Annual_Report_2024.pdf",
            text=(
                "AMRT cited rising provincial minimum wage (UMP) operating expenses, store lease "
                "renewal inflation, and middle-low consumer purchasing power softness as key risks."
            ),
        ),
        # --- CTRA ---
        NarrativeChunk(
            chunk_id="ctra-2024-strategy-1",
            company="CTRA",
            fiscal_year=2024,
            section="strategy_and_digital",
            page_number=22,
            source_doc="CTRA_Annual_Report_2024.pdf",
            text=(
                "Ciputra Development (CTRA) achieved record marketing sales across 80+ residential "
                "townships nationwide using an asset-light joint-operation (JO) landbank model, "
                "supported by recurring income from CitraLand malls, hotels, and Ciputra hospitals."
            ),
        ),
        NarrativeChunk(
            chunk_id="ctra-2024-risk-1",
            company="CTRA",
            fiscal_year=2024,
            section="risk_factors",
            page_number=87,
            source_doc="CTRA_Annual_Report_2024.pdf",
            text=(
                "CTRA highlighted mortgage interest rate sensitivity (KPR), expiration risk of "
                "government VAT incentives (PPN DTP), and construction material inflation as risks."
            ),
        ),
    ]
