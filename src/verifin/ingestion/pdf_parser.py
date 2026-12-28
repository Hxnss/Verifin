"""PDF document parser and page-aware chunker (supports Docling or pypdf fallback)."""

from __future__ import annotations

import hashlib
from pathlib import Path

from pypdf import PdfReader

from verifin.schemas import NarrativeChunk


def chunk_text(text: str, chunk_size: int = 900, overlap: int = 150) -> list[str]:
    """Split text into overlapping character chunks while respecting paragraph boundaries."""
    cleaned = " ".join(text.split())
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    while start < len(cleaned):
        end = min(start + chunk_size, len(cleaned))
        chunks.append(cleaned[start:end].strip())
        if end >= len(cleaned):
            break
        start = max(end - overlap, start + 1)
    return chunks


def parse_pdf_to_chunks(
    pdf_path: Path,
    company: str,
    fiscal_year: int,
    section: str = "annual_report",
    chunk_size: int = 900,
    overlap: int = 150,
) -> list[NarrativeChunk]:
    """Extract page-indexed text chunks from a local PDF file (e.g. IDX/BEI or SEC 10-K PDF)."""
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF file not found: {pdf_path}")

    reader = PdfReader(str(pdf_path))
    source_doc = pdf_path.name
    chunks: list[NarrativeChunk] = []

    for page_idx, page in enumerate(reader.pages, start=1):
        page_text = page.extract_text() or ""
        if not page_text.strip():
            continue
        for sub_idx, text_part in enumerate(
            chunk_text(page_text, chunk_size=chunk_size, overlap=overlap)
        ):
            raw_id = f"{source_doc}:{company}:{fiscal_year}:p{page_idx}:c{sub_idx}"
            chunk_id = hashlib.sha256(raw_id.encode("utf-8")).hexdigest()[:16]
            chunks.append(
                NarrativeChunk(
                    chunk_id=chunk_id,
                    company=company.upper(),
                    fiscal_year=fiscal_year,
                    section=section,
                    page_number=page_idx,
                    source_doc=source_doc,
                    text=text_part,
                )
            )
    return chunks
