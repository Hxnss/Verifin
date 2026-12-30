"""Qdrant-backed semantic cache sharing the NarrativeVectorStore client & local embedder.

Sharing the existing QdrantClient avoids local-disk file-lock conflicts on Windows/Linux
and avoids loading FastEmbed twice into RAM.
"""

from __future__ import annotations

import hashlib
import time

from qdrant_client.http import models as qmodels

from verifin.config import Settings, settings
from verifin.schemas import QueryResponse
from verifin.storage.vector_store import NarrativeVectorStore


class SemanticCache:
    """Vector similarity cache for verified VeriFin QueryResponse objects."""

    def __init__(
        self,
        vector_store: NarrativeVectorStore,
        cfg: Settings | None = None,
        threshold: float | None = None,
        collection_name: str | None = None,
    ) -> None:
        self.cfg = cfg or settings
        self.vector_store = vector_store
        self.client = vector_store.client
        self.threshold = (
            threshold if threshold is not None else self.cfg.semantic_cache_threshold
        )
        self.collection_name = collection_name or self.cfg.semantic_cache_collection
        self.hits = 0
        self.misses = 0
        self._ensure_collection()

    def _ensure_collection(self) -> None:
        existing = [c.name for c in self.client.get_collections().collections]
        if self.collection_name not in existing:
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=qmodels.VectorParams(
                    size=self.vector_store.vector_size,
                    distance=qmodels.Distance.COSINE,
                ),
            )

    @staticmethod
    def _normalize_question(question: str) -> str:
        return " ".join(question.strip().lower().split())

    @staticmethod
    def _point_id(normalized_q: str) -> int:
        digest = hashlib.sha256(normalized_q.encode("utf-8")).digest()
        return int.from_bytes(digest[:8], "big") & ((1 << 63) - 1)

    def lookup(self, question: str) -> QueryResponse | None:
        """Look up a semantically similar cached response above the cosine threshold."""
        start = time.perf_counter()
        normalized = self._normalize_question(question)
        query_vec = self.vector_store.embed_text(normalized)

        points = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vec,
            limit=1,
            score_threshold=self.threshold,
        ).points

        if not points:
            self.misses += 1
            return None

        best = points[0]
        payload = best.payload or {}
        raw_response = payload.get("response_json")
        if not raw_response:
            self.misses += 1
            return None

        cached = QueryResponse.model_validate_json(str(raw_response))
        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        self.hits += 1
        return cached.model_copy(
            update={
                "question": question,
                "cache_hit": True,
                "cache_similarity": round(float(best.score or 1.0), 4),
                "latency_ms": latency_ms,
            }
        )

    def store(self, question: str, response: QueryResponse) -> None:
        """Persist a verified response into the semantic cache."""
        normalized = self._normalize_question(question)
        vec = self.vector_store.embed_text(normalized)
        to_store = response.model_copy(
            update={
                "cache_hit": False,
                "cache_similarity": None,
                "trace_id": None,
                "spans": [],
            }
        )
        point = qmodels.PointStruct(
            id=self._point_id(normalized),
            vector=vec,
            payload={
                "normalized_question": normalized,
                "cached_at_epoch": time.time(),
                "response_json": to_store.model_dump_json(),
            },
        )
        self.client.upsert(collection_name=self.collection_name, points=[point])

    def clear(self) -> None:
        """Invalidate all cached answers reliably across Windows and Linux local Qdrant."""
        existing = [c.name for c in self.client.get_collections().collections]
        if self.collection_name in existing:
            # Delete rows inside SQLite directly (avoids Windows file-lock unlink failures)
            self.client.delete(
                collection_name=self.collection_name,
                points_selector=qmodels.FilterSelector(filter=qmodels.Filter()),
            )
            self.client.delete_collection(collection_name=self.collection_name)
        self._ensure_collection()
        self.hits = 0
        self.misses = 0

    def stats(self) -> dict:
        """Return cache size and runtime hit/miss metrics."""
        info = self.client.get_collection(collection_name=self.collection_name)
        total = self.hits + self.misses
        return {
            "collection": self.collection_name,
            "threshold": self.threshold,
            "entries": int(info.points_count or 0),
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate_pct": round((self.hits / total) * 100.0, 2) if total else 0.0,
        }
