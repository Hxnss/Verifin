"""Core Pydantic data models for structured metrics, narrative chunks, and agent responses."""

from typing import Literal

from pydantic import BaseModel, Field


class CompanyProfile(BaseModel):
    """Dimension record describing a public company (Star Schema: dim_companies)."""

    company: str = Field(..., description="Ticker or stock code, e.g. BBCA, TLKM, NVDA")
    company_name: str = Field(..., description="Full legal company name")
    sector: str = Field(..., description="Industry sector, e.g. Banking, Telecom, Consumer, Energy")
    exchange: str = Field(default="IDX", description="Stock exchange, e.g. IDX, NASDAQ, NYSE")
    currency: str = Field(default="IDR", description="Reporting currency, e.g. IDR, USD")


class FinancialMetric(BaseModel):
    """A single verified financial metric row stored in DuckDB."""

    company: str = Field(..., description="Ticker or company code, e.g. AAPL, NVDA, BBCA")
    company_name: str = Field(..., description="Full legal company name")
    fiscal_year: int = Field(..., ge=1990, le=2100)
    fiscal_period: str = Field(default="FY", description="FY, Q1, Q2, Q3, Q4")
    metric_name: str = Field(..., description="Standardized metric name, e.g. revenue, net_income")
    value: float = Field(..., description="Numeric value in base unit (e.g. USD or IDR)")
    unit: str = Field(default="USD", description="Currency or unit, e.g. USD, IDR, ratio")
    source_doc: str = Field(..., description="Filename or filing accession number")
    source_page: int | None = Field(default=None, description="1-indexed page number if from PDF")


class NarrativeChunk(BaseModel):
    """A metadata-rich text chunk indexed into Qdrant for hybrid RAG."""

    chunk_id: str
    company: str
    fiscal_year: int
    section: str = Field(default="general")
    page_number: int = Field(default=1, ge=1)
    source_doc: str
    text: str


class RouteDecision(BaseModel):
    """Agent routing decision between SQL, RAG, or Hybrid execution."""

    route: Literal["sql", "rag", "hybrid", "abstain"]
    reasoning: str
    companies: list[str] = Field(default_factory=list)
    fiscal_years: list[int] = Field(default_factory=list)


class Citation(BaseModel):
    """Verifiable source citation returned with every answer."""

    source_doc: str
    company: str
    fiscal_year: int
    page_number: int | None = None
    section: str | None = None
    excerpt: str = ""


class SpanRecord(BaseModel):
    """Single timed execution span inside a VeriFin query trace."""

    name: str
    duration_ms: float = 0.0
    status: Literal["ok", "error"] = "ok"
    metadata: dict[str, object] = Field(default_factory=dict)


class QueryResponse(BaseModel):
    """Final verified response from VeriFin Agent."""

    question: str
    route_used: Literal["sql", "rag", "hybrid", "abstain"]
    answer: str
    sql_query: str | None = None
    sql_result: list[dict] | None = None
    citations: list[Citation] = Field(default_factory=list)
    abstained: bool = False
    provider: str = ""
    model_tier: str = "default"
    fallback_used: bool = False
    cache_hit: bool = False
    cache_similarity: float | None = None
    trace_id: str | None = None
    spans: list[SpanRecord] = Field(default_factory=list)
    latency_ms: float = 0.0
