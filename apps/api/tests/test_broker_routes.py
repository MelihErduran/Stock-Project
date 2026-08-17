"""Broker route ownership and link/list/sync/disconnect."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.db import get_db
from app.dependencies.auth import get_current_user
from app.main import app
from app.models.broker_connection import BrokerConnection
from app.models.user import User


def _user(suffix: str = "1") -> User:
    return User(
        id=uuid.UUID(f"55555555-5555-4555-8555-55555555555{suffix}"),
        email=f"u{suffix}@example.com",
        password_hash="hash",
        name=f"User {suffix}",
        role="retail_trader",
        plan="personal",
        onboarding_completed=True,
        created_at=datetime(2026, 8, 1, tzinfo=timezone.utc),
    )


def _connection(user: User, *, status: str = "active") -> BrokerConnection:
    return BrokerConnection(
        id=uuid.uuid4(),
        user_id=user.id,
        provider="snaptrade",
        broker_slug="ROBINHOOD",
        snaptrade_user_id=str(user.id),
        snaptrade_user_secret_enc="enc-token-not-for-response",
        snaptrade_account_id="acct-1",
        portfolio_id=uuid.uuid4(),
        status=status,
        account_name="Individual",
        created_at=datetime(2026, 8, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 8, 1, tzinfo=timezone.utc),
    )


def _client_for(user: User, db: MagicMock) -> TestClient:
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: user
    return TestClient(app)


def _clear() -> None:
    app.dependency_overrides.clear()


def test_link_returns_portal_url_without_secret():
    user = _user("1")
    db = MagicMock()
    db.scalar.return_value = None
    db.add.side_effect = lambda obj: setattr(obj, "id", uuid.uuid4())
    db.commit.side_effect = lambda: None
    db.refresh.side_effect = lambda obj: None

    client = _client_for(user, db)
    try:
        with (
            patch(
                "app.routes.brokers.register_user",
                return_value={"userId": str(user.id), "userSecret": "PLAIN_SECRET"},
            ),
            patch(
                "app.routes.brokers.encrypt_secret",
                return_value="enc-secret",
            ),
            patch(
                "app.routes.brokers.connection_portal_url",
                return_value="https://snaptrade.example/portal",
            ),
        ):
            response = client.post("/v3/brokers/robinhood/link", json={})
        assert response.status_code == 200
        body = response.json()
        assert body["portal_url"].startswith("https://")
        assert "PLAIN_SECRET" not in response.text
        assert "enc-secret" not in response.text
        assert "userSecret" not in body
    finally:
        _clear()


def test_list_connections_omits_secret_and_isolates_users():
    owner = _user("1")
    other = _user("2")
    owned = _connection(owner)
    foreign = _connection(other)

    db = MagicMock()
    db.scalars.return_value.all.return_value = [owned]
    db.scalar.return_value = 3

    client = _client_for(owner, db)
    try:
        with patch(
            "app.routes.brokers.position_count_for_portfolio",
            return_value=3,
        ):
            response = client.get("/v3/brokers/connections")
        assert response.status_code == 200
        items = response.json()["items"]
        assert len(items) == 1
        assert items[0]["id"] == str(owned.id)
        assert items[0]["position_count"] == 3
        assert "snaptrade_user_secret_enc" not in items[0]
        assert "PLAIN" not in response.text
        assert str(foreign.id) not in response.text
    finally:
        _clear()


def test_cannot_sync_another_users_connection():
    owner = _user("1")
    other = _user("2")
    foreign = _connection(other)
    db = MagicMock()
    db.get.return_value = foreign

    client = _client_for(owner, db)
    try:
        response = client.post(f"/v3/brokers/connections/{foreign.id}/sync")
        assert response.status_code == 404
    finally:
        _clear()


def test_disconnect_marks_disconnected():
    user = _user("1")
    connection = _connection(user)
    db = MagicMock()
    db.get.return_value = connection
    db.commit.side_effect = lambda: None

    client = _client_for(user, db)
    try:
        with (
            patch("app.routes.brokers.delete_user") as delete_user,
            patch("app.routes.brokers.encrypt_secret", return_value="revoked"),
        ):
            response = client.delete(f"/v3/brokers/connections/{connection.id}")
        assert response.status_code == 204
        delete_user.assert_called_once()
        assert connection.status == "disconnected"
    finally:
        _clear()
