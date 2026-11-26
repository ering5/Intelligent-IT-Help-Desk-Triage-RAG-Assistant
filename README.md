# Intelligent IT Help Desk Triage & RAG Assistant

An end-to-end IT Operations platform that combines **trainable scikit-learn ML ticket triage** (Category, Priority, Routing Team, SLA targets, and SOP guardrails) with a **hybrid RAG Knowledge Base assistant** (Okapi BM25 + Word/Char TF-IDF retrieval + Gemini/OpenAI/offline grounded synthesis) and a **modern FastAPI web console**.

---

## Architecture & Project Structure

```text
├── app/
│   ├── main.py                # FastAPI REST API + static dashboard serving
│   ├── config.py              # Paths, LLM provider config, SOP-007 SLA & routing maps
│   ├── schemas.py             # Pydantic v2 API models
│   ├── storage.py             # SQLite ticket queue persistence (data/tickets.db)
│   ├── triage/
│   │   ├── features.py        # Text normalization & SOP-006/007 safety/security overrides
│   │   ├── train.py           # 5-fold CV training & evaluation -> models/triage_models.joblib
│   │   └── predictor.py       # Explainable predictions (top-k probs, key signals, SLA)
│   ├── rag/
│   │   ├── chunker.py         # Section-aware Markdown, TXT & PDF ingestion
│   │   ├── retriever.py       # Hybrid BM25 + Word/Char TF-IDF retriever -> models/rag_index.joblib
│   │   ├── llm.py             # Hybrid LLM router (Gemini API, OpenAI/Ollama API, local fallback)
│   │   └── pipeline.py        # End-to-end RAG QA, ticket resolution drafting, live KB uploads
│   └── static/                # OpsDesk AI Web Console (HTML/CSS/JS)
├── data/
│   ├── kb/                    # Starter IT SOPs, runbooks, & policies (SOP-001 through SOP-007)
│   └── tickets/
│       └── historical_tickets.csv  # 180 labeled IT help desk tickets across 6 teams & P1-P4
├── models/
│   ├── triage_models.joblib   # Trained scikit-learn Category, Priority, and Team classifiers
│   ├── triage_metrics.json    # 5-fold stratified CV evaluation metrics
│   └── rag_index.joblib       # Persisted hybrid BM25 + TF-IDF knowledge base index
└── tests/                     # Unit & end-to-end FastAPI test suite
```

---

## Key Features

- **Trainable ML Ticket Triage (`models/`)**:
  - Word `(1,2)` + Character `(3,5)` TF-IDF `FeatureUnion` + balanced `LogisticRegression` classifiers for **Category**, **Priority (P1–P4)**, and **Routing Team**.
  - **Model Explainability**: surfaces top contributing n-gram signals and top-k class probability bars per ticket.
  - **SOP-006 / SOP-007 Policy Guardrails**: deterministic auto-escalation for active security threats (ransomware, phishing credential theft, CrowdStrike critical alerts, stolen devices), site-wide outages, and hardware safety hazards (swollen batteries).
- **Hybrid RAG & Grounded Synthesis (`app/rag/`)**:
  - Section-aware chunking for `.md`, `.txt`, and `.pdf` documents.
  - Hybrid score fusion combining **Okapi BM25**, **Word TF-IDF cosine**, **Character n-gram TF-IDF cosine**, and heading overlap bonus.
  - **Hybrid LLM Backend**: automatically uses **Google Gemini** (`GEMINI_API_KEY`) or **OpenAI / Ollama** (`OPENAI_API_KEY` / `OPENAI_BASE_URL`) when configured, and seamlessly falls back to a built-in **deterministic offline grounded RAG synthesizer** with inline `[1]`, `[2]` citations so everything works out of the box with zero API keys.
- **OpsDesk AI Web Console & REST API (`app/`)**:
  - **Ticket Triage**: instant intake form with 1-click demo presets, ML confidence bars, key signals, SLA targets, and RAG resolution draft.
  - **RAG Knowledge Chat**: interactive IT SOP Q&A with relevance scores and expandable source excerpts.
  - **Ticket Queue**: live SQLite-persisted queue with priority/status filters and workflow transitions.
  - **Knowledge Base & ML Telemetry**: drag-and-drop `.md`/`.txt`/`.pdf` document uploads with instant re-indexing and 1-click model retraining.

---

## Quick Start

### 1. Install Dependencies
```bash
uv sync --extra dev
```

### 2. Train Triage Models & Build RAG Index
*(Also runs automatically on server startup if artifacts are missing.)*
```bash
uv run python -m app.triage.train
uv run python -m app.rag.retriever
```

### 3. (Optional) Configure a Cloud or Local LLM
Copy `.env.example` to `.env` and set either `GEMINI_API_KEY` or `OPENAI_API_KEY` (or leave unset to use the built-in offline grounded RAG synthesizer):
```bash
cp .env.example .env
```

### 4. Start the Web Console & API
```bash
uv run uvicorn app.main:app --reload --port 8000
```
Open:
- **OpsDesk AI Web Dashboard:** `http://127.0.0.1:8000`
- **Interactive OpenAPI Docs:** `http://127.0.0.1:8000/docs`

### 5. Run Tests
```bash
uv run pytest -v
```

---

## Core API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/status` | Active LLM provider, triage CV metrics, KB stats, open ticket count |
| `POST` | `/api/triage` | Classify ticket, apply SOP guardrails, draft RAG resolution, save to queue |
| `POST` | `/api/rag/query` | Query the IT Knowledge Base and receive grounded answer + citations |
| `GET` / `PATCH` / `DELETE` | `/api/tickets` | List, filter, update status, or delete tickets in the SQLite queue |
| `GET` / `POST` / `DELETE` | `/api/kb/documents` & `/api/kb/upload` | List, upload (`.md`, `.txt`, `.pdf`), delete, or re-index KB docs |
| `POST` | `/api/models/retrain` | Retrain scikit-learn triage models on `data/tickets/historical_tickets.csv` |
