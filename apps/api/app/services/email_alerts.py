import logging
import smtplib
from datetime import datetime, timezone
from email.message import EmailMessage

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models.alert import Alert
from app.models.signal_run import SignalRun
from app.models.user import User
from app.models.watchlist import WatchlistItem
from app.schemas.signal import LABEL_TO_TITLE

logger = logging.getLogger(__name__)

COMPLIANCE_FOOTER = (
    "\n\n---\n"
    "This is educational market research and paper-trading analysis, not "
    "personalized financial advice. Do not trade solely based on these signals."
)


def _label_display(signal_label: str) -> str:
    return LABEL_TO_TITLE.get(
        signal_label, signal_label.replace("_", " ").title()
    )


def build_signal_email(signal_run: SignalRun) -> tuple[str, str]:
    confidence_pct = int(float(signal_run.confidence) * 100)
    label = _label_display(signal_run.signal_label)
    subject = f"{signal_run.symbol} — {label} — {confidence_pct}%"

    watch_only_note = ""
    if (
        signal_run.signal_label == "high_risk_no_trade"
        or signal_run.recommended_mode == "watch_only"
    ):
        watch_only_note = "\nRisk note: High risk — watch only. Paper trade blocked."

    detail_url = f"{settings.app_base_url.rstrip('/')}/signals/{signal_run.id}"

    body = (
        f"SignalOS research alert\n\n"
        f"Symbol: {signal_run.symbol}\n"
        f"Signal: {label}\n"
        f"Confidence: {confidence_pct}%\n"
        f"Final score: {signal_run.final_score}\n"
        f"Risk level: {signal_run.risk_level}\n"
        f"Mode: {signal_run.recommended_mode.replace('_', ' ')}\n\n"
        f"Why:\n{signal_run.explanation}\n"
        f"{watch_only_note}\n\n"
        f"Invalidation:\n{signal_run.invalidation_condition}\n\n"
        f"View signal: {detail_url}"
        f"{COMPLIANCE_FOOTER}"
    )
    return subject, body


def is_email_configured() -> bool:
    return bool(settings.smtp_host.strip() and settings.alert_email_from.strip())


def send_email_smtp(
    *, to: str, subject: str, body: str, html_body: str | None = None
) -> None:
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.alert_email_from.strip()
    message["To"] = to
    message.set_content(body)
    if html_body:
        message.add_alternative(html_body, subtype="html")

    host = settings.smtp_host.strip()
    port = settings.smtp_port
    user = settings.smtp_user.strip()
    password = settings.smtp_password

    if settings.smtp_use_tls:
        with smtplib.SMTP(host, port, timeout=30) as smtp:
            smtp.ehlo()
            smtp.starttls()
            smtp.ehlo()
            if user and password:
                smtp.login(user, password)
            smtp.send_message(message)
    else:
        with smtplib.SMTP(host, port, timeout=30) as smtp:
            if user and password:
                smtp.login(user, password)
            smtp.send_message(message)


def _watchlist_subscribers(db: Session, symbol: str) -> list[User]:
    return list(
        db.scalars(
            select(User)
            .join(WatchlistItem, WatchlistItem.user_id == User.id)
            .where(
                WatchlistItem.symbol == symbol,
                User.onboarding_completed.is_(True),
            )
            .distinct()
        ).all()
    )


def _alert_recipients(db: Session, symbol: str) -> list[str]:
    recipients = [user.email for user in _watchlist_subscribers(db, symbol)]
    admin_copy = settings.alert_email_to.strip()
    if admin_copy and admin_copy not in recipients:
        recipients.append(admin_copy)
    return recipients


def _create_and_send_alert(
    db: Session,
    *,
    signal_run: SignalRun,
    recipient: str,
    subject: str,
    body: str,
) -> Alert:
    if not is_email_configured():
        alert = Alert(
            signal_run_id=signal_run.id,
            channel="email",
            recipient=recipient,
            subject=subject,
            body=body,
            status="skipped",
            error_message="SMTP or ALERT_EMAIL_FROM not configured",
        )
        db.add(alert)
        db.flush()
        return alert

    alert = Alert(
        signal_run_id=signal_run.id,
        channel="email",
        recipient=recipient,
        subject=subject,
        body=body,
        status="pending",
    )
    db.add(alert)
    db.flush()

    try:
        send_email_smtp(to=recipient, subject=subject, body=body)
        alert.status = "sent"
        alert.sent_at = datetime.now(timezone.utc)
        alert.error_message = None
    except Exception as exc:
        logger.exception(
            "Failed to send alert email for signal %s to %s",
            signal_run.id,
            recipient,
        )
        alert.status = "failed"
        alert.error_message = str(exc)[:2000]

    return alert


def send_signal_alert(db: Session, signal_run: SignalRun) -> list[Alert]:
    subject, body = build_signal_email(signal_run)
    recipients = _alert_recipients(db, signal_run.symbol)

    if not recipients:
        logger.info(
            "No watchlist subscribers for %s — skipping alert",
            signal_run.symbol,
        )
        alert = Alert(
            signal_run_id=signal_run.id,
            channel="email",
            recipient="no-subscribers",
            subject=subject,
            body=body,
            status="skipped",
            error_message="No users with this symbol on watchlist",
        )
        db.add(alert)
        db.commit()
        db.refresh(alert)
        return [alert]

    alerts: list[Alert] = []
    for recipient in recipients:
        alerts.append(
            _create_and_send_alert(
                db,
                signal_run=signal_run,
                recipient=recipient,
                subject=subject,
                body=body,
            )
        )

    db.commit()
    for alert in alerts:
        db.refresh(alert)
    return alerts
