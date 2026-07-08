import uuid
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.db import get_db
from app.dependencies.auth import get_current_user
from app.main import app
from app.models.user import User
from app.models.watchlist import WatchlistItem
from app.services.auth import hash_password, verify_password


def test_hash_and_verify_password():
    hashed = hash_password("TestPassword123!")
    assert verify_password("TestPassword123!", hashed)
    assert not verify_password("wrong", hashed)


def test_signup_login_and_me():
    user_id = uuid.uuid4()
    created_at = datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc)

    def make_user() -> User:
        return User(
            id=user_id,
            email="beta@example.com",
            password_hash=hash_password("password123"),
            name="Beta User",
            role="retail_trader",
            plan="free",
            onboarding_completed=False,
            created_at=created_at,
        )

    db = MagicMock()

    def refresh_side_effect(user: User) -> None:
        user.id = user_id
        user.created_at = created_at

    db.scalar.side_effect = [None, make_user()]
    db.refresh.side_effect = refresh_side_effect

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    try:
        signup = client.post(
            "/auth/signup",
            json={
                "email": "beta@example.com",
                "password": "password123",
                "name": "Beta User",
            },
        )
        assert signup.status_code == 201
        assert signup.json()["email"] == "beta@example.com"
        assert "session" in signup.cookies

        db.scalar.side_effect = [make_user()]
        login = client.post(
            "/auth/login",
            json={"email": "beta@example.com", "password": "password123"},
        )
        assert login.status_code == 200

        app.dependency_overrides[get_current_user] = make_user
        me = client.get("/auth/me")
        assert me.status_code == 200
        assert me.json()["name"] == "Beta User"
    finally:
        app.dependency_overrides.clear()


def test_login_invalid_password():
    user = User(
        id=uuid.uuid4(),
        email="beta@example.com",
        password_hash=hash_password("password123"),
        name="Beta User",
        role="retail_trader",
        plan="free",
        onboarding_completed=False,
        created_at=datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc),
    )

    db = MagicMock()
    db.scalar.return_value = user

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    try:
        response = client.post(
            "/auth/login",
            json={"email": "beta@example.com", "password": "wrong-password"},
        )
        assert response.status_code == 401
    finally:
        app.dependency_overrides.clear()
