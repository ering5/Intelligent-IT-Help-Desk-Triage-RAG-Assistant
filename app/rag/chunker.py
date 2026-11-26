"""Document ingestion and section-aware chunking for Markdown, TXT, and PDF files."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

SUPPORTED_EXTENSIONS = {".md", ".markdown", ".txt", ".pdf"}


@dataclass
class KBChunk:
    chunk_id: str
    doc_title: str
    section: str
    file_name: str
    is_uploaded: bool
    text: str
    searchable_text: str


def _clean_markdown_title(line: str, fallback: str) -> str:
    cleaned = re.sub(r"^#+\s*", "", line).strip()
    return cleaned or fallback


def _split_long_text(text: str, max_chars: int = 1100, overlap: int = 150) -> list[str]:
    """Split long section text at paragraph boundaries with small overlap."""
    text = text.strip()
    if len(text) <= max_chars:
        return [text] if text else []

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0

    for para in paragraphs:
        if current and current_len + len(para) + 2 > max_chars:
            joined = "\n\n".join(current)
            chunks.append(joined)
            tail = joined[-overlap:].strip() if overlap > 0 and len(joined) > overlap else ""
            current = [tail, para] if tail else [para]
            current_len = sum(len(x) for x in current) + 2
        else:
            current.append(para)
            current_len += len(para) + 2

    if current:
        chunks.append("\n\n".join(current))
    return chunks


def _extract_pdf_text(path: Path) -> str:
    reader = PdfReader(str(path))
    pages: list[str] = []
    for idx, page in enumerate(reader.pages, start=1):
        extracted = (page.extract_text() or "").strip()
        if extracted:
            pages.append(f"## Page {idx}\n{extracted}")
    return "\n\n".join(pages)


def chunk_document(path: Path, is_uploaded: bool = False) -> tuple[str, list[KBChunk]]:
    """Read a KB file (.md, .txt, .pdf) and return (doc_title, chunks)."""
    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported document format: {ext}")

    if ext == ".pdf":
        raw_text = _extract_pdf_text(path)
    else:
        raw_text = path.read_text(encoding="utf-8", errors="replace")

    lines = raw_text.splitlines()
    fallback_title = path.stem.replace("_", " ").replace("-", " ").title()
    doc_title = fallback_title

    # Detect top-level H1 heading as document title
    for line in lines[:15]:
        stripped = line.strip()
        if stripped.startswith("# "):
            doc_title = _clean_markdown_title(stripped, fallback_title)
            break

    # Split into heading-aware sections (H2 / H3)
    sections: list[tuple[str, str]] = []
    current_h2 = "Overview"
    current_h3: str | None = None
    buffer: list[str] = []

    def _flush() -> None:
        body = "\n".join(buffer).strip()
        if body:
            label = f"{current_h2} > {current_h3}" if current_h3 else current_h2
            sections.append((label, body))
        buffer.clear()

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("# "):
            continue
        elif stripped.startswith("## "):
            _flush()
            current_h2 = _clean_markdown_title(stripped, "Section")
            current_h3 = None
        elif stripped.startswith("### "):
            _flush()
            current_h3 = _clean_markdown_title(stripped, "Details")
        else:
            buffer.append(line)
    _flush()

    if not sections and raw_text.strip():
        sections.append(("General", raw_text.strip()))

    chunks: list[KBChunk] = []
    chunk_counter = 0
    for section_label, section_body in sections:
        for piece in _split_long_text(section_body):
            chunk_counter += 1
            chunk_id = f"{path.stem}::c{chunk_counter:02d}"
            searchable = f"{doc_title}\n{section_label}\n{piece}"
            chunks.append(
                KBChunk(
                    chunk_id=chunk_id,
                    doc_title=doc_title,
                    section=section_label,
                    file_name=path.name,
                    is_uploaded=is_uploaded,
                    text=piece,
                    searchable_text=searchable,
                )
            )

    return doc_title, chunks


def load_kb_directory(kb_dir: Path, uploads_dir: Path | None = None) -> tuple[list[dict], list[KBChunk]]:
    """Scan KB directory and uploads directory, returning document metadata and all chunks."""
    docs_meta: list[dict] = []
    all_chunks: list[KBChunk] = []

    def _scan(directory: Path, is_uploaded: bool) -> None:
        if not directory.exists():
            return
        for path in sorted(directory.iterdir()):
            if not path.is_file() or path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue
            try:
                title, chunks = chunk_document(path, is_uploaded=is_uploaded)
                all_chunks.extend(chunks)
                docs_meta.append(
                    {
                        "file_name": path.name,
                        "title": title,
                        "chunk_count": len(chunks),
                        "size_bytes": path.stat().st_size,
                        "is_uploaded": is_uploaded,
                    }
                )
            except Exception:
                continue

    _scan(kb_dir, is_uploaded=False)
    if uploads_dir and uploads_dir != kb_dir:
        _scan(uploads_dir, is_uploaded=True)

    return docs_meta, all_chunks
