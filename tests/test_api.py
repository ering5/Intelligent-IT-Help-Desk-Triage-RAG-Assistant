"""End-to-end FastAPI endpoint tests using TestClient."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.rag.pipeline import RagAssistant
from app.storage import TicketStore
from app.triage.predictor import TriagePredictor


def test_api_end_to_end_workflow(tmp_path: Path):
    app = create_app()
    with TestClient(app) as client:
        # Isolate state into tmp_path so tests never pollute live tickets.db or uploads
        app.state.predictor = TriagePredictor(
            model_path=tmp_path / "triage.joblib",
            metrics_path=tmp_path / "metrics.json",
            auto_train=True,
        )
        app.state.rag = RagAssistant(
            uploads_dir=tmp_path / "uploads",
            index_path=tmp_path / "rag.joblib",
        )
        app.state.store = TicketStore(db_path=tmp_path / "tickets.db")

        # 1. Health & status
        r_health = client.get("/api/health")
        assert r_health.status_code == 200
        assert r_health.json()["status"] == "ok"

        r_status = client.get("/api/status")
        assert r_status.status_code == 200
        status_body = r_status.json()
        assert status_body["triage_model_loaded"] is True
        assert status_body["kb_document_count"] >= 7

        # 2. Triage ticket + RAG resolution + save to queue
        r_triage = client.post(
            "/api/triage",
            json={
                "requester": "tester@corp.example.com",
                "subject": "Outlook OST file cannot be accessed",
                "description": "Microsoft Outlook desktop fails to open saying OST file cannot be accessed. Webmail works.",
                "include_rag_resolution": True,
                "save_to_queue": True,
            },
        )
        assert r_triage.status_code == 200
        triage_data = r_triage.json()
        assert triage_data["triage"]["category"] == "Email & Collaboration"
        assert triage_data["triage"]["team"] == "Collaboration & Productivity"
        assert triage_data["ticket_id"] is not None
        assert triage_data["suggested_resolution"]
        assert len(triage_data["citations"]) >= 1

        ticket_id = triage_data["ticket_id"]

        # 3. Queue list, status update, delete
        r_list = client.get("/api/tickets")
        assert r_list.status_code == 200
        assert any(t["ticket_id"] == ticket_id for t in r_list.json())

        r_patch = client.patch(f"/api/tickets/{ticket_id}", json={"status": "Resolved"})
        assert r_patch.status_code == 200
        assert r_patch.json()["status"] == "Resolved"

        # 4. RAG Query endpoint
        r_rag = client.post(
            "/api/rag/query",
            json={"query": "What is the password length policy and lockout threshold?"},
        )
        assert r_rag.status_code == 200
        rag_body = r_rag.json()
        assert "14" in rag_body["answer"]
        assert len(rag_body["citations"]) >= 1

        # 5. KB Upload endpoint
        r_up = client.post(
            "/api/kb/upload",
            files={"file": ("custom_vpn_note.md", b"# Custom Note\n## Error Z-77\nRestart daemon `vpnd`.", "text/markdown")},
        )
        assert r_up.status_code == 200
        assert r_up.json()["file_name"] == "custom_vpn_note.md"

        r_del_kb = client.delete("/api/kb/documents/custom_vpn_note.md")
        assert r_del_kb.status_code == 200

        # 6. Dashboard HTML served at root
        r_ui = client.get("/")
        assert r_ui.status_code == 200
        assert "OpsDesk AI" in r_ui.text
