import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from app.db import get_db
from app.dependencies.auth import get_current_user
from app.main import app
from app.models.portfolio import Portfolio
from app.models.position import Position
from app.models.user import User


def _user(
    user_id: str = "44444444-4444-4444-8444-444444444401",
) -> User:
    return User(
        id=uuid.UUID(user_id),
        email="trader@example.com",
        password_hash="hash",
        name="Trader",
        role="retail_trader",
        plan="beta",
        onboarding_completed=True,
        created_at=datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc),
    )


def _other_user() -> User:
    return _user("44444444-4444-4444-8444-444444444402")


def _portfolio(
    *,
    user: User,
    name: str = "Core Holdings",
    portfolio_id: uuid.UUID | None = None,
) -> Portfolio:
    now = datetime(2026, 7, 16, 12, 0, tzinfo=timezone.utc)
    return Portfolio(
        id=portfolio_id or uuid.uuid4(),
        user_id=user.id,
        name=name,
        timezone="America/New_York",
        weight_preset="balanced",
        email_digest_enabled=False,
        email_digest_hour=8,
        created_at=now,
        updated_at=now,
        positions=[],
    )


def _position(
    *,
    portfolio: Portfolio,
    symbol: str = "AAPL",
    position_id: uuid.UUID | None = None,
) -> Position:
    now = datetime(2026, 7, 16, 12, 0, tzinfo=timezone.utc)
    return Position(
        id=position_id or uuid.uuid4(),
        portfolio_id=portfolio.id,
        symbol=symbol,
        shares=Decimal("10.5"),
        cost_basis_per_share=Decimal("150.2500"),
        acquired_date=date(2024, 1, 15),
        created_at=now,
        updated_at=now,
    )


def _client_for(user: User, db: MagicMock) -> TestClient:
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: user
    return TestClient(app)


def _clear_overrides() -> None:
    app.dependency_overrides.clear()


def test_unauthenticated_returns_401():
    client = TestClient(app)
    response = client.get("/v3/portfolios")
    assert response.status_code == 401


def test_create_portfolio_success():
    user = _user()
    db = MagicMock()

    def refresh(obj):
        now = datetime(2026, 7, 16, 12, 0, tzinfo=timezone.utc)
        obj.id = uuid.uuid4()
        obj.created_at = now
        obj.updated_at = now
        obj.positions = []

    db.refresh.side_effect = refresh
    client = _client_for(user, db)
    try:
        response = client.post(
            "/v3/portfolios",
            json={
                "name": "  Core Holdings  ",
                "timezone": "America/Los_Angeles",
                "weight_preset": "balanced",
                "email_digest_enabled": True,
                "email_digest_hour": 7,
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Core Holdings"
        assert data["timezone"] == "America/Los_Angeles"
        assert data["weight_preset"] == "balanced"
        assert data["email_digest_enabled"] is True
        assert data["email_digest_hour"] == 7
        assert data["positions"] == []
        db.add.assert_called_once()
        db.commit.assert_called_once()
    finally:
        _clear_overrides()


def test_list_portfolios_ordered_with_counts():
    user = _user()
    first = _portfolio(user=user, name="Alpha")
    second = _portfolio(user=user, name="Beta")
    db = MagicMock()
    db.execute.return_value.all.return_value = [(first, 2), (second, 0)]
    client = _client_for(user, db)
    try:
        response = client.get("/v3/portfolios")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        assert data[0]["name"] == "Alpha"
        assert data[0]["position_count"] == 2
        assert data[1]["name"] == "Beta"
        assert data[1]["position_count"] == 0
    finally:
        _clear_overrides()


def test_get_portfolio_with_positions():
    user = _user()
    portfolio = _portfolio(user=user)
    position = _position(portfolio=portfolio)
    portfolio.positions = [position]
    db = MagicMock()
    db.scalar.return_value = portfolio
    client = _client_for(user, db)
    try:
        response = client.get(f"/v3/portfolios/{portfolio.id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == str(portfolio.id)
        assert len(data["positions"]) == 1
        assert data["positions"][0]["symbol"] == "AAPL"
        assert Decimal(data["positions"][0]["shares"]) == Decimal("10.5")
        assert Decimal(data["positions"][0]["cost_basis_per_share"]) == Decimal(
            "150.2500"
        )
    finally:
        _clear_overrides()


def test_update_portfolio_success():
    user = _user()
    portfolio = _portfolio(user=user)
    db = MagicMock()
    db.scalar.return_value = portfolio
    client = _client_for(user, db)
    try:
        response = client.put(
            f"/v3/portfolios/{portfolio.id}",
            json={
                "name": "Updated",
                "timezone": "America/Chicago",
                "weight_preset": "balanced",
                "email_digest_enabled": True,
                "email_digest_hour": 9,
            },
        )
        assert response.status_code == 200
        assert response.json()["name"] == "Updated"
        assert portfolio.name == "Updated"
        assert portfolio.timezone == "America/Chicago"
        assert portfolio.email_digest_hour == 9
        db.commit.assert_called_once()
    finally:
        _clear_overrides()


def test_delete_portfolio_success():
    user = _user()
    portfolio = _portfolio(user=user)
    db = MagicMock()
    db.scalar.return_value = portfolio
    client = _client_for(user, db)
    try:
        response = client.delete(f"/v3/portfolios/{portfolio.id}")
        assert response.status_code == 204
        db.delete.assert_called_once_with(portfolio)
        db.commit.assert_called_once()
    finally:
        _clear_overrides()


def test_create_position_normalizes_symbol_and_decimals():
    user = _user()
    portfolio = _portfolio(user=user)
    db = MagicMock()
    db.scalar.return_value = portfolio

    def refresh(obj):
        now = datetime(2026, 7, 16, 12, 0, tzinfo=timezone.utc)
        obj.id = uuid.uuid4()
        obj.created_at = now
        obj.updated_at = now

    db.refresh.side_effect = refresh
    client = _client_for(user, db)
    try:
        with patch(
            "app.routes.portfolios.enqueue_position_change_reeval",
        ):
            response = client.post(
                f"/v3/portfolios/{portfolio.id}/positions",
                json={
                    "symbol": "aapl",
                    "shares": "12.34567890",
                    "cost_basis_per_share": "199.9900",
                    "acquired_date": "2024-06-01",
                },
            )
        assert response.status_code == 201
        data = response.json()
        assert data["symbol"] == "AAPL"
        assert Decimal(data["shares"]) == Decimal("12.34567890")
        assert Decimal(data["cost_basis_per_share"]) == Decimal("199.9900")
        assert data["acquired_date"] == "2024-06-01"
        assert data.get("source", "manual") == "manual"
        added = db.add.call_args[0][0]
        assert isinstance(added, Position)
        assert added.symbol == "AAPL"
        assert added.shares == Decimal("12.34567890")
    finally:
        _clear_overrides()


def test_list_positions_ordered():
    user = _user()
    portfolio = _portfolio(user=user)
    aapl = _position(portfolio=portfolio, symbol="AAPL")
    msft = _position(portfolio=portfolio, symbol="MSFT")
    db = MagicMock()
    db.scalar.return_value = portfolio
    db.scalars.return_value.all.return_value = [aapl, msft]
    client = _client_for(user, db)
    try:
        response = client.get(f"/v3/portfolios/{portfolio.id}/positions")
        assert response.status_code == 200
        symbols = [item["symbol"] for item in response.json()["items"]]
        assert symbols == ["AAPL", "MSFT"]
    finally:
        _clear_overrides()


def test_update_and_delete_position():
    user = _user()
    portfolio = _portfolio(user=user)
    position = _position(portfolio=portfolio)
    db = MagicMock()
    db.scalar.return_value = position
    client = _client_for(user, db)
    try:
        with patch("app.routes.portfolios.enqueue_position_change_reeval"):
            update = client.put(
                f"/v3/portfolios/{portfolio.id}/positions/{position.id}",
                json={
                    "symbol": "MSFT",
                    "shares": "5",
                    "cost_basis_per_share": "300",
                    "acquired_date": None,
                },
            )
            assert update.status_code == 200
            assert position.symbol == "MSFT"
            assert position.shares == Decimal("5")
            assert position.acquired_date is None

            delete = client.delete(
                f"/v3/portfolios/{portfolio.id}/positions/{position.id}"
            )
        assert delete.status_code == 204
        db.delete.assert_called_once_with(position)
    finally:
        _clear_overrides()


@pytest.mark.parametrize(
    ("payload", "expected_detail"),
    [
        (
            {
                "name": "   ",
                "timezone": "America/New_York",
                "weight_preset": "balanced",
                "email_digest_enabled": False,
                "email_digest_hour": 8,
            },
            "blank",
        ),
        (
            {
                "name": "Core",
                "timezone": "Not/A_Zone",
                "weight_preset": "balanced",
                "email_digest_enabled": False,
                "email_digest_hour": 8,
            },
            "timezone",
        ),
        (
            {
                "name": "Core",
                "timezone": "America/New_York",
                "weight_preset": "moonshot",
                "email_digest_enabled": False,
                "email_digest_hour": 8,
            },
            "preset",
        ),
        (
            {
                "name": "Core",
                "timezone": "America/New_York",
                "weight_preset": "balanced",
                "email_digest_enabled": False,
                "email_digest_hour": 24,
            },
            "hour",
        ),
    ],
)
def test_create_portfolio_validation_errors(payload, expected_detail):
    user = _user()
    db = MagicMock()
    client = _client_for(user, db)
    try:
        response = client.post("/v3/portfolios", json=payload)
        assert response.status_code == 422
        body = response.text.lower()
        if expected_detail == "blank":
            assert "blank" in body or "name" in body
        elif expected_detail == "timezone":
            assert "timezone" in body or "unknown" in body
        elif expected_detail == "preset":
            assert "preset" in body or "unsupported" in body
        else:
            assert "email_digest_hour" in body or "less than or equal" in body
    finally:
        _clear_overrides()


@pytest.mark.parametrize(
    "payload",
    [
        {
            "symbol": "!!!",
            "shares": "1",
            "cost_basis_per_share": "10",
        },
        {
            "symbol": "AAPL",
            "shares": "0",
            "cost_basis_per_share": "10",
        },
        {
            "symbol": "AAPL",
            "shares": "-1",
            "cost_basis_per_share": "10",
        },
        {
            "symbol": "AAPL",
            "shares": "1",
            "cost_basis_per_share": "-1",
        },
        {
            "symbol": "AAPL",
            "shares": "1",
            "cost_basis_per_share": "10",
            "acquired_date": (date.today() + timedelta(days=1)).isoformat(),
        },
    ],
)
def test_create_position_validation_errors(payload):
    user = _user()
    portfolio = _portfolio(user=user)
    db = MagicMock()
    db.scalar.return_value = portfolio
    client = _client_for(user, db)
    try:
        response = client.post(
            f"/v3/portfolios/{portfolio.id}/positions",
            json=payload,
        )
        assert response.status_code == 422
    finally:
        _clear_overrides()


def test_duplicate_portfolio_name_returns_409():
    user = _user()
    db = MagicMock()
    db.commit.side_effect = IntegrityError(
        "INSERT",
        {},
        Exception("duplicate key value violates unique constraint uq_portfolios_user_id_name"),
    )
    client = _client_for(user, db)
    try:
        response = client.post(
            "/v3/portfolios",
            json={
                "name": "Core",
                "timezone": "America/New_York",
                "weight_preset": "balanced",
                "email_digest_enabled": False,
                "email_digest_hour": 8,
            },
        )
        assert response.status_code == 409
        assert "already exists" in response.json()["detail"].lower()
        db.rollback.assert_called_once()
    finally:
        _clear_overrides()


def test_duplicate_symbol_returns_409():
    user = _user()
    portfolio = _portfolio(user=user)
    db = MagicMock()
    db.scalar.return_value = portfolio
    db.commit.side_effect = IntegrityError(
        "INSERT",
        {},
        Exception(
            "duplicate key value violates unique constraint uq_positions_portfolio_id_symbol"
        ),
    )
    client = _client_for(user, db)
    try:
        response = client.post(
            f"/v3/portfolios/{portfolio.id}/positions",
            json={
                "symbol": "AAPL",
                "shares": "1",
                "cost_basis_per_share": "10",
            },
        )
        assert response.status_code == 409
        assert "already exists" in response.json()["detail"].lower()
        db.rollback.assert_called_once()
    finally:
        _clear_overrides()


def test_foreign_portfolio_returns_404():
    user = _other_user()
    db = MagicMock()
    db.scalar.return_value = None
    client = _client_for(user, db)
    try:
        portfolio_id = uuid.uuid4()
        assert client.get(f"/v3/portfolios/{portfolio_id}").status_code == 404
        assert (
            client.put(
                f"/v3/portfolios/{portfolio_id}",
                json={
                    "name": "X",
                    "timezone": "America/New_York",
                    "weight_preset": "balanced",
                    "email_digest_enabled": False,
                    "email_digest_hour": 8,
                },
            ).status_code
            == 404
        )
        assert client.delete(f"/v3/portfolios/{portfolio_id}").status_code == 404
        assert (
            client.post(
                f"/v3/portfolios/{portfolio_id}/positions",
                json={
                    "symbol": "AAPL",
                    "shares": "1",
                    "cost_basis_per_share": "10",
                },
            ).status_code
            == 404
        )
    finally:
        _clear_overrides()


def test_foreign_position_returns_404():
    user = _other_user()
    db = MagicMock()
    db.scalar.return_value = None
    client = _client_for(user, db)
    try:
        response = client.put(
            f"/v3/portfolios/{uuid.uuid4()}/positions/{uuid.uuid4()}",
            json={
                "symbol": "AAPL",
                "shares": "1",
                "cost_basis_per_share": "10",
            },
        )
        assert response.status_code == 404
        response = client.delete(
            f"/v3/portfolios/{uuid.uuid4()}/positions/{uuid.uuid4()}"
        )
        assert response.status_code == 404
    finally:
        _clear_overrides()
