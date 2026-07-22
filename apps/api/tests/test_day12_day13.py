"""Compliance scanner + plan gate + demo endpoint tests."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.models.portfolio import Portfolio
from app.models.user import User
from app.services.compliance import (
    COMPLIANCE_DISCLAIMER,
    find_forbidden,
    sanitize_agent_payload,
    sanitize_text,
)
from app.services.demo_portfolio import load_demo_portfolio
from app.services.entitlements import get_entitlements


def test_disclaimer_text():
    assert "not investment recommendations" in COMPLIANCE_DISCLAIMER
    assert "not personalized financial advice" in COMPLIANCE_DISCLAIMER


def test_sanitize_replaces_action_verbs_and_targets():
    text = "You should buy NVDA and sell AAPL near the price target."
    assert find_forbidden(text)
    cleaned, matches = sanitize_text(text)
    assert "buy" not in cleaned.lower()
    assert "sell" not in cleaned.lower()
    assert "price target" not in cleaned.lower()
    assert "reference level" in cleaned.lower()
    assert matches


def test_sanitize_agent_payload_logs_alert():
    db = MagicMock()
    payload = {"headline": "Trim TSLA before earnings.", "note": "ok"}
    cleaned = sanitize_agent_payload(
        db, payload, context="test", portfolio_id=uuid.uuid4()
    )
    assert cleaned is not None
    assert "trim" not in cleaned["headline"].lower()
    db.add.assert_called()
    db.flush.assert_called()


def test_demo_portfolio_has_eight_tickers():
    data = load_demo_portfolio()
    assert data["portfolio"]["position_count"] == 8
    symbols = [e["symbol"] for e in data["snapshot"]["position_evaluations"]]
    assert len(symbols) == 8
    assert "NVDA" in symbols
    assert data["snapshot"]["portfolio_agent_json"]["compliance_note"]


def test_demo_endpoint_public():
    client = TestClient(app)
    response = client.get("/v3/demo")
    assert response.status_code == 200
    body = response.json()
    assert body["portfolio"]["name"] == "SignalOS Demo Book"


def test_free_plan_gates():
    free = get_entitlements("free")
    assert free.email_digest_allowed is False
    assert free.live_agents is False
    assert free.weight_presets_allowed is False
    assert free.max_portfolios == 1
    assert free.max_positions_per_portfolio == 10
    assert free.daily_manual_refreshes == 1

    personal = get_entitlements("personal")
    assert personal.email_digest_allowed is True
    assert personal.live_agents is True
    assert personal.max_positions_per_portfolio == 50

    investor = get_entitlements("investor")
    assert investor.daily_manual_refreshes == 10
    assert investor.max_portfolios == 10

    admin = get_entitlements("free", role="admin")
    assert admin.live_agents is True
    assert admin.email_digest_allowed is True
    assert admin.max_portfolios >= 1_000_000
    assert admin.daily_manual_refreshes >= 1_000_000
    assert get_entitlements("admin").plan == "admin"


def test_weight_preset_gate_rejects_free():
    from fastapi import HTTPException

    from app.routes.portfolios import _gate_weight_preset

    user = User(
        id=uuid.uuid4(),
        email="free@example.com",
        password_hash="x",
        name="Free",
        role="retail_trader",
        plan="free",
        onboarding_completed=True,
        created_at=datetime.now(timezone.utc),
    )
    assert _gate_weight_preset(user, "balanced") == "balanced"
    try:
        _gate_weight_preset(user, "aggressive")
        assert False, "expected 403"
    except HTTPException as exc:
        assert exc.status_code == 403
