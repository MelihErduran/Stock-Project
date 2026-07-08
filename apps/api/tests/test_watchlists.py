import uuid
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.db import get_db
from app.dependencies.auth import get_current_user
from app.main import app
from app.models.user import User
from app.models.watchlist import WatchlistItem


def _user() -> User:
    return User(
        id=uuid.UUID("44444444-4444-4444-8444-444444444401"),
        email="trader@example.com",
        password_hash="hash",
        name="Trader",
        role="retail_trader",
        plan="beta",
        onboarding_completed=True,
        created_at=datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc),
    )


def _other_user() -> User:
    return User(
        id=uuid.UUID("44444444-4444-4444-8444-444444444402"),
        email="other@example.com",
        password_hash="hash",
        name="Other",
        role="retail_trader",
        plan="beta",
        onboarding_completed=True,
        created_at=datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc),
    )


def test_get_watchlists_scoped_to_user():
    user = _user()
    item = WatchlistItem(
        id=uuid.uuid4(),
        user_id=user.id,
        symbol="NVDA",
        company_name="NVIDIA Corp",
        price_change_pct=Decimal("1.00"),
        sort_order=1,
        created_at=datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc),
    )

    db = MagicMock()
    db.scalars.return_value.all.return_value = [item]

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: user
    client = TestClient(app)
    try:
        response = client.get("/watchlists")
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 1
        assert data["items"][0]["symbol"] == "NVDA"
    finally:
        app.dependency_overrides.clear()


def test_add_watchlist_duplicate_returns_409():
    user = _user()
    existing = WatchlistItem(
        id=uuid.uuid4(),
        user_id=user.id,
        symbol="NVDA",
        company_name="NVIDIA Corp",
        price_change_pct=Decimal("0"),
        sort_order=1,
        created_at=datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc),
    )

    db = MagicMock()
    db.scalar.side_effect = [existing]

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: user
    client = TestClient(app)
    try:
        response = client.post("/watchlists", json={"symbol": "NVDA"})
        assert response.status_code == 409
    finally:
        app.dependency_overrides.clear()


def test_delete_other_users_watchlist_returns_404():
    user = _other_user()
    db = MagicMock()
    db.scalar.return_value = None

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: user
    client = TestClient(app)
    try:
        response = client.delete(f"/watchlists/{uuid.uuid4()}")
        assert response.status_code == 404
    finally:
        app.dependency_overrides.clear()
