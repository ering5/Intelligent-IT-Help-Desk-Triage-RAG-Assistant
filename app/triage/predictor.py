"""Load trained triage classifiers and produce explainable ticket predictions."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np

from app.config import (
    CATEGORY_TO_TEAM,
    SLA_POLICY,
    TRIAGE_METRICS_PATH,
    TRIAGE_MODEL_PATH,
)
from app.schemas import ClassProbability, TriagePrediction
from app.triage.features import combine_ticket_text, detect_policy_overrides
from app.triage.train import train_triage_models


class TriagePredictor:
    """Predicts category, priority, routing team, SLA, and explainable signals."""

    def __init__(
        self,
        model_path: Path = TRIAGE_MODEL_PATH,
        metrics_path: Path = TRIAGE_METRICS_PATH,
        auto_train: bool = True,
    ) -> None:
        self.model_path = model_path
        self.metrics_path = metrics_path
        self.models: dict[str, Any] = {}
        self.metrics: dict[str, Any] = {}
        self._load_or_train(auto_train=auto_train)

    def _load_or_train(self, auto_train: bool = True) -> None:
        if not self.model_path.exists():
            if not auto_train:
                raise FileNotFoundError(f"Triage model artifact missing: {self.model_path}")
            train_triage_models(model_output_path=self.model_path, metrics_output_path=self.metrics_path)

        bundle = joblib.load(self.model_path)
        self.models = bundle["models"]
        self.metrics = bundle.get("metrics", {})
        if not self.metrics and self.metrics_path.exists():
            self.metrics = json.loads(self.metrics_path.read_text(encoding="utf-8"))

    def reload(self) -> dict[str, Any]:
        """Retrain models from disk and reload into memory."""
        metrics = train_triage_models(model_output_path=self.model_path, metrics_output_path=self.metrics_path)
        self._load_or_train(auto_train=False)
        return metrics

    @property
    def is_loaded(self) -> bool:
        return bool(self.models)

    @staticmethod
    def _top_k_probs(pipeline: Any, text: str, k: int = 3) -> list[ClassProbability]:
        probs = pipeline.predict_proba([text])[0]
        classes = pipeline.classes_
        order = np.argsort(probs)[::-1][:k]
        return [
            ClassProbability(label=str(classes[idx]), confidence=round(float(probs[idx]), 4))
            for idx in order
        ]

    @staticmethod
    def _extract_word_signals(pipeline: Any, text: str, predicted_label: str, top_n: int = 6) -> list[str]:
        """Compute highest-contributing word n-grams for the predicted class."""
        try:
            union = pipeline.named_steps["features"]
            clf = pipeline.named_steps["clf"]
            word_vec = dict(union.transformer_list)["word"]
            word_matrix = word_vec.transform([text])
            n_word_features = word_matrix.shape[1]

            class_idx = int(np.where(clf.classes_ == predicted_label)[0][0])
            word_coefs = clf.coef_[class_idx, :n_word_features]
            feature_names = word_vec.get_feature_names_out()

            contributions: list[tuple[float, str]] = []
            coo = word_matrix.tocoo()
            for col, val in zip(coo.col, coo.data):
                score = float(val * word_coefs[col])
                if score > 0:
                    contributions.append((score, str(feature_names[col])))

            contributions.sort(key=lambda item: item[0], reverse=True)
            seen: set[str] = set()
            signals: list[str] = []
            for _, term in contributions:
                if term not in seen and len(term) > 1:
                    seen.add(term)
                    signals.append(term)
                if len(signals) >= top_n:
                    break
            return signals
        except Exception:
            return []

    def predict(self, subject: str, description: str) -> TriagePrediction:
        """Predict ticket triage attributes and apply SOP-006/007 guardrails."""
        combined = combine_ticket_text(subject, description)

        cat_top = self._top_k_probs(self.models["category"], combined, k=3)
        prio_top = self._top_k_probs(self.models["priority"], combined, k=4)
        team_top = self._top_k_probs(self.models["team"], combined, k=3)

        category = cat_top[0].label
        category_conf = cat_top[0].confidence
        priority = prio_top[0].label
        priority_conf = prio_top[0].confidence
        team = team_top[0].label
        team_conf = team_top[0].confidence

        # Keep team consistent with category when team confidence is low
        if team_conf < 0.45 and category in CATEGORY_TO_TEAM:
            team = CATEGORY_TO_TEAM[category]

        # Apply deterministic SOP-006 / SOP-007 safety and security escalation guardrails
        override = detect_policy_overrides(subject, description)
        auto_escalated = override.auto_escalated
        escalation_reason = override.reason

        if override.category:
            category = override.category
            category_conf = max(category_conf, 0.96)
        if override.priority:
            # Never downgrade an already-P1 ticket to P2
            if not (priority == "P1 - Critical" and override.priority == "P2 - High"):
                priority = override.priority
                priority_conf = max(priority_conf, 0.95)
        if override.team:
            team = override.team
            team_conf = max(team_conf, 0.96)

        if priority == "P1 - Critical" and not auto_escalated:
            auto_escalated = True
            escalation_reason = "SOP-007: P1 Critical priority triggers automatic major-incident escalation."

        sla = SLA_POLICY.get(priority, SLA_POLICY["P3 - Medium"])
        signals = self._extract_word_signals(self.models["category"], combined, category, top_n=6)

        return TriagePrediction(
            category=category,
            category_confidence=round(category_conf, 4),
            category_top_k=cat_top,
            priority=priority,
            priority_confidence=round(priority_conf, 4),
            priority_top_k=prio_top,
            team=team,
            team_confidence=round(team_conf, 4),
            sla_first_response=sla["first_response"],
            sla_resolution=sla["resolution"],
            escalation_channel=sla["escalation_channel"],
            auto_escalated=auto_escalated,
            escalation_reason=escalation_reason,
            key_signals=signals,
        )
