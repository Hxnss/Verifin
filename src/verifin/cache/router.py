"""Cost-aware model router and cross-provider automatic failover chain (Week 2.2)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from verifin.config import Settings, settings

TaskTier = Literal["fast", "strong"]


@dataclass(frozen=True)
class ModelTarget:
    """A concrete (provider, model, tier) execution target."""

    provider: Literal["gemini", "groq", "ollama"]
    model: str
    tier: TaskTier

    @property
    def label(self) -> str:
        return f"{self.provider}:{self.model}"


def _has_real_key(value: str, placeholder: str) -> bool:
    cleaned = value.strip()
    return bool(cleaned) and cleaned != placeholder


class ModelRouter:
    """Selects fast vs strong models per task and builds resilient failover chains."""

    def __init__(self, cfg: Settings | None = None) -> None:
        self.cfg = cfg or settings

    def _is_provider_configured(self, provider: str) -> bool:
        if provider == "gemini":
            return _has_real_key(self.cfg.gemini_api_key, "your_gemini_api_key_here")
        if provider == "groq":
            return _has_real_key(self.cfg.groq_api_key, "your_groq_api_key_here")
        return provider == "ollama"

    def _model_for(self, provider: Literal["gemini", "groq", "ollama"], tier: TaskTier) -> str:
        use_fast = self.cfg.enable_model_routing and tier == "fast"
        if provider == "gemini":
            return self.cfg.gemini_fast_model if use_fast else self.cfg.gemini_model
        if provider == "groq":
            return self.cfg.groq_fast_model if use_fast else self.cfg.groq_model
        return self.cfg.ollama_model

    def _fallback_model_for(
        self, provider: Literal["gemini", "groq", "ollama"], primary_model: str
    ) -> str | None:
        """Return an alternate same-provider model (separate free-tier RPD quota) if different."""
        if provider == "gemini":
            alt = (
                self.cfg.gemini_fast_model
                if primary_model != self.cfg.gemini_fast_model
                else self.cfg.gemini_model
            )
            return alt if alt != primary_model else None
        if provider == "groq":
            alt = (
                self.cfg.groq_fast_model
                if primary_model != self.cfg.groq_fast_model
                else self.cfg.groq_model
            )
            return alt if alt != primary_model else None
        return None

    def get_candidates(self, tier: TaskTier = "fast") -> list[ModelTarget]:
        """Build ordered list of primary + same-provider + cross-provider failover targets."""
        candidates: list[ModelTarget] = []
        seen: set[tuple[str, str]] = set()

        def _add(provider: Literal["gemini", "groq", "ollama"], model: str, t: TaskTier) -> None:
            key = (provider, model)
            if key not in seen:
                seen.add(key)
                candidates.append(ModelTarget(provider=provider, model=model, tier=t))

        primary = self.cfg.llm_provider
        primary_model = self._model_for(primary, tier)
        _add(primary, primary_model, tier)

        # 1. Same-provider alternate model (e.g. gpt-oss-120b -> gpt-oss-20b has separate RPD quota)
        same_provider_alt = self._fallback_model_for(primary, primary_model)
        if same_provider_alt:
            alt_tier: TaskTier = "fast" if tier == "strong" else "strong"
            _add(primary, same_provider_alt, alt_tier)

        # 2. Cross-provider failover (explicit FALLBACK_PROVIDERS or auto-detected configured keys)
        if self.cfg.fallback_providers.strip():
            raw_fallbacks = [
                p.strip().lower()
                for p in self.cfg.fallback_providers.split(",")
                if p.strip()
            ]
        else:
            raw_fallbacks = [
                p
                for p in ("groq", "gemini")
                if p != primary and self._is_provider_configured(p)
            ]

        for fb in raw_fallbacks:
            if fb in ("gemini", "groq", "ollama") and fb != primary:
                fb_lit: Literal["gemini", "groq", "ollama"] = fb  # type: ignore[assignment]
                if fb_lit == "ollama" or self._is_provider_configured(fb_lit):
                    _add(fb_lit, self._model_for(fb_lit, "fast"), "fast")

        return candidates
