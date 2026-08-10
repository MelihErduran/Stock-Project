"""Morning portfolio digest — render, eligibility, send, retry, preview."""

from __future__ import annotations

import html
import logging
import re
import uuid
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.models.alert import Alert
from app.models.portfolio import Portfolio
from app.models.portfolio_snapshot import PortfolioSnapshot
from app.models.user import User
from app.services.compliance import COMPLIANCE_DISCLAIMER
from app.services.entitlements import get_entitlements
from app.services.flag_labels import flag_label
from app.services.portfolio_evaluator import et_today

logger = logging.getLogger(__name__)

DIGEST_KIND = "morning_digest"
DIGEST_COMPLIANCE = COMPLIANCE_DISCLAIMER
TEMPLATE_PATH = Path(__file__).resolve().parents[1] / "templates" / "morning_digest.html"
ATTENTION_TOP_N = 5
CHANGED_TOP_N = 3


@dataclass(frozen=True)
class DigestAttentionItem:
    symbol: str
    change: str


@dataclass(frozen=True)
class DigestWatchItem:
    symbol: str
    reason: str
    attention_score: int


@dataclass(frozen=True)
class DigestBriefVisual:
    """Structured fields for rich PDF (and other) renderers."""

    portfolio_name: str
    date_label: str
    total_value: str
    day_pnl: str
    day_pnl_pct: str
    day_pnl_tone: str  # "up" | "down" | "flat"
    verdict: str
    headline: str
    what_changed: str
    attention_items: tuple[DigestAttentionItem, ...]
    risk_flags: tuple[str, ...]
    watch_items: tuple[DigestWatchItem, ...]
    dashboard_url: str
    compliance: str


@dataclass(frozen=True)
class DigestContent:
    subject: str
    text_body: str
    html_body: str
    portfolio_id: uuid.UUID
    snapshot_id: uuid.UUID
    local_date: date
    idempotency_key: str
    visual: DigestBriefVisual | None = None


@dataclass(frozen=True)
class DigestRunResult:
    sent: int
    skipped: int
    failed: int
    retried: int


def _escape(value: object) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def _money(value: object) -> str:
    try:
        num = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return "—"
    return f"${num:,.2f}"


def _signed_money(value: object) -> str:
    try:
        num = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return "—"
    sign = "+" if num > 0 else ""
    return f"{sign}{_money(num)}"


def _pct(value: object) -> str:
    try:
        num = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return "—"
    sign = "+" if num > 0 else ""
    return f"{sign}{num:.2f}%"


def _pnl_tone(value: object) -> str:
    try:
        num = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return "flat"
    if num > 0:
        return "up"
    if num < 0:
        return "down"
    return "flat"


def _pnl_color(value: object) -> str:
    tone = _pnl_tone(value)
    if tone == "up":
        return "#059669"
    if tone == "down":
        return "#dc2626"
    return "#71717a"


def _verdict_colors(verdict: str) -> tuple[str, str]:
    if verdict == "steady":
        return "#d1fae5", "#065f46"
    if verdict == "attention_needed":
        return "#fee2e2", "#991b1b"
    return "#fef3c7", "#92400e"


def portfolio_local_now(
    portfolio: Portfolio, *, now: datetime | None = None
) -> datetime:
    now_utc = now or datetime.now(timezone.utc)
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=timezone.utc)
    try:
        tz = ZoneInfo(portfolio.timezone or "America/New_York")
    except ZoneInfoNotFoundError:
        tz = ZoneInfo("America/New_York")
    return now_utc.astimezone(tz)


def is_digest_hour(
    portfolio: Portfolio, *, now: datetime | None = None
) -> bool:
    local = portfolio_local_now(portfolio, now=now)
    return local.hour == int(portfolio.email_digest_hour)


def digest_local_date(
    portfolio: Portfolio, *, now: datetime | None = None
) -> date:
    return portfolio_local_now(portfolio, now=now).date()


def digest_idempotency_key(
    *,
    portfolio_id,
    snapshot_id,
    local_date: date,
) -> str:
    return f"morning_digest:{portfolio_id}:{snapshot_id}:{local_date.isoformat()}"


def _latest_today_snapshot(
    db: Session, *, portfolio_id, snapshot_date: date
) -> PortfolioSnapshot | None:
    return db.scalar(
        select(PortfolioSnapshot)
        .where(
            PortfolioSnapshot.portfolio_id == portfolio_id,
            PortfolioSnapshot.snapshot_date == snapshot_date,
            PortfolioSnapshot.status.in_(("done", "partial")),
        )
        .options(selectinload(PortfolioSnapshot.position_evaluations))
        .order_by(PortfolioSnapshot.revision.desc())
        .limit(1)
    )


def _fill_template(template: str, values: dict[str, str]) -> str:
    out = template
    for key, value in values.items():
        out = out.replace(f"{{{{{key}}}}}", value)
    # Drop any leftover placeholders
    return re.sub(r"\{\{[a-z_]+\}\}", "", out)


def build_morning_digest(
    *,
    portfolio: Portfolio,
    snapshot: PortfolioSnapshot,
    local_date: date,
) -> DigestContent:
    agent = snapshot.portfolio_agent_json or {}
    metrics = snapshot.metrics_json or {}
    verdict = str(agent.get("verdict") or "mixed")
    headline = str(agent.get("headline") or "Daily portfolio research brief.")
    flags = [str(f) for f in (metrics.get("flags") or []) if f]
    evaluations = [
        e
        for e in snapshot.position_evaluations
        if e.status == "done"
    ]
    evaluations.sort(
        key=lambda e: (e.attention_score or 0),
        reverse=True,
    )

    changed = [
        e
        for e in evaluations
        if e.bias_change_5d or e.bias_change_1d or (e.new_risk_flags or [])
    ][:CHANGED_TOP_N]
    watch = [
        e for e in evaluations if (e.attention_score or 0) >= 5
    ][:ATTENTION_TOP_N]
    if not watch:
        watch = evaluations[: min(3, len(evaluations))]

    date_label = f"{local_date.strftime('%b')} {local_date.day}"

    subject = f"Your portfolio brief — {date_label}, {portfolio.name}"
    dashboard_url = f"{settings.app_base_url.rstrip('/')}/v3/dashboard"
    what_changed = headline
    if changed:
        bits = []
        for e in changed:
            change = e.bias_change_5d or e.bias_change_1d or "attention"
            bits.append(f"{e.symbol}: {change}")
        what_changed = f"{headline} Top moves: " + "; ".join(bits)

    attention_rows_html = ""
    for e in changed:
        change = e.bias_change_5d or e.bias_change_1d or "updated"
        attention_rows_html += (
            f'<div style="margin-top:6px;font-size:13px;color:#52525b;">'
            f"<strong>{_escape(e.symbol)}</strong> — {_escape(change)}"
            f"</div>"
        )
    if not attention_rows_html:
        attention_rows_html = (
            '<div style="margin-top:6px;font-size:13px;color:#a1a1aa;">'
            "No significant bias changes since yesterday.</div>"
        )

    if flags:
        flag_chips = "".join(
            (
                '<span style="display:inline-block;margin:0 6px 6px 0;padding:3px 8px;'
                "border-radius:999px;background:#fffbeb;color:#92400e;font-size:11px;"
                f'font-weight:600;">{_escape(flag_label(f))}</span>'
            )
            for f in flags
        )
    else:
        flag_chips = (
            '<span style="font-size:13px;color:#a1a1aa;">No portfolio-wide flags.</span>'
        )

    watch_rows_html = ""
    for e in watch:
        reason = e.card_summary or (
            f"Attention {e.attention_score}" if e.attention_score else "On watch"
        )
        watch_rows_html += (
            f'<div style="margin-top:8px;padding:10px 12px;border:1px solid #f4f4f5;'
            f'border-radius:8px;">'
            f'<div style="font-weight:600;font-size:14px;">{_escape(e.symbol)}'
            f' <span style="font-weight:400;color:#71717a;">'
            f"attn {e.attention_score or 0}</span></div>"
            f'<div style="margin-top:4px;font-size:13px;color:#52525b;line-height:1.4;">'
            f"{_escape(reason)}</div></div>"
        )
    if not watch_rows_html:
        watch_rows_html = (
            '<div style="margin-top:8px;font-size:13px;color:#a1a1aa;">'
            "No positions flagged for elevated attention.</div>"
        )

    verdict_bg, verdict_fg = _verdict_colors(verdict)
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    html_body = _fill_template(
        template,
        {
            "subject": _escape(subject),
            "portfolio_name": _escape(portfolio.name),
            "date_label": _escape(date_label),
            "total_value": _escape(_money(snapshot.total_value)),
            "day_pnl": _escape(_signed_money(snapshot.day_pnl)),
            "day_pnl_pct": _escape(_pct(snapshot.day_pnl_pct)),
            "day_pnl_color": _pnl_color(snapshot.day_pnl),
            "verdict": _escape(verdict.replace("_", " ")),
            "verdict_bg": verdict_bg,
            "verdict_fg": verdict_fg,
            "headline": _escape(headline),
            "what_changed": _escape(what_changed),
            "attention_rows": attention_rows_html,
            "flag_chips": flag_chips,
            "watch_rows": watch_rows_html,
            "dashboard_url": _escape(dashboard_url),
            "compliance": _escape(DIGEST_COMPLIANCE),
        },
    )

    text_lines = [
        f"SignalOS — {portfolio.name}",
        f"Your portfolio brief — {date_label}",
        "",
        f"At a glance: {_money(snapshot.total_value)}",
        f"Day P/L: {_signed_money(snapshot.day_pnl)} ({_pct(snapshot.day_pnl_pct)})",
        f"Verdict: {verdict.replace('_', ' ')} — {headline}",
        "",
        "What changed since yesterday:",
        what_changed,
        "",
        "Risk flags:",
        (", ".join(flag_label(f) for f in flags) if flags else "None"),
        "",
        "Positions to watch:",
    ]
    for e in watch:
        reason = e.card_summary or f"attention {e.attention_score or 0}"
        text_lines.append(f"- {e.symbol}: {reason}")
    if not watch:
        text_lines.append("- None")
    text_lines.extend(
        [
            "",
            f"Full report: {dashboard_url}",
            "",
            "---",
            DIGEST_COMPLIANCE,
        ]
    )
    text_body = "\n".join(text_lines)

    attention_items = tuple(
        DigestAttentionItem(
            symbol=e.symbol,
            change=e.bias_change_5d or e.bias_change_1d or "updated",
        )
        for e in changed
    )
    watch_items = tuple(
        DigestWatchItem(
            symbol=e.symbol,
            reason=e.card_summary
            or (f"Attention {e.attention_score}" if e.attention_score else "On watch"),
            attention_score=int(e.attention_score or 0),
        )
        for e in watch
    )
    visual = DigestBriefVisual(
        portfolio_name=portfolio.name,
        date_label=date_label,
        total_value=_money(snapshot.total_value),
        day_pnl=_signed_money(snapshot.day_pnl),
        day_pnl_pct=_pct(snapshot.day_pnl_pct),
        day_pnl_tone=_pnl_tone(snapshot.day_pnl),
        verdict=verdict.replace("_", " "),
        headline=headline,
        what_changed=what_changed,
        attention_items=attention_items,
        risk_flags=tuple(flag_label(f) for f in flags),
        watch_items=watch_items,
        dashboard_url=dashboard_url,
        compliance=DIGEST_COMPLIANCE,
    )

    return DigestContent(
        subject=subject,
        text_body=text_body,
        html_body=html_body,
        portfolio_id=portfolio.id,
        snapshot_id=snapshot.id,
        local_date=local_date,
        idempotency_key=digest_idempotency_key(
            portfolio_id=portfolio.id,
            snapshot_id=snapshot.id,
            local_date=local_date,
        ),
        visual=visual,
    )


def preview_morning_digest(
    db: Session,
    *,
    portfolio: Portfolio,
    now: datetime | None = None,
) -> DigestContent | None:
    """Build today's would-be digest without sending. Returns None if no snapshot."""
    snap = _latest_today_snapshot(
        db, portfolio_id=portfolio.id, snapshot_date=et_today()
    )
    if snap is None:
        # Fall back to most recent completed snapshot for preview UX
        snap = db.scalar(
            select(PortfolioSnapshot)
            .where(
                PortfolioSnapshot.portfolio_id == portfolio.id,
                PortfolioSnapshot.status.in_(("done", "partial")),
            )
            .options(selectinload(PortfolioSnapshot.position_evaluations))
            .order_by(
                PortfolioSnapshot.snapshot_date.desc(),
                PortfolioSnapshot.revision.desc(),
            )
            .limit(1)
        )
    if snap is None:
        return None
    local_date = digest_local_date(portfolio, now=now)
    return build_morning_digest(
        portfolio=portfolio, snapshot=snap, local_date=local_date
    )


def _existing_digest(db: Session, idempotency_key: str) -> Alert | None:
    return db.scalar(
        select(Alert).where(Alert.idempotency_key == idempotency_key)
    )


def _deliver_digest(
    db: Session,
    *,
    user: User,
    portfolio: Portfolio,
    content: DigestContent,
    existing: Alert | None = None,
) -> Alert:
    from app.services.email_alerts import is_email_configured, send_email_smtp

    alert = existing
    if alert is None:
        alert = Alert(
            kind=DIGEST_KIND,
            portfolio_id=portfolio.id,
            snapshot_id=content.snapshot_id,
            idempotency_key=content.idempotency_key,
            channel="email",
            recipient=user.email,
            subject=content.subject,
            body=content.text_body,
            status="pending",
            attempt_count=0,
        )
        db.add(alert)
        db.flush()

    alert.attempt_count = int(alert.attempt_count or 0) + 1
    alert.subject = content.subject
    alert.body = content.text_body

    if not is_email_configured():
        alert.status = "skipped"
        alert.error_message = "SMTP or ALERT_EMAIL_FROM not configured"
        db.commit()
        db.refresh(alert)
        return alert

    try:
        send_email_smtp(
            to=user.email,
            subject=content.subject,
            body=content.text_body,
            html_body=content.html_body,
        )
        alert.status = "sent"
        alert.sent_at = datetime.now(timezone.utc)
        alert.error_message = None
    except Exception as exc:
        logger.exception(
            "morning digest failed portfolio=%s recipient=%s",
            portfolio.id,
            user.email,
        )
        alert.status = "failed"
        alert.error_message = str(exc)[:2000]

    db.commit()
    db.refresh(alert)
    return alert


def send_digest_for_portfolio(
    db: Session,
    *,
    portfolio: Portfolio,
    user: User,
    now: datetime | None = None,
    force: bool = False,
) -> Alert | None:
    ents = get_entitlements(user.plan, role=user.role)
    if not ents.email_digest_allowed:
        return None
    if not portfolio.email_digest_enabled and not force:
        return None
    if not force and not is_digest_hour(portfolio, now=now):
        return None

    snap = _latest_today_snapshot(
        db, portfolio_id=portfolio.id, snapshot_date=et_today()
    )
    if snap is None:
        logger.info(
            "digest skip portfolio=%s — no done snapshot for ET today",
            portfolio.id,
        )
        return None

    local_date = digest_local_date(portfolio, now=now)
    content = build_morning_digest(
        portfolio=portfolio, snapshot=snap, local_date=local_date
    )
    existing = _existing_digest(db, content.idempotency_key)
    if existing is not None and existing.status in {"sent", "skipped"} and not force:
        return existing
    if (
        existing is not None
        and existing.status == "failed"
        and int(existing.attempt_count or 0) >= 2
        and not force
    ):
        return existing

    return _deliver_digest(
        db,
        user=user,
        portfolio=portfolio,
        content=content,
        existing=existing if existing and existing.status == "failed" else None,
    )


def retry_failed_digests(
    db: Session, *, now: datetime | None = None
) -> int:
    """Retry once for digests that failed in the last 36 hours with attempt_count == 1."""
    cutoff = (now or datetime.now(timezone.utc)) - timedelta(hours=36)
    failed = db.scalars(
        select(Alert)
        .where(
            Alert.kind == DIGEST_KIND,
            Alert.status == "failed",
            Alert.attempt_count == 1,
            Alert.created_at >= cutoff,
        )
        .limit(100)
    ).all()
    retried = 0
    for alert in failed:
        if alert.portfolio_id is None:
            continue
        portfolio = db.scalar(
            select(Portfolio)
            .where(Portfolio.id == alert.portfolio_id)
            .options(selectinload(Portfolio.user), selectinload(Portfolio.positions))
        )
        if portfolio is None or portfolio.user is None:
            continue
        snap = None
        if alert.snapshot_id:
            snap = db.scalar(
                select(PortfolioSnapshot)
                .where(PortfolioSnapshot.id == alert.snapshot_id)
                .options(selectinload(PortfolioSnapshot.position_evaluations))
            )
        if snap is None:
            continue
        local_date = digest_local_date(portfolio, now=now)
        content = build_morning_digest(
            portfolio=portfolio, snapshot=snap, local_date=local_date
        )
        # Preserve original idempotency key on the failed alert
        content = replace(
            content,
            idempotency_key=alert.idempotency_key or content.idempotency_key,
        )
        _deliver_digest(
            db,
            user=portfolio.user,
            portfolio=portfolio,
            content=content,
            existing=alert,
        )
        retried += 1
    return retried


def run_hourly_digests(
    db: Session, *, now: datetime | None = None
) -> DigestRunResult:
    """Hourly cron: send eligible digests, then retry once-failed deliveries."""
    portfolios = db.scalars(
        select(Portfolio)
        .where(Portfolio.email_digest_enabled.is_(True))
        .options(selectinload(Portfolio.user), selectinload(Portfolio.positions))
    ).all()

    sent = skipped = failed = 0
    for portfolio in portfolios:
        user = portfolio.user
        if user is None:
            skipped += 1
            continue
        if not get_entitlements(user.plan, role=user.role).email_digest_allowed:
            skipped += 1
            continue
        if not is_digest_hour(portfolio, now=now):
            skipped += 1
            continue
        alert = send_digest_for_portfolio(
            db, portfolio=portfolio, user=user, now=now
        )
        if alert is None:
            skipped += 1
        elif alert.status == "sent":
            sent += 1
        elif alert.status == "failed":
            failed += 1
        else:
            skipped += 1

    retried = retry_failed_digests(db, now=now)
    return DigestRunResult(
        sent=sent, skipped=skipped, failed=failed, retried=retried
    )


def list_recent_digest_failures(
    db: Session, *, user_id, days: int = 7
) -> list[Alert]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    return list(
        db.scalars(
            select(Alert)
            .join(Portfolio, Alert.portfolio_id == Portfolio.id)
            .where(
                Portfolio.user_id == user_id,
                Alert.kind == DIGEST_KIND,
                Alert.status == "failed",
                Alert.created_at >= cutoff,
            )
            .order_by(Alert.created_at.desc())
            .limit(20)
        ).all()
    )
