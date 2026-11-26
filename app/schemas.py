"""Pydantic request and response schemas for the Help Desk API."""

from __future__ import annotations

from typing import Any, Optional
from pydantic import BaseModel, Field


class ClassProbability(BaseModel):
    label: str
    confidence: float = Field(..., ge=0.0, le=1.0)


class Citation(BaseModel):
    source_id: str
    doc_title: str
    section: str
    file_name: str
    score: float = Field(..., ge=0.0)
    excerpt: str


class TriageRequest(BaseModel):
    subject: str = Field(..., min_length=3, max_length=300)
    description: str = Field(..., min_length=5, max_length=5000)
    requester: str = Field(default="employee@corp.example.com", max_length=150)
    include_rag_resolution: bool = True
    save_to_queue: bool = True
    top_k: int = Field(default=4, ge=1, le=10)


class TriagePrediction(BaseModel):
    category: str
    category_confidence: float
    category_top_k: list[ClassProbability]
    priority: str
    priority_confidence: float
    priority_top_k: list[ClassProbability]
    team: str
    team_confidence: float
    sla_first_response: str
    sla_resolution: str
    escalation_channel: str
    auto_escalated: bool = False
    escalation_reason: Optional[str] = None
    key_signals: list[str] = Field(default_factory=list)


class TriageResponse(BaseModel):
    triage: TriagePrediction
    suggested_resolution: Optional[str] = None
    citations: list[Citation] = Field(default_factory=list)
    llm_provider_used: str = "none"
    ticket_id: Optional[str] = None
    latency_ms: float = 0.0


class RagQueryRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=2000)
    top_k: int = Field(default=4, ge=1, le=10)
    source_filter: Optional[str] = None


class RagQueryResponse(BaseModel):
    query: str
    answer: str
    citations: list[Citation]
    llm_provider_used: str
    retrieval_ms: float
    generation_ms: float


class TicketRecord(BaseModel):
    ticket_id: str
    created_at: str
    requester: str
    subject: str
    description: str
    category: str
    priority: str
    team: str
    status: str
    auto_escalated: bool
    sla_first_response: str
    sla_resolution: str
    suggested_resolution: str
    citations_count: int


class TicketStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(Open|In Progress|Escalated|Resolved)$")


class KBDocumentInfo(BaseModel):
    file_name: str
    title: str
    chunk_count: int
    size_bytes: int
    is_uploaded: bool


class SystemStatusResponse(BaseModel):
    status: str
    active_llm_provider: str
    configured_providers: dict[str, bool]
    triage_model_loaded: bool
    triage_metrics: dict[str, Any]
    kb_document_count: int
    kb_chunk_count: int
    open_ticket_count: int
