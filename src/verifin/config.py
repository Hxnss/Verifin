"""Application configuration using Pydantic Settings."""

from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Free-tier LLM provider selection
    llm_provider: Literal["gemini", "groq", "ollama"] = "gemini"

    # Google Gemini Free Tier
    gemini_api_key: str = ""
    gemini_model: str = "gemini-helium"
    gemini_fast_model: str = "gemini-3.5-flash-lite"

    # Groq Free Tier
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    groq_fast_model: str = "openai/gpt-oss-20b"

    # Local Ollama
    ollama_base_url: str = "http://localhost:11434/v1"
    ollama_model: str = "qwen2.5:7b"

    # Model Routing & Cross-Provider Failover (Week 2.2)
    enable_model_routing: bool = True
    fallback_providers: str = ""  # e.g. "gemini" or "groq,gemini" (auto-detected if empty)

    # Semantic Cache (Week 2.2 — shares Qdrant instance to avoid local file-lock conflicts)
    enable_semantic_cache: bool = True
    semantic_cache_threshold: float = 0.92
    semantic_cache_collection: str = "verifin_semantic_cache"

    # Observability & Tracing (Week 2.3 — local JSONL + optional Langfuse forwarding)
    enable_tracing: bool = True
    trace_log_path: Path = Path("./data/traces/traces.jsonl")
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"

    # Local embeddings (100% free via FastEmbed)
    embedding_model: str = "BAAI/bge-small-en-v1.5"

    # Storage paths
    data_dir: Path = Path("./data")
    duckdb_path: Path = Path("./data/warehouse/verifin.duckdb")

    # Qdrant vector store
    qdrant_mode: Literal["local", "server", "memory"] = "local"
    qdrant_local_path: Path = Path("./data/qdrant_local")
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "verifin_narratives"

    # Public data fetching (SEC EDGAR requires a descriptive User-Agent)
    sec_user_agent: str = "VeriFinPortfolio portfolio@example.com"

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        (self.data_dir / "raw").mkdir(parents=True, exist_ok=True)
        self.duckdb_path.parent.mkdir(parents=True, exist_ok=True)
        self.trace_log_path.parent.mkdir(parents=True, exist_ok=True)
        if self.qdrant_mode == "local":
            self.qdrant_local_path.mkdir(parents=True, exist_ok=True)


settings = Settings()
