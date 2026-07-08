import smtplib
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock, patch

from app.models.alert import Alert
from app.models.signal_run import SignalRun
from app.services.email_alerts import (
    build_signal_email,
    is_email_configured,
    send_signal_alert,
)


def _signal_run() -> SignalRun:
    return SignalRun(
        id=uuid.uuid4(),
        symbol="NVDA",
        final_score=72,
        signal_label="cautious_bullish",
        confidence=Decimal("0.72"),
        explanation="Trend positive with supportive news.",
        risk_level="medium",
        invalidation_condition="Close below 50-day EMA",
        recommended_mode="paper_trade_only",
        created_at=datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc),
    )


def test_build_signal_email_subject_and_body():
    run = _signal_run()
    subject, body = build_signal_email(run)

    assert subject == "NVDA — Cautious bullish signal — 72%"
    assert "Trend positive" in body
    assert "Invalidation:" in body
    assert str(run.id) in body
    assert "personalized financial advice" in body


def test_build_signal_email_watch_only_note():
    run = _signal_run()
    run.signal_label = "high_risk_no_trade"
    run.recommended_mode = "watch_only"

    _, body = build_signal_email(run)
    assert "watch only" in body.lower()


@patch("app.services.email_alerts.settings")
def test_send_signal_alert_skipped_when_not_configured(mock_settings):
    mock_settings.alert_email_to = ""
    mock_settings.smtp_host = ""
    mock_settings.alert_email_from = ""

    db = MagicMock()
    run = _signal_run()

    alert = send_signal_alert(db, run)

    assert alert is not None
    assert alert.status == "skipped"
    db.commit.assert_called()


@patch("app.services.email_alerts.send_email_smtp")
@patch("app.services.email_alerts.is_email_configured", return_value=True)
@patch("app.services.email_alerts.settings")
def test_send_signal_alert_sent_on_success(
    mock_settings, _mock_configured, mock_send
):
    mock_settings.alert_email_to = "founder@example.com"

    db = MagicMock()
    run = _signal_run()

    def refresh_side_effect(alert):
        if alert.id is None:
            alert.id = uuid.uuid4()
        alert.created_at = datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc)

    db.refresh.side_effect = refresh_side_effect

    alert = send_signal_alert(db, run)

    mock_send.assert_called_once()
    assert alert.status == "sent"
    assert alert.sent_at is not None


@patch(
    "app.services.email_alerts.send_email_smtp",
    side_effect=smtplib.SMTPException("auth failed"),
)
@patch("app.services.email_alerts.is_email_configured", return_value=True)
@patch("app.services.email_alerts.settings")
def test_send_signal_alert_failed_on_smtp_error(
    mock_settings, _mock_configured, _mock_send
):
    mock_settings.alert_email_to = "founder@example.com"

    db = MagicMock()
    run = _signal_run()
    db.refresh.side_effect = lambda alert: None

    alert = send_signal_alert(db, run)

    assert alert.status == "failed"
    assert alert.error_message is not None


def test_is_email_configured_requires_core_fields():
    with patch("app.services.email_alerts.settings") as mock_settings:
        mock_settings.alert_email_to = "a@b.com"
        mock_settings.smtp_host = "smtp.example.com"
        mock_settings.alert_email_from = "from@example.com"
        assert is_email_configured() is True

        mock_settings.smtp_host = ""
        assert is_email_configured() is False


def test_admin_alerts_endpoint():
    from fastapi.testclient import TestClient

    from app.db import get_db
    from app.main import app

    alert = Alert(
        id=uuid.uuid4(),
        signal_run_id=uuid.uuid4(),
        channel="email",
        recipient="founder@example.com",
        subject="NVDA — Cautious bullish signal — 72%",
        body="test",
        status="sent",
        sent_at=datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc),
        created_at=datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc),
    )
    run = SignalRun(
        id=alert.signal_run_id,
        symbol="NVDA",
        final_score=72,
        signal_label="cautious_bullish",
        confidence=Decimal("0.72"),
        explanation="test",
        risk_level="medium",
        invalidation_condition="test",
        recommended_mode="paper_trade_only",
        created_at=datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc),
    )

    db = MagicMock()
    db.scalars.return_value.all.side_effect = [[alert], [run]]

    def override_get_db():
        yield db

    client = TestClient(app)
    app.dependency_overrides[get_db] = override_get_db
    try:
        response = client.get("/admin/alerts")
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 1
        assert data["items"][0]["symbol"] == "NVDA"
        assert data["items"][0]["status"] == "sent"
    finally:
        app.dependency_overrides.clear()
