"""Built-in sample dataset (IDX Banking & Tech public report excerpts) for instant local testing."""

from verifin.schemas import FinancialMetric, NarrativeChunk


def get_sample_metrics() -> list[FinancialMetric]:
    """Sample verified financial metrics (in IDR Trillion for IDX banks) for quickstart & tests."""
    return [
        # BBCA FY2023 & FY2024
        FinancialMetric(
            company="BBCA",
            company_name="PT Bank Central Asia Tbk",
            fiscal_year=2023,
            fiscal_period="FY",
            metric_name="revenue",
            value=99.9,
            unit="IDR_TRILLION",
            source_doc="BBCA_Annual_Report_2023.pdf",
            source_page=42,
        ),
        FinancialMetric(
            company="BBCA",
            company_name="PT Bank Central Asia Tbk",
            fiscal_year=2023,
            fiscal_period="FY",
            metric_name="net_income",
            value=48.6,
            unit="IDR_TRILLION",
            source_doc="BBCA_Annual_Report_2023.pdf",
            source_page=42,
        ),
        FinancialMetric(
            company="BBCA",
            company_name="PT Bank Central Asia Tbk",
            fiscal_year=2024,
            fiscal_period="FY",
            metric_name="revenue",
            value=107.4,
            unit="IDR_TRILLION",
            source_doc="BBCA_Annual_Report_2024.pdf",
            source_page=45,
        ),
        FinancialMetric(
            company="BBCA",
            company_name="PT Bank Central Asia Tbk",
            fiscal_year=2024,
            fiscal_period="FY",
            metric_name="net_income",
            value=54.8,
            unit="IDR_TRILLION",
            source_doc="BBCA_Annual_Report_2024.pdf",
            source_page=45,
        ),
        # BBRI FY2023 & FY2024
        FinancialMetric(
            company="BBRI",
            company_name="PT Bank Rakyat Indonesia (Persero) Tbk",
            fiscal_year=2023,
            fiscal_period="FY",
            metric_name="revenue",
            value=178.9,
            unit="IDR_TRILLION",
            source_doc="BBRI_Annual_Report_2023.pdf",
            source_page=51,
        ),
        FinancialMetric(
            company="BBRI",
            company_name="PT Bank Rakyat Indonesia (Persero) Tbk",
            fiscal_year=2023,
            fiscal_period="FY",
            metric_name="net_income",
            value=60.4,
            unit="IDR_TRILLION",
            source_doc="BBRI_Annual_Report_2023.pdf",
            source_page=51,
        ),
        FinancialMetric(
            company="BBRI",
            company_name="PT Bank Rakyat Indonesia (Persero) Tbk",
            fiscal_year=2024,
            fiscal_period="FY",
            metric_name="revenue",
            value=191.2,
            unit="IDR_TRILLION",
            source_doc="BBRI_Annual_Report_2024.pdf",
            source_page=54,
        ),
        FinancialMetric(
            company="BBRI",
            company_name="PT Bank Rakyat Indonesia (Persero) Tbk",
            fiscal_year=2024,
            fiscal_period="FY",
            metric_name="net_income",
            value=60.6,
            unit="IDR_TRILLION",
            source_doc="BBRI_Annual_Report_2024.pdf",
            source_page=54,
        ),
    ]


def get_sample_narratives() -> list[NarrativeChunk]:
    """Sample narrative excerpts with exact page metadata for hybrid RAG testing."""
    return [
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
    ]
