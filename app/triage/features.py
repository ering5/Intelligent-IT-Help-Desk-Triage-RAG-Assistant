"""Text normalization and SOP-007 domain policy signal extraction."""

from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin


@dataclass(frozen=True)
class PolicyOverride:
    category: str | None = None
    priority: str | None = None
    team: str | None = None
    auto_escalated: bool = False
    reason: str | None = None


_CRITICAL_SECURITY_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(r"\b(ransomware|readme_decrypt|\.locked|lsass\.exe|credential\s+dump|trojan|c2\s+beacon)\b", re.I),
        "SOP-006/SOP-007: Active malware, ransomware, or credential-dumping indicator detected.",
    ),
    (
        re.compile(r"(clicked\b.{0,50}\bphish|entered\b.{0,40}\b(password|credentials|mfa|code)|opened\b.{0,30}\b(\.zip|\.lnk|\.iso|\.docm))", re.I),
        "SOP-006: Suspected credential compromise or malicious phishing payload execution.",
    ),
    (
        re.compile(r"\b(data\s+exfiltration|unauthorized\s+forwarding|unauthorized\s+ssh\s+key|crowdstrike\b.{0,30}\bcritical)\b", re.I),
        "SOP-006: High-severity security compromise or EDR Critical alert.",
    ),
    (
        re.compile(r"\b(unencrypted|executive)\b.{0,40}\b(lost|stolen)\b|\b(stolen)\b.{0,40}\b(badge|laptop|macbook|iphone)\b", re.I),
        "SOP-006: Lost/stolen corporate asset or sensitive device requires immediate SOC containment.",
    ),
]

_HIGH_SECURITY_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(r"\b(mfa\s+push|unsolicited\b.{0,30}\b(mfa|okta|push)|push\s+fatigue|impossible\s+travel|tor\s+exit)\b", re.I),
        "SOP-006: Suspected account takeover attempt (MFA fatigue or anomalous sign-in).",
    ),
    (
        re.compile(r"\b(lost|stolen)\b.{0,40}\b(laptop|macbook|iphone|phone|device)\b", re.I),
        "SOP-006: Lost or stolen corporate device requires remote wipe and SOC notification.",
    ),
    (
        re.compile(r"\b(high\s+confidence\s+phish|phishing\s+campaign|smishing)\b", re.I),
        "SOP-006: Active phishing/smishing threat requires SOC escalation.",
    ),
]

_CRITICAL_OUTAGE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(r"\b(company[- ]wide|entire\s+(organization|company|building|floor|office)|all\s+(employees|staff|users)\b.{0,35}\b(down|offline|cannot|unable|blocked|failing))\b", re.I),
        "SOP-007: Widespread multi-user or site-wide service outage.",
    ),
]

_SAFETY_HARDWARE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(r"\b(swollen\s+battery|battery\b.{0,25}\b(swollen|bulging|smoking|overheating))\b", re.I),
        "SOP-003: Swollen laptop battery safety hazard requires immediate P2 High replacement.",
    ),
]


def normalize_text(text: str) -> str:
    """Clean whitespace while preserving technical tokens (error codes, paths, extensions)."""
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    return cleaned


def combine_ticket_text(subject: str, description: str) -> str:
    """Combine subject (up-weighted) and description for ML vectorization."""
    subj = normalize_text(subject)
    desc = normalize_text(description)
    # Repeat subject once so concise title keywords carry strong weight alongside description
    return f"{subj}. {subj}. {desc}".strip()


def detect_policy_overrides(subject: str, description: str) -> PolicyOverride:
    """Apply deterministic SOP-006 / SOP-007 safety & security guardrails."""
    full_text = f"{subject} {description}"

    for pattern, reason in _CRITICAL_SECURITY_PATTERNS:
        if pattern.search(full_text):
            return PolicyOverride(
                category="Security Incident",
                priority="P1 - Critical",
                team="Security Operations Center",
                auto_escalated=True,
                reason=reason,
            )

    for pattern, reason in _HIGH_SECURITY_PATTERNS:
        if pattern.search(full_text):
            return PolicyOverride(
                category="Security Incident",
                priority="P2 - High",
                team="Security Operations Center",
                auto_escalated=True,
                reason=reason,
            )

    for pattern, reason in _CRITICAL_OUTAGE_PATTERNS:
        if pattern.search(full_text):
            return PolicyOverride(
                priority="P1 - Critical",
                auto_escalated=True,
                reason=reason,
            )

    for pattern, reason in _SAFETY_HARDWARE_PATTERNS:
        if pattern.search(full_text):
            return PolicyOverride(
                category="Hardware & Endpoint",
                priority="P2 - High",
                team="Endpoint & Workplace Support",
                auto_escalated=True,
                reason=reason,
            )

    return PolicyOverride()


class PrioritySignalExtractor(BaseEstimator, TransformerMixin):
    """Domain feature transformer extracting urgency, impact, scope, and workaround cues."""

    _GROUPS: list[tuple[float, re.Pattern[str]]] = [
        # P1: Widespread outage / multi-user impact
        (
            2.5,
            re.compile(
                r"\b(company[- ]wide|entire\s+(floor|office|building|organization|company|sales|accounting)|"
                r"all\s+(employees|staff|users|wired|25|slack|deal|production)|everyone|dozens\s+of|"
                r"outage|completely\s+offline|halted|200\+|400\s+staff|board\s+(meeting|presentation)|"
                r"month[- ]end|quarter\s+close|production\s+(releases|org|down))\b",
                re.I,
            ),
        ),
        # P1: Severe active security breach / compromise
        (
            2.5,
            re.compile(
                r"\b(ransomware|readme_decrypt|\.locked|lsass\.exe|trojan|exfiltration|"
                r"unauthorized\s+(forwarding|ssh)|crowdstrike\b.{0,25}\b(critical|encoded|powershell)|"
                r"clicked\b.{0,40}\bphish|entered\b.{0,35}\b(password|mfa|code)|"
                r"opened\b.{0,25}\b(\.zip|\.lnk)|unencrypted|urgent:|snatched|stolen\s+company\s+badge)\b",
                re.I,
            ),
        ),
        # P2: Complete single-user blocker or immediate time deadline
        (
            2.0,
            re.compile(
                r"\b(cannot\s+(work|log\s*in|connect|access|send|conduct)|unable\s+to\s+(log\s*in|work)|"
                r"completely\s+(blocked|dead)|locked\s+out|will\s+not\s+power\s+on|bitlocker|"
                r"swollen|bulging|thermal\s+shutdown|crashing\s+on\s+startup|blue[- ]screened|"
                r"cracked\s+laptop\s+screen|98%\s+(full|disk)|accidentally\s+deleted|asap|"
                r"deadline|urgent|in\s+(10|15|20|30)\s+min|tomorrow\s+morning|due\s+today|before\s+release|"
                r"client\s+demo|all\s+morning|blocking\s+(urgent|sprint|monday|my))\b",
                re.I,
            ),
        ),
        # P2: High-urgency security alert / lost device
        (
            2.0,
            re.compile(
                r"\b(unsolicited\b.{0,25}\b(mfa|okta|push)|mfa\s+push|push\s+fatigue|"
                r"impossible\s+travel|stolen\s+from|lost\s+(corporate|yubikey|my\s+company)|"
                r"phishing\s+campaign|smishing|tor\s+exit|high\s+confidence\s+phish|"
                r"pii\s+spreadsheet|malicious|steal\s+cookies|quarantined\s+to\s+vlan)\b",
                re.I,
            ),
        ),
        # P3: Workaround exists / partial degradation / standard request with approval
        (
            2.0,
            re.compile(
                r"\b(works\s+(fine|normally)|workaround|in\s+the\s+meantime|web\s+works|undocked|"
                r"intermittent|flickering|slow|sync\s+conflict|not\s+resolving|stuck\s+on|"
                r"manager\s+(approved|approval)|director\s+approved|team\s+lead\s+approval|"
                r"shared\s+mailbox|license\s+request|access\s+request|did\s+not\s+(click|open|call)|"
                r"false\s+positive|403\s+app\s+not\s+assigned|clock\s+skew|screen\s+sharing|"
                r"keychain|hold\s+for\s+authentication|displaylink|privileges\.app|beyondtrust)\b",
                re.I,
            ),
        ),
        # P4: Informational question / how-to
        (
            2.5,
            re.compile(
                r"\b(how\s+do\s+i|quick\s+question|wondering|checking\s+if|what\s+are\s+the|"
                r"where\s+do\s+i|can\s+i\s+(connect|install)|do\s+i\s+need|is\s+usb\s+storage|"
                r"question\s+about|guidance|certificate\s+question|simulation)\b",
                re.I,
            ),
        ),
        # P4: Low-priority / future / ergonomic / administrative housekeeping
        (
            2.5,
            re.compile(
                r"\b(next\s+(week|month|friday|thursday)|in\s+two\s+weeks|when\s+convenient|"
                r"has\s+a\s+moment|ergonomic|vertical\s+mouse|laptop\s+stand|spare\s+usb-c\s+charger|"
                r"wired\s+usb-c\s+headset|guest\s+wi-fi\s+voucher|refresh\s+cycle|36-month|"
                r"rename\s+existing|reclaim|uninstall\s+unused|audit\s+list|offboarding|"
                r"static\s+dhcp|firewall\s+rule|personal\s+ipad|out-of-office|display\s+name|"
                r"disable\s+former|unapproved\s+third-party|static\s+local\s+admin|"
                r"unlabeled\s+usb|monitor\s+arm|cafeteria|interns|notifications\s+not\s+popping|"
                r"sms\s+otp\s+option|standing\s+desk|travel\s+loaner|permanent\s+write\s+access|"
                r"notion\s+teamspace|external\s+auditor|automapping\s+missing|marketing\s+events)\b",
                re.I,
            ),
        ),
    ]

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        rows = []
        for text in X:
            s = text or ""
            feats = []
            for weight, pattern in self._GROUPS:
                count = len(pattern.findall(s))
                feats.append(weight * min(count, 3))
            # Punctuation / urgency cues
            feats.append(1.0 if "!" in s else 0.0)
            feats.append(1.0 if "?" in s else 0.0)
            rows.append(feats)
        return np.asarray(rows, dtype=float)

