"""Tests for trainable ticket triage classification, CV evaluation, and SOP guardrails."""

from __future__ import annotations

from pathlib import Path

from app.triage.predictor import TriagePredictor
from app.triage.train import train_triage_models


def test_train_triage_models_and_metrics(tmp_path: Path):
    model_path = tmp_path / "triage_models.joblib"
    metrics_path = tmp_path / "triage_metrics.json"

    metrics = train_triage_models(
        model_output_path=model_path,
        metrics_output_path=metrics_path,
    )

    assert model_path.exists()
    assert metrics_path.exists()
    assert metrics["sample_count"] >= 150
    assert metrics["tasks"]["category"]["accuracy"] >= 0.80
    assert metrics["tasks"]["team"]["accuracy"] >= 0.80
    assert metrics["tasks"]["priority"]["accuracy"] >= 0.65


def test_triage_predictions_and_policy_guardrails(tmp_path: Path):
    model_path = tmp_path / "triage_models.joblib"
    metrics_path = tmp_path / "triage_metrics.json"
    predictor = TriagePredictor(model_path=model_path, metrics_path=metrics_path, auto_train=True)

    # 1. VPN Error 691 -> Network & VPN / Network Engineering
    vpn_pred = predictor.predict(
        "GlobalProtect VPN Error 691 authentication failed",
        "Cannot connect to GlobalProtect VPN from home after changing my AD password.",
    )
    assert vpn_pred.category == "Network & VPN"
    assert vpn_pred.team == "Network Engineering"
    assert len(vpn_pred.key_signals) > 0

    # 2. Clicked phishing link + entered credentials -> SOP-006 P1 Critical auto-escalation
    phish_pred = predictor.predict(
        "Clicked payroll phishing link and entered password",
        "I clicked a fake email link and entered my Okta password and 6-digit MFA code!",
    )
    assert phish_pred.category == "Security Incident"
    assert phish_pred.priority == "P1 - Critical"
    assert phish_pred.team == "Security Operations Center"
    assert phish_pred.auto_escalated is True
    assert phish_pred.sla_first_response == "15 minutes (24/7)"

    # 3. Swollen laptop battery -> SOP-003 P2 High safety hazard
    batt_pred = predictor.predict(
        "MacBook Pro battery swollen",
        "My laptop battery is bulging and pushing the trackpad up.",
    )
    assert batt_pred.category == "Hardware & Endpoint"
    assert batt_pred.priority == "P2 - High"
    assert batt_pred.team == "Endpoint & Workplace Support"
    assert batt_pred.auto_escalated is True

    # 4. Adobe Creative Cloud license request -> Software & Licensing
    lic_pred = predictor.predict(
        "Request Adobe Creative Cloud All Apps license",
        "Need Adobe Illustrator and Premiere Pro for marketing campaign; manager approved.",
    )
    assert lic_pred.category == "Software & Licensing"
    assert lic_pred.team == "Enterprise Applications"
