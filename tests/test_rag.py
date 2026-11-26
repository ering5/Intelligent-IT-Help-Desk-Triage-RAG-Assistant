"""Tests for KB chunking, hybrid BM25+TF-IDF retrieval, citations, and custom doc upload."""

from __future__ import annotations

from pathlib import Path

from app.config import KB_DIR
from app.rag.pipeline import RagAssistant


def test_rag_retrieval_and_offline_grounded_synthesis(tmp_path: Path):
    uploads_dir = tmp_path / "uploads"
    index_path = tmp_path / "rag_index.joblib"

    rag = RagAssistant(kb_dir=KB_DIR, uploads_dir=uploads_dir, index_path=index_path)
    assert index_path.exists()
    assert len(rag.list_documents()) >= 7
    assert len(rag.retriever.chunks) >= 20

    # Query specific SOP content
    resp = rag.answer_question("How do I fix GlobalProtect VPN Error 691 and flush DNS cache?")
    assert resp.citations, "Expected grounded citations from SOP-001"
    assert any("vpn" in c.file_name.lower() for c in resp.citations)
    assert "691" in resp.answer or "GlobalProtect" in resp.answer or "flushdns" in resp.answer
    assert resp.llm_provider_used == "local-grounded-synthesizer"


def test_rag_custom_document_upload_and_delete(tmp_path: Path):
    uploads_dir = tmp_path / "uploads"
    index_path = tmp_path / "rag_index.joblib"
    rag = RagAssistant(kb_dir=KB_DIR, uploads_dir=uploads_dir, index_path=index_path)

    custom_md = (
        b"# SOP-999: Quantum Printer Calibration\n\n"
        b"## Error Code Q-4200\n"
        b"To resolve Error Code Q-4200 on the QuantumPlotter 9000, run `qplot --recalibrate-laser` "
        b"and replace the cyan flux cartridge.\n"
    )
    doc_info = rag.ingest_uploaded_file("sop_999_quantum.md", custom_md)
    assert doc_info.file_name == "sop_999_quantum.md"
    assert doc_info.is_uploaded is True
    assert doc_info.chunk_count >= 1

    resp = rag.answer_question("How do I fix Error Code Q-4200 on QuantumPlotter 9000?")
    assert resp.citations
    assert resp.citations[0].file_name == "sop_999_quantum.md"
    assert "qplot --recalibrate-laser" in resp.answer

    assert rag.delete_uploaded_document("sop_999_quantum.md") is True
    assert rag.delete_uploaded_document("sop_999_quantum.md") is False
