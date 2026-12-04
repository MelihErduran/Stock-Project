"""TradingView webhook auth: fails closed when no secret is configured."""

from unittest.mock import patch

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.config import Settings, settings
from app.dependencies.webhook_auth import verify_tradingview_secret
from app.main import app

VALID_PAYLOAD = {
    "symbol": "NVDA",
    "timeframe": "1D",
    "signal": "bullish",
    "technical_score": 78,
    "trend_score": 1,
    "momentum_score": 1,
    "volume_score": 1,
    "relative_volume": 2.4,
    "bar_time": "2026-07-29T12:00:00Z",
}


def test_no_builtin_default_secret():
    # The source is public, so any built-in default would be a known secret.
    assert Settings.model_fields["tradingview_webhook_secret"].default == ""


@pytest.mark.parametrize("configured", ["", "   "])
def test_rejects_every_request_when_secret_not_configured(configured):
    with patch.object(settings, "tradingview_webhook_secret", configured):
        with pytest.raises(HTTPException) as exc:
            verify_tradingview_secret(
                x_webhook_secret="dev-secret-change-me", secret=None
            )
    assert exc.value.status_code == 503


@patch.object(settings, "tradingview_webhook_secret", "")
def test_route_rejects_old_default_secret_when_unconfigured():
    client = TestClient(app)
    response = client.post(
        "/webhooks/tradingview?secret=dev-secret-change-me",
        json=VALID_PAYLOAD,
    )
    assert response.status_code == 503


@patch.object(settings, "tradingview_webhook_secret", "configured-secret")
def test_rejects_missing_secret():
    with pytest.raises(HTTPException) as exc:
        verify_tradingview_secret(x_webhook_secret=None, secret=None)
    assert exc.value.status_code == 401


@patch.object(settings, "tradingview_webhook_secret", "configured-secret")
def test_rejects_wrong_secret():
    with pytest.raises(HTTPException) as exc:
        verify_tradingview_secret(
            x_webhook_secret="dev-secret-change-me", secret=None
        )
    assert exc.value.status_code == 401


@patch.object(settings, "tradingview_webhook_secret", "configured-secret")
def test_accepts_configured_secret_in_header_or_query():
    verify_tradingview_secret(x_webhook_secret="configured-secret", secret=None)
    verify_tradingview_secret(x_webhook_secret=None, secret="configured-secret")
