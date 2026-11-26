"""End-to-end RAG QA, ticket resolution drafting, and KB ingestion pipeline."""

from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Optional

from app.config import KB_DIR, KB_UPLOADS_DIR, RAG_INDEX_PATH, get_rag_settings
from app.rag.chunker import SUPPORTED_EXTENSIONS
from app.rag.llm import HybridLLMClient
from app.rag.retriever import HybridRetriever
from app.schemas import Citation, KBDocumentInfo, RagQueryResponse, TriagePrediction


def _sanitize_filename(filename: str) -> str:
    base = Path(filename).name
    safe = re.sub(r"[^a-zA-Z0-9._-]", "_", base)
    return safe or "uploaded_doc.txt"


class RagAssistant:
    """Coordinates hybrid retrieval, LLM synthesis, and live KB document management."""

    def __init__(
        self,
        kb_dir: Path = KB_DIR,
        uploads_dir: Path = KB_UPLOADS_DIR,
        index_path: Path = RAG_INDEX_PATH,
    ) -> None:
        self.kb_dir = kb_dir
        self.uploads_dir = uploads_dir
        self.retriever = HybridRetriever(
            kb_dir=kb_dir,
            uploads_dir=uploads_dir,
            index_path=index_path,
            auto_build=True,
        )
        self.llm = HybridLLMClient()

    def _to_citations(self, results: list[tuple]) -> list[Citation]:
        citations: list[Citation] = []
        for chunk, score in results:
            excerpt = chunk.text.strip()
            if len(excerpt) > 850:
                excerpt = excerpt[:847].rstrip() + "..."
            citations.append(
                Citation(
                    source_id=chunk.chunk_id,
                    doc_title=chunk.doc_title,
                    section=chunk.section,
                    file_name=chunk.file_name,
                    score=score,
                    excerpt=excerpt,
                )
            )
        return citations

    def answer_question(
        self,
        query: str,
        top_k: Optional[int] = None,
        source_filter: Optional[str] = None,
    ) -> RagQueryResponse:
        default_k, min_score = get_rag_settings()
        k = top_k or default_k

        t0 = time.perf_counter()
        results = self.retriever.search(
            query=query,
            top_k=k,
            min_score=min_score,
            source_filter=source_filter,
        )
        retrieval_ms = (time.perf_counter() - t0) * 1000.0
        citations = self._to_citations(results)

        t1 = time.perf_counter()
        answer, provider = self.llm.synthesize(query=query, citations=citations)
        generation_ms = (time.perf_counter() - t1) * 1000.0

        return RagQueryResponse(
            query=query,
            answer=answer,
            citations=citations,
            llm_provider_used=provider,
            retrieval_ms=round(retrieval_ms, 2),
            generation_ms=round(generation_ms, 2),
        )

    def draft_ticket_resolution(
        self,
        subject: str,
        description: str,
        triage: TriagePrediction,
        top_k: int = 4,
    ) -> tuple[str, list[Citation], str]:
        _, min_score = get_rag_settings()
        query = f"{subject}\n{description}\nCategory: {triage.category}"
        results = self.retriever.search(query=query, top_k=top_k, min_score=min_score)
        citations = self._to_citations(results)
        resolution, provider = self.llm.synthesize(
            query=f"Subject: {subject}\nDescription: {description}",
            citations=citations,
            triage=triage,
        )
        return resolution, citations, provider

    def list_documents(self) -> list[KBDocumentInfo]:
        return [KBDocumentInfo(**meta) for meta in self.retriever.docs_meta]

    def rebuild_index(self) -> dict[str, int]:
        return self.retriever.rebuild_index()

    def ingest_uploaded_file(self, filename: str, content: bytes) -> KBDocumentInfo:
        safe_name = _sanitize_filename(filename)
        ext = Path(safe_name).suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise ValueError(
                f"Unsupported file type '{ext}'. Allowed types: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
            )
        if not content:
            raise ValueError("Uploaded file is empty.")

        self.uploads_dir.mkdir(parents=True, exist_ok=True)
        target_path = self.uploads_dir / safe_name
        target_path.write_bytes(content)

        self.retriever.rebuild_index()
        for meta in self.retriever.docs_meta:
            if meta["file_name"] == safe_name and meta["is_uploaded"]:
                return KBDocumentInfo(**meta)

        raise RuntimeError(f"Failed to index uploaded document '{safe_name}'.")

    def delete_uploaded_document(self, file_name: str) -> bool:
        safe_name = Path(file_name).name
        target_path = self.uploads_dir / safe_name
        if not target_path.exists() or not target_path.is_file():
            return False
        target_path.unlink()
        self.retriever.rebuild_index()
        return True
