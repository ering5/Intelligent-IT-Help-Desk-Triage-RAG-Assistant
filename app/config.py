"""Application configuration, directory paths, and ITSM policy maps."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
KB_DIR = DATA_DIR / "kb"
KB_UPLOADS_DIR = KB_DIR / "uploads"
TICKETS_DIR = DATA_DIR / "tickets"
TICKETS_CSV = TICKETS_DIR / "historical_tickets.csv"
TICKETS_DB = DATA_DIR / "tickets.db"

MODELS_DIR = BASE_DIR / "models"
TRIAGE_MODEL_PATH = MODELS_DIR / "triage_models.joblib"
TRIAGE_METRICS_PATH = MODELS_DIR / "triage_metrics.json"
RAG_INDEX_PATH = MODELS_DIR / "rag_index.joblib"

# Ensure key directories exist
for _dir in (KB_DIR, KB_UPLOADS_DIR, TICKETS_DIR, MODELS_DIR):
    _dir.mkdir(parents=True, exist_ok=True)


def get_llm_config() -> dict[str, str]:
    """Read active LLM configuration from environment variables dynamically."""
    return {
        "provider": os.getenv("LLM_PROVIDER", "auto").strip().lower(),
        "gemini_api_key": os.getenv("GEMINI_API_KEY", "").strip(),
        "gemini_model": os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip(),
        "openai_api_key": os.getenv("OPENAI_API_KEY", "").strip(),
        "openai_model": os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip(),
        "openai_base_url": os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/"),
    }


def get_rag_settings() -> tuple[int, float]:
    """Return (default_top_k, min_score) for RAG retrieval."""
    top_k = int(os.getenv("RAG_TOP_K", "4"))
    min_score = float(os.getenv("RAG_MIN_SCORE", "0.08"))
    return top_k, min_score


# SOP-007 Priority SLA Commitments
SLA_POLICY: dict[str, dict[str, str]] = {
    "P1 - Critical": {
        "first_response": "15 minutes (24/7)",
        "resolution": "4 hours",
        "escalation_channel": "PagerDuty + #it-major-incidents",
    },
    "P2 - High": {
        "first_response": "1 hour",
        "resolution": "8 hours",
        "escalation_channel": "Team Slack channel + On-Call Lead",
    },
    "P3 - Medium": {
        "first_response": "4 business hours",
        "resolution": "2 business days",
        "escalation_channel": "Standard Support Queue",
    },
    "P4 - Low": {
        "first_response": "1 business day",
        "resolution": "5 business days",
        "escalation_channel": "Standard Support Queue",
    },
}

# SOP-007 Primary Category-to-Team Routing Matrix
CATEGORY_TO_TEAM: dict[str, str] = {
    "Network & VPN": "Network Engineering",
    "Identity & Access": "Identity & Access Management",
    "Hardware & Endpoint": "Endpoint & Workplace Support",
    "Email & Collaboration": "Collaboration & Productivity",
    "Software & Licensing": "Enterprise Applications",
    "Security Incident": "Security Operations Center",
}
