"""Train and evaluate scikit-learn ticket triage classifiers and save to models/."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import FeatureUnion, Pipeline

from app.config import MODELS_DIR, TICKETS_CSV, TRIAGE_METRICS_PATH, TRIAGE_MODEL_PATH
from app.triage.features import PrioritySignalExtractor, combine_ticket_text


def _build_classifier_pipeline(c_value: float = 4.0, include_priority_signals: bool = False) -> Pipeline:
    """Build a hybrid word + character n-gram TF-IDF + LogisticRegression pipeline."""
    transformers: list[tuple[str, Any]] = [
        (
            "word",
            TfidfVectorizer(
                ngram_range=(1, 2),
                min_df=1,
                max_df=0.95,
                sublinear_tf=True,
                stop_words="english",
                token_pattern=r"(?u)\b[a-zA-Z0-9][a-zA-Z0-9._/-]*\b",
            ),
        ),
        (
            "char",
            TfidfVectorizer(
                analyzer="char_wb",
                ngram_range=(3, 5),
                min_df=2,
                max_df=0.95,
                sublinear_tf=True,
                max_features=8000,
            ),
        ),
    ]
    if include_priority_signals:
        transformers.append(("priority_signals", PrioritySignalExtractor()))

    vectorizer = FeatureUnion(transformer_list=transformers)
    clf = LogisticRegression(
        C=c_value,
        class_weight="balanced",
        max_iter=2000,
        random_state=42,
    )
    return Pipeline([("features", vectorizer), ("clf", clf)])


def load_training_data(csv_path: Path = TICKETS_CSV) -> list[dict[str, str]]:
    """Load labeled historical tickets from CSV."""
    if not csv_path.exists():
        raise FileNotFoundError(f"Training dataset not found at {csv_path}")
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError(f"Training dataset at {csv_path} is empty")
    return rows


def train_triage_models(
    csv_path: Path = TICKETS_CSV,
    model_output_path: Path = TRIAGE_MODEL_PATH,
    metrics_output_path: Path = TRIAGE_METRICS_PATH,
) -> dict[str, Any]:
    """Train Category, Priority, and Team models, evaluate via 5-fold CV, and persist artifacts."""
    rows = load_training_data(csv_path)
    texts = [combine_ticket_text(r["subject"], r["description"]) for r in rows]

    targets: dict[str, list[str]] = {
        "category": [r["category"].strip() for r in rows],
        "priority": [r["priority"].strip() for r in rows],
        "team": [r["team"].strip() for r in rows],
    }

    trained_models: dict[str, Pipeline] = {}
    metrics_summary: dict[str, Any] = {
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "dataset_path": str(csv_path),
        "sample_count": len(rows),
        "cv_folds": 5,
        "tasks": {},
    }

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

    for task_name, labels in targets.items():
        y = np.array(labels)
        pipeline = _build_classifier_pipeline(
            c_value=4.0 if task_name != "priority" else 2.5,
            include_priority_signals=(task_name == "priority"),
        )

        # Stratified 5-fold cross-validation out-of-fold predictions
        oof_preds = cross_val_predict(pipeline, texts, y, cv=cv)
        acc = float(accuracy_score(y, oof_preds))
        macro_f1 = float(f1_score(y, oof_preds, average="macro", zero_division=0))
        weighted_f1 = float(f1_score(y, oof_preds, average="weighted", zero_division=0))
        report = classification_report(y, oof_preds, output_dict=True, zero_division=0)

        # Fit final model on all available labeled data
        pipeline.fit(texts, y)
        trained_models[task_name] = pipeline

        class_counts = {
            cls: int(np.sum(y == cls))
            for cls in sorted(set(labels))
        }
        metrics_summary["tasks"][task_name] = {
            "accuracy": round(acc, 4),
            "macro_f1": round(macro_f1, 4),
            "weighted_f1": round(weighted_f1, 4),
            "classes": sorted(set(labels)),
            "class_counts": class_counts,
            "per_class_f1": {
                cls: round(float(report[cls]["f1-score"]), 4)
                for cls in sorted(set(labels))
                if cls in report
            },
        }

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    artifact_bundle = {
        "models": trained_models,
        "metrics": metrics_summary,
        "version": "1.0.0",
    }
    joblib.dump(artifact_bundle, model_output_path)

    with metrics_output_path.open("w", encoding="utf-8") as f:
        json.dump(metrics_summary, f, indent=2)

    return metrics_summary


def main() -> None:
    metrics = train_triage_models()
    print(f"Trained triage models on {metrics['sample_count']} tickets -> {TRIAGE_MODEL_PATH}")
    for task, stats in metrics["tasks"].items():
        print(
            f"  [{task.upper():8s}] CV Accuracy: {stats['accuracy']:.1%} | "
            f"Macro-F1: {stats['macro_f1']:.1%} | Weighted-F1: {stats['weighted_f1']:.1%}"
        )


if __name__ == "__main__":
    main()
