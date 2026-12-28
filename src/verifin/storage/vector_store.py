"""Qdrant vector store with free local embeddings and hybrid lexical+semantic reranking."""

from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels

from verifin.config import Settings, settings
from verifin.schemas import NarrativeChunk


class SimpleHashEmbedder:
    """Deterministic lightweight fallback embedder for offline/unit-test environments."""

    def __init__(self, dim: int = 384) -> None:
        self.dim = dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            vec = [0.0] * self.dim
            tokens = re.findall(r"[a-zA-Z0-9_]+", text.lower())
            for tok in tokens:
                digest = hashlib.md5(tok.encode("utf-8")).digest()
                idx = int.from_bytes(digest[:4], "little") % self.dim
                sign = 1.0 if digest[4] % 2 == 0 else -1.0
                vec[idx] += sign
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            vectors.append([v / norm for v in vec])
        return vectors


class NarrativeVectorStore:
    """Stores narrative chunks in Qdrant with metadata filtering and hybrid score fusion."""

    def __init__(
        self,
        cfg: Settings | None = None,
        use_fastembed: bool = True,
    ) -> None:
        self.cfg = cfg or settings
        self.collection_name = self.cfg.qdrant_collection
        self.use_fastembed = use_fastembed
        self._embedder: Any = None
        self._vector_size: int = 384

        if self.cfg.qdrant_mode == "memory":
            self.client = QdrantClient(":memory:")
        elif self.cfg.qdrant_mode == "server":
            self.client = QdrantClient(url=self.cfg.qdrant_url)
        else:
            self.cfg.qdrant_local_path.mkdir(parents=True, exist_ok=True)
            self.client = QdrantClient(path=str(self.cfg.qdrant_local_path))

        self._init_embedder()
        self._ensure_collection()

    def _init_embedder(self) -> None:
        if not self.use_fastembed:
            self._embedder = SimpleHashEmbedder(dim=384)
            self._vector_size = 384
            return
        try:
            from fastembed import TextEmbedding

            self._embedder = TextEmbedding(model_name=self.cfg.embedding_model)
            sample = next(iter(self._embedder.embed(["init"])))
            self._vector_size = len(sample)
        except (ImportError, OSError, RuntimeError, ValueError):
            # Graceful fallback if model download is unavailable offline
            self._embedder = SimpleHashEmbedder(dim=384)
            self._vector_size = 384

    @property
    def vector_size(self) -> int:
        return self._vector_size

    def _embed(self, texts: list[str]) -> list[list[float]]:
        if isinstance(self._embedder, SimpleHashEmbedder):
            return self._embedder.embed(texts)
        return [vec.tolist() for vec in self._embedder.embed(texts)]

    def embed_text(self, text: str) -> list[float]:
        """Embed a single text string using the shared local embedder."""
        return self._embed([text])[0]

    def _ensure_collection(self) -> None:
        existing = [c.name for c in self.client.get_collections().collections]
        if self.collection_name not in existing:
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=qmodels.VectorParams(
                    size=self._vector_size,
                    distance=qmodels.Distance.COSINE,
                ),
            )

    @staticmethod
    def _deterministic_point_id(chunk_id: str) -> int:
        digest = hashlib.sha256(chunk_id.encode("utf-8")).digest()
        return int.from_bytes(digest[:8], "big") & ((1 << 63) - 1)

    def upsert_chunks(self, chunks: list[NarrativeChunk]) -> int:
        """Idempotently upsert narrative chunks into Qdrant."""
        if not chunks:
            return 0
        vectors = self._embed([c.text for c in chunks])
        points = [
            qmodels.PointStruct(
                id=self._deterministic_point_id(chunk.chunk_id),
                vector=vec,
                payload=chunk.model_dump(),
            )
            for chunk, vec in zip(chunks, vectors, strict=True)
        ]
        self.client.upsert(collection_name=self.collection_name, points=points)
        return len(points)

    def hybrid_search(
        self,
        query: str,
        top_k: int = 5,
        companies: list[str] | None = None,
        fiscal_years: list[int] | None = None,
    ) -> list[dict]:
        """Perform dense vector retrieval with metadata filter + lexical overlap reranking."""
        query_vec = self._embed([query])[0]

        must_conditions: list[qmodels.Condition] = []
        if companies:
            must_conditions.append(
                qmodels.FieldCondition(
                    key="company",
                    match=qmodels.MatchAny(any=[c.upper() for c in companies]),
                )
            )
        if fiscal_years:
            must_conditions.append(
                qmodels.FieldCondition(
                    key="fiscal_year",
                    match=qmodels.MatchAny(any=fiscal_years),
                )
            )

        query_filter = qmodels.Filter(must=must_conditions) if must_conditions else None
        candidates = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vec,
            query_filter=query_filter,
            limit=max(top_k * 3, 15),
        ).points

        # Hybrid rerank: combine dense cosine similarity with lexical BM25-like token overlap
        q_tokens = Counter(re.findall(r"[a-zA-Z0-9_]+", query.lower()))
        q_total = sum(q_tokens.values()) or 1

        ranked: list[dict] = []
        for hit in candidates:
            payload = hit.payload or {}
            text = str(payload.get("text", ""))
            doc_tokens = Counter(re.findall(r"[a-zA-Z0-9_]+", text.lower()))
            overlap = sum(min(q_tokens[t], doc_tokens[t]) for t in q_tokens) / q_total
            dense_score = float(hit.score or 0.0)
            hybrid_score = 0.7 * dense_score + 0.3 * overlap
            ranked.append(
                {
                    **payload,
                    "dense_score": round(dense_score, 4),
                    "lexical_score": round(overlap, 4),
                    "score": round(hybrid_score, 4),
                }
            )

        ranked.sort(key=lambda x: x["score"], reverse=True)
        return ranked[:top_k]

    def close(self) -> None:
        self.client.close()
