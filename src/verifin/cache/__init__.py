"""Week 2.2: Semantic caching (Qdrant) and cost-aware model routing with failover."""

from verifin.cache.router import ModelRouter, ModelTarget, TaskTier
from verifin.cache.semantic_cache import SemanticCache

__all__ = ["ModelRouter", "ModelTarget", "SemanticCache", "TaskTier"]
