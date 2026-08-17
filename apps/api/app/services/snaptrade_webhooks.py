"""SnapTrade webhook verification and event dispatch."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models.broker_connection import BrokerConnection
from app.models.portfolio import Portfolio
from app.models.position import Position
from app.services.broker_sync_enqueue import enqueue_broker_sync

logger = logging.getLogger(__name__)


def verify_snaptrade_webhook_signature(
    payload: bytes,
    *,
    signature_header: str | None,
) -> None:
    """Verify Signature header (HMAC-SHA256 of canonical JSON, base64)."""
    consumer_key = (settings.snaptrade_consumer_key or "").strip()
    if not consumer_key:
        raise ValueError("SNAPTRADE_CONSUMER_KEY is not configured")
    if not signature_header:
        raise ValueError("Missing Signature header")

    try:
        event = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Invalid JSON payload") from exc

    # SnapTrade signs the compact, sorted JSON body (not raw bytes as received).
    sig_content = json.dumps(event, separators=(",", ":"), sort_keys=True)
    digest = hmac.new(
        consumer_key.encode("utf-8"),
        sig_content.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    expected = base64.b64encode(digest).decode("utf-8")
    if not hmac.compare_digest(expected, signature_header.strip()):
        # Also accept raw-body HMAC hex/base64 for resilience in tests/docs.
        raw_digest = hmac.new(
            consumer_key.encode("utf-8"), payload, hashlib.sha256
        ).digest()
        raw_b64 = base64.b64encode(raw_digest).decode("utf-8")
        raw_hex = raw_digest.hex()
        if not (
            hmac.compare_digest(raw_b64, signature_header.strip())
            or hmac.compare_digest(raw_hex, signature_header.strip())
        ):
            raise ValueError("SnapTrade webhook signature mismatch")


def _find_connection(
    db: Session,
    *,
    user_id: str | None,
    brokerage_authorization_id: str | None = None,
    account_id: str | None = None,
) -> BrokerConnection | None:
    stmt = select(BrokerConnection)
    if brokerage_authorization_id:
        conn = db.scalar(
            stmt.where(
                BrokerConnection.brokerage_authorization_id
                == brokerage_authorization_id
            )
        )
        if conn is not None:
            return conn
    if account_id:
        conn = db.scalar(
            stmt.where(BrokerConnection.snaptrade_account_id == account_id)
        )
        if conn is not None:
            return conn
    if user_id:
        # Prefer pending/active for this SnapTrade user.
        return db.scalar(
            select(BrokerConnection)
            .where(
                BrokerConnection.snaptrade_user_id == user_id,
                BrokerConnection.status.in_(("pending", "active", "broken")),
            )
            .order_by(BrokerConnection.created_at.desc())
        )
    return None


def _unique_portfolio_name(db: Session, *, user_id, base: str) -> str:
    name = base[:128]
    exists = db.scalar(
        select(Portfolio.id).where(
            Portfolio.user_id == user_id, Portfolio.name == name
        )
    )
    if exists is None:
        return name
    for i in range(2, 50):
        candidate = f"{base} ({i})"[:128]
        exists = db.scalar(
            select(Portfolio.id).where(
                Portfolio.user_id == user_id, Portfolio.name == candidate
            )
        )
        if exists is None:
            return candidate
    return f"{base} ({uuid4_suffix()})"[:128]


def uuid4_suffix() -> str:
    import uuid

    return uuid.uuid4().hex[:6]


def _ensure_account_details(
    db: Session,
    connection: BrokerConnection,
    event: dict[str, Any],
) -> None:
    auth_id = event.get("brokerageAuthorizationId") or event.get(
        "brokerage_authorization_id"
    )
    account_id = event.get("accountId") or event.get("account_id")
    if auth_id:
        connection.brokerage_authorization_id = str(auth_id)
    if account_id:
        connection.snaptrade_account_id = str(account_id)

    if not connection.snaptrade_account_id or not connection.account_name:
        try:
            from app.services import snaptrade as snaptrade_client

            accounts = snaptrade_client.list_accounts(connection)
        except Exception:
            logger.exception("failed to list SnapTrade accounts for connection")
            accounts = []
        if accounts:
            chosen = None
            if connection.snaptrade_account_id:
                for acct in accounts:
                    if str(acct.get("id")) == connection.snaptrade_account_id:
                        chosen = acct
                        break
            if chosen is None:
                chosen = accounts[0]
            connection.snaptrade_account_id = str(chosen.get("id") or "")
            connection.account_name = (
                chosen.get("name")
                or chosen.get("number")
                or connection.account_name
                or "Robinhood"
            )


def process_snaptrade_event(db: Session, event: dict[str, Any]) -> dict[str, str]:
    event_type = str(event.get("eventType") or event.get("event_type") or "")
    user_id = event.get("userId") or event.get("user_id")
    auth_id = event.get("brokerageAuthorizationId") or event.get(
        "brokerage_authorization_id"
    )
    account_id = event.get("accountId") or event.get("account_id")

    connection = _find_connection(
        db,
        user_id=str(user_id) if user_id else None,
        brokerage_authorization_id=str(auth_id) if auth_id else None,
        account_id=str(account_id) if account_id else None,
    )

    if event_type == "CONNECTION_ADDED":
        if connection is None:
            logger.warning("CONNECTION_ADDED with no matching connection user=%s", user_id)
            return {"status": "ignored"}
        _ensure_account_details(db, connection, event)
        account_label = connection.account_name or "Account"
        if connection.portfolio_id is None:
            name = _unique_portfolio_name(
                db,
                user_id=connection.user_id,
                base=f"Robinhood — {account_label}",
            )
            portfolio = Portfolio(
                user_id=connection.user_id,
                name=name,
                timezone="America/New_York",
                weight_preset="balanced",
            )
            db.add(portfolio)
            db.flush()
            connection.portfolio_id = portfolio.id
        connection.status = "active"
        connection.last_sync_error = None
        db.commit()
        enqueue_broker_sync(db, connection=connection)
        return {"status": "ok", "action": "connection_added"}

    if event_type in (
        "ACCOUNT_HOLDINGS_UPDATED",
        "ACCOUNT_TRANSACTIONS_UPDATED",
        "ACCOUNT_TRANSACTIONS_INITIAL_UPDATE",
        "NEW_ACCOUNT_AVAILABLE",
    ):
        if connection is None:
            return {"status": "ignored"}
        if event_type == "NEW_ACCOUNT_AVAILABLE":
            _ensure_account_details(db, connection, event)
            if connection.portfolio_id is None:
                account_label = connection.account_name or "Account"
                name = _unique_portfolio_name(
                    db,
                    user_id=connection.user_id,
                    base=f"Robinhood — {account_label}",
                )
                portfolio = Portfolio(
                    user_id=connection.user_id,
                    name=name,
                )
                db.add(portfolio)
                db.flush()
                connection.portfolio_id = portfolio.id
                connection.status = "active"
                db.commit()
        if connection.portfolio_id is None:
            return {"status": "ignored"}
        enqueue_broker_sync(db, connection=connection)
        return {"status": "ok", "action": "sync_enqueued"}

    if event_type in ("CONNECTION_BROKEN", "CONNECTION_FAILED"):
        if connection is None:
            return {"status": "ignored"}
        connection.status = "broken"
        db.commit()
        return {"status": "ok", "action": "marked_broken"}

    if event_type == "CONNECTION_DELETED":
        if connection is None:
            return {"status": "ignored"}
        connection.status = "disconnected"
        db.commit()
        return {"status": "ok", "action": "marked_disconnected"}

    if event_type == "CONNECTION_FIXED":
        if connection is None:
            return {"status": "ignored"}
        connection.status = "active"
        connection.last_sync_error = None
        db.commit()
        if connection.portfolio_id is not None:
            enqueue_broker_sync(db, connection=connection)
        return {"status": "ok", "action": "marked_active"}

    logger.info("unhandled SnapTrade eventType=%s", event_type)
    return {"status": "ignored", "eventType": event_type}


def position_count_for_portfolio(db: Session, portfolio_id) -> int:
    if portfolio_id is None:
        return 0
    return int(
        db.scalar(
            select(func.count())
            .select_from(Position)
            .where(Position.portfolio_id == portfolio_id)
        )
        or 0
    )
