"""SHA-256 content-hash ingestion manifest for idempotent & incremental pipelines (Week 3)."""

from __future__ import annotations

import hashlib
from pathlib import Path

from verifin.storage.warehouse import FinancialWarehouse


def compute_bytes_hash(payload: bytes) -> str:
    """Compute SHA-256 hex digest of raw bytes."""
    return hashlib.sha256(payload).hexdigest()


def compute_file_hash(file_path: Path) -> str:
    """Stream-hash a local file with SHA-256."""
    hasher = hashlib.sha256()
    with file_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


class IngestionManifest:
    """Tracks ingested sources and SHA-256 hashes in DuckDB to prevent duplicate work."""

    def __init__(self, warehouse: FinancialWarehouse) -> None:
        self.warehouse = warehouse

    def get_hash(self, source_id: str) -> str | None:
        with self.warehouse.lock:
            row = self.warehouse.connection.execute(
                "SELECT sha256_hash FROM ingestion_manifest WHERE source_id = ?",
                [source_id],
            ).fetchone()
            return str(row[0]) if row else None

    def has_changed(self, source_id: str, sha256_hash: str) -> bool:
        """Return True if source_id is new or its SHA-256 content hash changed."""
        existing = self.get_hash(source_id)
        return existing != sha256_hash

    def record(
        self,
        source_id: str,
        source_type: str,
        sha256_hash: str,
        row_count: int,
        status: str = "ingested",
    ) -> None:
        """Record or update an ingested source's content hash and status."""
        with self.warehouse.lock:
            self.warehouse.connection.execute(
                """
                INSERT OR REPLACE INTO ingestion_manifest (
                    source_id, source_type, sha256_hash, row_count, status, updated_at
                ) VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                """,
                [source_id, source_type, sha256_hash, row_count, status],
            )

    def list_entries(self) -> list[dict]:
        """List all tracked ingestion manifest records."""
        return self.warehouse.execute_readonly_sql(
            "SELECT source_id, source_type, sha256_hash, row_count, status, "
            "CAST(updated_at AS VARCHAR) AS updated_at "
            "FROM ingestion_manifest ORDER BY updated_at DESC"
        )
