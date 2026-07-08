import smtplib
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock, patch

from app.models.alert import Alert
from app.models.signal_run import SignalRun
from app.models.user import User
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
    mock_settings.smtp_host = ""
    mock_settings.alert_email_from = ""
    mock_settings.alert_email_to = ""

    db = MagicMock()
    db.scalars.return_value.all.return_value = [
        User(
            id=uuid.uuid4(),
            email="beta@example.com",
            password_hash="hash",
            name="Beta",
            role="retail_trader",
            plan="beta",
            onboarding_completed=True,
            created_at=datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc),
        )
    ]
    run = _signal_run()

    alerts = send_signal_alert(db, run)

    assert len(alerts) == 1
    assert alerts[0].status == "skipped"
    db.commit.assert_called()


@patch("app.services.email_alerts.send_email_smtp")
@patch("app.services.email_alerts.is_email_configured", return_value=True)
@patch("app.services.email_alerts.settings")
def test_send_signal_alert_sent_to_watchlist_users(
    mock_settings, _mock_configured, mock_send
):
    mock_settings.alert_email_to = ""

    db = MagicMock()
    db.scalars.return_value.all.return_value = [
        User(
            id=uuid.uuid4(),
            email="beta@example.com",
            password_hash="hash",
            name="Beta",
            role="retail_trader",
            plan="beta",
            onboarding_completed=True,
            created_at=datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc),
        )
    ]
    run = _signal_run()

    def refresh_side_effect(alert):
        if alert.id is None:
            alert.id = uuid.uuid4()
        alert.created_at = datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc)

    db.refresh.side_effect = refresh_side_effect

    alerts = send_signal_alert(db, run)

    mock_send.assert_called_once()
    assert alerts[0].status == "sent"
    assert alerts[0].recipient == "beta@example.com"


@patch("app.services.email_alerts.send_email_smtp")
@patch("app.services.email_alerts.is_email_configured", return_value=True)
@patch("app.services.email_alerts.settings")
def test_send_signal_alert_includes_admin_copy(
    mock_settings, _mock_configured, mock_send
):
    mock_settings.alert_email_to = "founder@example.com"

    db = MagicMock()
    db.scalars.return_value.all.return_value = [
        User(
            id=uuid.uuid4(),
            email="beta@example.com",
            password_hash="hash",
            name="Beta",
            role="retail_trader",
            plan="beta",
            onboarding_completed=True,
            created_at=datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc),
        )
    ]
    run = _signal_run()
    db.refresh.side_effect = lambda alert: None

    alerts = send_signal_alert(db, run)

    assert mock_send.call_count == 2
    recipients = {alert.recipient for alert in alerts}
    assert recipients == {"beta@example.com", "founder@example.com"}


@patch(
    "app.services.email_alerts.send_email_smtp",
    side_effect=smtplib.SMTPException("auth failed"),
)
@patch("app.services.email_alerts.is_email_configured", return_value=True)
@patch("app.services.email_alerts.settings")
def test_send_signal_alert_failed_on_smtp_error(
    mock_settings, _mock_configured, _mock_send
):
    mock_settings.alert_email_to = ""

    db = MagicMock()
    db.scalars.return_value.all.return_value = [
        User(
            id=uuid.uuid4(),
            email="beta@example.com",
            password_hash="hash",
            name="Beta",
            role="retail_trader",
            plan="beta",
            onboarding_completed=True,
            created_at=datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc),
        )
    ]
    run = _signal_run()
    db.refresh.side_effect = lambda alert: None

    alerts = send_signal_alert(db, run)

    assert alerts[0].status == "failed"
    assert alerts[0].error_message is not None


def test_is_email_configured_requires_smtp_and_from():
    with patch("app.services.email_alerts.settings") as mock_settings:
        mock_settings.smtp_host = "smtp.example.com"
        mock_settings.alert_email_from = "from@example.com"
        assert is_email_configured() is True

        mock_settings.smtp_host = ""
        assert is_email_configured() is False


@patch("app.services.email_alerts._alert_recipients", return_value=[])
def test_send_signal_alert_skipped_without_subscribers(_mock_recipients):
    db = MagicMock()
    run = _signal_run()
    db.refresh.side_effect = lambda alert: None

    alerts = send_signal_alert(db, run)

    assert len(alerts) == 1
    assert alerts[0].status == "skipped"
    assert alerts[0].recipient == "no-subscribers"


from app.db import get_db
from app.main import app


def test_admin_alerts_endpoint(admin_client):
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

    app.dependency_overrides[get_db] = override_get_db
    try:
        response = admin_client.get("/admin/alerts")
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 1
        assert data["items"][0]["symbol"] == "NVDA"
        assert data["items"][0]["status"] == "sent"
    finally:
        app.dependency_overrides.clear()
