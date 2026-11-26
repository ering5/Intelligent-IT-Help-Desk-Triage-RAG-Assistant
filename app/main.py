"""FastAPI application for the Intelligent IT Help Desk Triage & RAG Assistant."""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.rag.pipeline import RagAssistant
from app.schemas import (
    KBDocumentInfo,
    RagQueryRequest,
    RagQueryResponse,
    SystemStatusResponse,
    TicketRecord,
    TicketStatusUpdate,
    TriageRequest,
    TriageResponse,
)
from app.storage import TicketStore
from app.triage.predictor import TriagePredictor

STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize ML triage predictor, RAG assistant, and SQLite ticket store on startup."""
    app.state.predictor = TriagePredictor(auto_train=True)
    app.state.rag = RagAssistant()
    app.state.store = TicketStore()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Intelligent IT Help Desk Triage & RAG Assistant",
        description=(
            "Hybrid IT Help Desk platform combining trainable scikit-learn ticket triage "
            "(Category, Priority, Routing Team + SOP guardrails) with grounded RAG resolution."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    def serve_dashboard():
        index_file = STATIC_DIR / "index.html"
        if not index_file.exists():
            return {"message": "IT Help Desk API is running. Visit /docs for OpenAPI UI."}
        return FileResponse(str(index_file))

    @app.get("/api/health")
    def health():
        active_llm, _ = app.state.rag.llm.status()
        return {"status": "ok", "active_llm_provider": active_llm}

    @app.get("/api/status", response_model=SystemStatusResponse)
    def system_status():
        predictor: TriagePredictor = app.state.predictor
        rag: RagAssistant = app.state.rag
        store: TicketStore = app.state.store
        active_llm, configured = rag.llm.status()
        return SystemStatusResponse(
            status="ok",
            active_llm_provider=active_llm,
            configured_providers=configured,
            triage_model_loaded=predictor.is_loaded,
            triage_metrics=predictor.metrics,
            kb_document_count=len(rag.retriever.docs_meta),
            kb_chunk_count=len(rag.retriever.chunks),
            open_ticket_count=store.open_count(),
        )

    @app.post("/api/triage", response_model=TriageResponse)
    def triage_ticket(req: TriageRequest):
        t0 = time.perf_counter()
        predictor: TriagePredictor = app.state.predictor
        rag: RagAssistant = app.state.rag
        store: TicketStore = app.state.store

        prediction = predictor.predict(req.subject, req.description)

        suggested_resolution: Optional[str] = None
        citations = []
        provider_used = "none"

        if req.include_rag_resolution:
            suggested_resolution, citations, provider_used = rag.draft_ticket_resolution(
                subject=req.subject,
                description=req.description,
                triage=prediction,
                top_k=req.top_k,
            )

        ticket_id: Optional[str] = None
        if req.save_to_queue:
            record = store.create_ticket(
                requester=req.requester,
                subject=req.subject,
                description=req.description,
                triage=prediction,
                suggested_resolution=suggested_resolution or "",
                citations_count=len(citations),
            )
            ticket_id = record.ticket_id

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return TriageResponse(
            triage=prediction,
            suggested_resolution=suggested_resolution,
            citations=citations,
            llm_provider_used=provider_used,
            ticket_id=ticket_id,
            latency_ms=latency_ms,
        )

    @app.post("/api/rag/query", response_model=RagQueryResponse)
    def rag_query(req: RagQueryRequest):
        rag: RagAssistant = app.state.rag
        return rag.answer_question(
            query=req.query,
            top_k=req.top_k,
            source_filter=req.source_filter,
        )

    @app.get("/api/tickets", response_model=list[TicketRecord])
    def list_tickets(
        status: Optional[str] = Query(default=None),
        priority: Optional[str] = Query(default=None),
        category: Optional[str] = Query(default=None),
        limit: int = Query(default=100, ge=1, le=500),
    ):
        store: TicketStore = app.state.store
        return store.list_tickets(status=status, priority=priority, category=category, limit=limit)

    @app.get("/api/tickets/{ticket_id}", response_model=TicketRecord)
    def get_ticket(ticket_id: str):
        record = app.state.store.get_ticket(ticket_id)
        if not record:
            raise HTTPException(status_code=404, detail=f"Ticket '{ticket_id}' not found.")
        return record

    @app.patch("/api/tickets/{ticket_id}", response_model=TicketRecord)
    def update_ticket_status(ticket_id: str, payload: TicketStatusUpdate):
        updated = app.state.store.update_status(ticket_id, payload.status)
        if not updated:
            raise HTTPException(status_code=404, detail=f"Ticket '{ticket_id}' not found.")
        return updated

    @app.delete("/api/tickets/{ticket_id}")
    def delete_ticket(ticket_id: str):
        deleted = app.state.store.delete_ticket(ticket_id)
        if not deleted:
            raise HTTPException(status_code=404, detail=f"Ticket '{ticket_id}' not found.")
        return {"deleted": True, "ticket_id": ticket_id}

    @app.get("/api/kb/documents", response_model=list[KBDocumentInfo])
    def list_kb_documents():
        return app.state.rag.list_documents()

    @app.post("/api/kb/upload", response_model=KBDocumentInfo)
    async def upload_kb_document(file: UploadFile = File(...)):
        if not file.filename:
            raise HTTPException(status_code=400, detail="Missing filename.")
        content = await file.read()
        if len(content) > 10 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="File exceeds 10 MB limit.")
        try:
            return app.state.rag.ingest_uploaded_file(file.filename, content)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.delete("/api/kb/documents/{file_name}")
    def delete_kb_document(file_name: str):
        deleted = app.state.rag.delete_uploaded_document(file_name)
        if not deleted:
            raise HTTPException(
                status_code=404,
                detail=f"Uploaded KB document '{file_name}' not found (built-in SOPs cannot be deleted).",
            )
        return {"deleted": True, "file_name": file_name}

    @app.post("/api/kb/reindex")
    def reindex_kb():
        stats = app.state.rag.rebuild_index()
        return {"status": "reindexed", **stats}

    @app.post("/api/models/retrain")
    def retrain_models():
        metrics = app.state.predictor.reload()
        return {"status": "retrained", "metrics": metrics}

    return app


app = create_app()
