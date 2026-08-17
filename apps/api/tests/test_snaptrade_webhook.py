"""SnapTrade webhook signature verification and event dispatch."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.config import settings
from app.db import get_db
from app.main import app
from app.models.broker_connection import BrokerConnection
from app.services.snaptrade_webhooks import verify_snaptrade_webhook_signature


def _sign(payload: dict, consumer_key: str) -> str:
    content = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    digest = hmac.new(
        consumer_key.encode("utf-8"),
        content.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return base64.b64encode(digest).decode("utf-8")


def test_verify_good_and_bad_signatures(monkeypatch):
    monkeypatch.setattr(settings, "snaptrade_consumer_key", "test-consumer-key")
    event = {
        "eventType": "CONNECTION_ADDED",
        "userId": "user-1",
        "eventTimestamp": "2026-08-10T12:00:00+00:00",
    }
    raw = json.dumps(event).encode("utf-8")
    good = _sign(event, "test-consumer-key")
    verify_snaptrade_webhook_signature(raw, signature_header=good)

    try:
        verify_snaptrade_webhook_signature(raw, signature_header="bad")
        assert False, "expected ValueError"
    except ValueError as exc:
        assert "mismatch" in str(exc).lower() or "signature" in str(exc).lower()


def test_webhook_event_dispatch(monkeypatch):
    monkeypatch.setattr(settings, "snaptrade_consumer_key", "test-consumer-key")
    user_id = str(uuid.uuid4())
    connection = BrokerConnection(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        snaptrade_user_id=user_id,
        snaptrade_user_secret_enc="enc",
        status="pending",
        created_at=datetime(2026, 8, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 8, 1, tzinfo=timezone.utc),
    )

    db = MagicMock()

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    events = [
        ("CONNECTION_ADDED", "connection_added", "active"),
        ("ACCOUNT_HOLDINGS_UPDATED", "sync_enqueued", None),
        ("CONNECTION_BROKEN", "marked_broken", "broken"),
        ("CONNECTION_FAILED", "marked_broken", "broken"),
        ("CONNECTION_DELETED", "marked_disconnected", "disconnected"),
    ]

    try:
        for event_type, action, status in events:
            connection.status = "pending" if event_type == "CONNECTION_ADDED" else "active"
            connection.portfolio_id = (
                None if event_type == "CONNECTION_ADDED" else uuid.uuid4()
            )
            event = {
                "eventType": event_type,
                "userId": user_id,
                "brokerageAuthorizationId": "auth-1",
                "accountId": "acct-1",
                "eventTimestamp": "2026-08-10T12:00:00+00:00",
            }
            raw = json.dumps(event).encode("utf-8")
            sig = _sign(event, "test-consumer-key")
            with (
                patch(
                    "app.services.snaptrade_webhooks._find_connection",
                    return_value=connection,
                ),
                patch(
                    "app.services.snaptrade_webhooks._ensure_account_details",
                ),
                patch(
                    "app.services.snaptrade_webhooks.enqueue_broker_sync",
                ),
                patch(
                    "app.services.snaptrade_webhooks._unique_portfolio_name",
                    return_value="Robinhood — Account",
                ),
            ):
                response = client.post(
                    "/webhooks/snaptrade",
                    content=raw,
                    headers={
                        "Content-Type": "application/json",
                        "Signature": sig,
                    },
                )
            assert response.status_code == 200, response.text
            body = response.json()
            assert body["status"] == "ok"
            assert body["action"] == action
            if status is not None:
                assert connection.status == status
    finally:
        app.dependency_overrides.clear()
