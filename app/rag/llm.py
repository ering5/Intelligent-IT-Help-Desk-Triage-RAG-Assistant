"""Hybrid LLM synthesizer supporting Gemini API, OpenAI-compatible APIs, and local offline RAG fallback."""

from __future__ import annotations

import re
from typing import Optional

import httpx

from app.config import get_llm_config
from app.schemas import Citation, TriagePrediction


class HybridLLMClient:
    """Routes RAG synthesis to Gemini, OpenAI, or deterministic local grounded fallback."""

    def __init__(self, timeout_seconds: float = 25.0) -> None:
        self.timeout_seconds = timeout_seconds

    def status(self) -> tuple[str, dict[str, bool]]:
        cfg = get_llm_config()
        has_gemini = bool(cfg["gemini_api_key"])
        has_openai = bool(cfg["openai_api_key"])
        configured = {
            "gemini": has_gemini,
            "openai": has_openai,
            "local_fallback": True,
        }
        provider = cfg["provider"]
        if provider == "gemini" and has_gemini:
            active = f"gemini:{cfg['gemini_model']}"
        elif provider == "openai" and has_openai:
            active = f"openai:{cfg['openai_model']}"
        elif provider == "auto":
            if has_gemini:
                active = f"gemini:{cfg['gemini_model']}"
            elif has_openai:
                active = f"openai:{cfg['openai_model']}"
            else:
                active = "local-grounded-synthesizer"
        else:
            active = "local-grounded-synthesizer"
        return active, configured

    def _format_context(self, citations: list[Citation]) -> str:
        blocks: list[str] = []
        for idx, c in enumerate(citations, start=1):
            blocks.append(
                f"[{idx}] Document: {c.doc_title} | Section: {c.section} | File: {c.file_name}\n"
                f"{c.excerpt}"
            )
        return "\n\n---\n\n".join(blocks)

    def _call_gemini(self, system_prompt: str, user_prompt: str, api_key: str, model: str) -> str:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
                "maxOutputTokens": 900,
            },
        }
        with httpx.Client(timeout=self.timeout_seconds) as client:
            resp = client.post(url, params={"key": api_key}, json=payload)
            resp.raise_for_status()
            data = resp.json()
            candidates = data.get("candidates", [])
            parts = candidates[0]["content"]["parts"]
            return "".join(p.get("text", "") for p in parts).strip()

    def _call_openai(
        self,
        system_prompt: str,
        user_prompt: str,
        api_key: str,
        model: str,
        base_url: str,
    ) -> str:
        url = f"{base_url}/chat/completions"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        payload = {
            "model": model,
            "temperature": 0.2,
            "max_tokens": 900,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        with httpx.Client(timeout=self.timeout_seconds) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"].strip()

    def _local_grounded_synthesis(
        self,
        query: str,
        citations: list[Citation],
        triage: Optional[TriagePrediction] = None,
    ) -> str:
        """Deterministic, zero-hallucination synthesis directly grounded in retrieved KB chunks."""
        if not citations:
            base = (
                "No matching IT Knowledge Base SOPs were found for this request.\n\n"
                "**Recommended Next Steps:**\n"
                "1. Gather additional context (hostname/asset tag, OS version, exact error message, and screenshots).\n"
                "2. Escalate to the assigned Tier 2 team or upload relevant runbooks in the **Knowledge Base** tab."
            )
            if triage:
                base += (
                    f"\n\n**Routing Summary:** Assign to **{triage.team}** "
                    f"({triage.priority} | First Response SLA: {triage.sla_first_response})."
                )
            return base

        lines: list[str] = []

        if triage:
            if triage.auto_escalated and triage.escalation_reason:
                lines.append(f"**IMMEDIATE ESCALATION ALERT:** {triage.escalation_reason}")
                lines.append(
                    f"Route immediately to **{triage.team}** via `{triage.escalation_channel}` "
                    f"(First Response SLA: **{triage.sla_first_response}** | Resolution SLA: **{triage.sla_resolution}**)."
                )
                lines.append("")
            else:
                lines.append(
                    f"**Triage Summary:** Classified as **{triage.category}** ({triage.priority}) "
                    f"→ Route to **{triage.team}** (First Response: {triage.sla_first_response}, "
                    f"Resolution Target: {triage.sla_resolution})."
                )
                lines.append("")

        primary = citations[0]
        lines.append(
            f"**Grounded Guidance** (Primary Source: *{primary.doc_title}* — `{primary.section}` [1]):"
        )
        lines.append("")

        # Extract actionable bullets/steps and key sentences from top retrieved chunks
        seen_lines: set[str] = set()
        for idx, citation in enumerate(citations[:3], start=1):
            if idx > 1 and citation.score < 0.14:
                continue
            chunk_lines = [ln.strip() for ln in citation.excerpt.splitlines() if ln.strip()]
            extracted_for_chunk: list[str] = []
            for raw_ln in chunk_lines:
                # Skip markdown table separator rows
                if re.fullmatch(r"[\|\s:\-]+", raw_ln):
                    continue
                norm_key = raw_ln.lower()
                if norm_key in seen_lines:
                    continue
                seen_lines.add(norm_key)
                extracted_for_chunk.append(raw_ln)
                if len(extracted_for_chunk) >= 6:
                    break

            if extracted_for_chunk:
                if idx > 1:
                    lines.append(f"\n**Additional Policy / Reference** (*{citation.doc_title}* — `{citation.section}` [{idx}]):")
                for item in extracted_for_chunk:
                    if re.match(r"^(\d+\.|\-|\*|\|)", item):
                        lines.append(f"{item} [{idx}]")
                    else:
                        lines.append(f"- {item} [{idx}]")

        lines.append("")
        lines.append(
            "*Generated using built-in offline grounded RAG synthesis. "
            "Configure `GEMINI_API_KEY` or `OPENAI_API_KEY` in `.env` for cloud LLM paraphrasing.*"
        )
        return "\n".join(lines).strip()

    def synthesize(
        self,
        query: str,
        citations: list[Citation],
        triage: Optional[TriagePrediction] = None,
    ) -> tuple[str, str]:
        """Generate a grounded answer and return (answer_text, provider_used)."""
        cfg = get_llm_config()
        provider = cfg["provider"]

        if not citations:
            return self._local_grounded_synthesis(query, citations, triage), "local-grounded-synthesizer"

        context_str = self._format_context(citations)
        system_prompt = (
            "You are an enterprise IT Help Desk Triage & RAG Assistant. "
            "Answer strictly using the provided Knowledge Base excerpts. "
            "Cite sources inline using [1], [2], etc. corresponding to the excerpt numbers. "
            "Be concise, structured, and actionable with numbered troubleshooting steps and exact commands when available. "
            "Never invent policies, credentials, or procedures not present in the context."
        )

        if triage:
            user_prompt = (
                f"Incoming IT Support Ticket:\n{query}\n\n"
                f"ML Triage Assessment:\n"
                f"- Category: {triage.category} ({triage.category_confidence:.0%})\n"
                f"- Priority: {triage.priority} ({triage.priority_confidence:.0%})\n"
                f"- Assigned Team: {triage.team}\n"
                f"- SLA: Response {triage.sla_first_response} / Resolution {triage.sla_resolution}\n"
                f"- Auto-Escalated: {triage.auto_escalated} ({triage.escalation_reason or 'None'})\n\n"
                f"Retrieved Knowledge Base Context:\n{context_str}\n\n"
                "Draft a concise technician action plan and end-user response grounded in the excerpts with inline [n] citations."
            )
        else:
            user_prompt = (
                f"User / Technician Question:\n{query}\n\n"
                f"Retrieved Knowledge Base Context:\n{context_str}\n\n"
                "Provide a clear, accurate, step-by-step answer grounded strictly in the context with inline [n] citations."
            )

        # Try Gemini if selected or auto-available
        if provider in ("auto", "gemini") and cfg["gemini_api_key"]:
            try:
                answer = self._call_gemini(
                    system_prompt, user_prompt, cfg["gemini_api_key"], cfg["gemini_model"]
                )
                return answer, f"gemini:{cfg['gemini_model']}"
            except Exception:
                pass

        # Try OpenAI / OpenAI-compatible if selected or auto-available
        if provider in ("auto", "openai") and cfg["openai_api_key"]:
            try:
                answer = self._call_openai(
                    system_prompt,
                    user_prompt,
                    cfg["openai_api_key"],
                    cfg["openai_model"],
                    cfg["openai_base_url"],
                )
                return answer, f"openai:{cfg['openai_model']}"
            except Exception:
                pass

        # Deterministic offline grounded fallback
        return self._local_grounded_synthesis(query, citations, triage), "local-grounded-synthesizer"
