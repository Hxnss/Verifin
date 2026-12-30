"""Lightweight step-by-step observability tracer with local JSONL & optional Langfuse export."""

from __future__ import annotations

import json
import logging
import time
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from verifin.config import Settings, settings
from verifin.schemas import QueryResponse, SpanRecord

logger = logging.getLogger(__name__)


class TraceSession:
    """Captures timed spans for a single VeriFinAgent.query() execution."""

    def __init__(self, question: str) -> None:
        self.trace_id: str = uuid.uuid4().hex[:12]
        self.question: str = question
        self.started_at_utc: str = datetime.now(UTC).isoformat()
        self.spans: list[SpanRecord] = []

    @contextmanager
    def span(self, name: str, **initial_metadata: Any):
        """Time a named pipeline step and record structured metadata."""
        meta: dict[str, Any] = dict(initial_metadata)
        start = time.perf_counter()
        status = "ok"
        try:
            yield meta
        except Exception as exc:
            status = "error"
            meta["error"] = str(exc)
            raise
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
            self.spans.append(
                SpanRecord(
                    name=name,
                    duration_ms=duration_ms,
                    status=status,  # type: ignore[arg-type]
                    metadata=meta,
                )
            )


class QueryTracer:
    """Persists VeriFin execution traces to JSONL and optionally forwards to Langfuse."""

    def __init__(self, cfg: Settings | None = None, log_path: Path | None = None) -> None:
        self.cfg = cfg or settings
        self.enabled = self.cfg.enable_tracing
        self.log_path = log_path or self.cfg.trace_log_path
        self._langfuse: Any = None
        self._init_langfuse()

    def _init_langfuse(self) -> None:
        if not (self.cfg.langfuse_public_key and self.cfg.langfuse_secret_key):
            return
        try:
            from langfuse import Langfuse

            self._langfuse = Langfuse(
                public_key=self.cfg.langfuse_public_key,
                secret_key=self.cfg.langfuse_secret_key,
                host=self.cfg.langfuse_host,
            )
        except Exception:  # noqa: BLE001
            self._langfuse = None

    def start_trace(self, question: str) -> TraceSession:
        return TraceSession(question=question)

    def record(self, session: TraceSession, response: QueryResponse) -> QueryResponse:
        """Attach trace_id/spans to response, persist JSONL trace, and optionally export."""
        enriched = response.model_copy(
            update={
                "trace_id": session.trace_id,
                "spans": session.spans,
            }
        )
        if not self.enabled:
            return enriched

        record_dict = {
            "trace_id": session.trace_id,
            "timestamp_utc": session.started_at_utc,
            "question": enriched.question,
            "route_used": enriched.route_used,
            "provider": enriched.provider,
            "model_tier": enriched.model_tier,
            "fallback_used": enriched.fallback_used,
            "cache_hit": enriched.cache_hit,
            "cache_similarity": enriched.cache_similarity,
            "abstained": enriched.abstained,
            "latency_ms": enriched.latency_ms,
            "citation_count": len(enriched.citations),
            "sql_executed": bool(enriched.sql_query),
            "spans": [s.model_dump() for s in session.spans],
        }
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record_dict, ensure_ascii=False) + "\n")

        self._export_to_langfuse(record_dict, enriched)
        return enriched

    def _export_to_langfuse(self, record_dict: dict[str, Any], response: QueryResponse) -> None:
        if self._langfuse is None:
            return
        try:
            trace = self._langfuse.trace(
                id=record_dict["trace_id"],
                name="verifin.query",
                input={"question": response.question},
                output={"answer": response.answer, "route": response.route_used},
                metadata={
                    "provider": response.provider,
                    "cache_hit": response.cache_hit,
                    "fallback_used": response.fallback_used,
                    "latency_ms": response.latency_ms,
                },
            )
            for sp in response.spans:
                trace.span(
                    name=sp.name,
                    metadata={"duration_ms": sp.duration_ms, "status": sp.status, **sp.metadata},
                )
        except Exception as exc:  # noqa: BLE001
            logger.debug("Optional Langfuse export skipped: %s", exc)

    @staticmethod
    def load_recent_traces(log_path: Path | None = None, limit: int = 50) -> list[dict[str, Any]]:
        """Read the most recent persisted traces (newest first) for API & UI inspection."""
        target = log_path or settings.trace_log_path
        if not target.exists():
            return []
        lines = [line for line in target.read_text(encoding="utf-8").splitlines() if line.strip()]
        parsed: list[dict[str, Any]] = []
        for line in reversed(lines[-limit:]):
            try:
                parsed.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return parsed
