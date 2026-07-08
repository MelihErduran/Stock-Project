import uuid
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.dependencies.auth import get_current_user
from app.main import app
from app.models.user import User

ADMIN_USER = User(
    id=uuid.UUID("33333333-3333-4333-8333-333333333301"),
    email="founder@example.com",
    password_hash="hash",
    name="Founder",
    role="admin",
    plan="admin",
    onboarding_completed=True,
    created_at=datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc),
)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def admin_client(client: TestClient):
    def override_admin() -> User:
        return ADMIN_USER

    app.dependency_overrides[get_current_user] = override_admin
    yield client
    app.dependency_overrides.pop(get_current_user, None)
