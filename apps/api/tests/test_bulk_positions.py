from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.db import get_db
from app.dependencies.auth import get_current_user
from app.main import app
from app.models.portfolio import Portfolio
from app.models.position import Position
from app.models.user import User
from app.services.csv_positions import parse_positions_csv
from app.services.universe import load_universe_symbols, require_known_symbol, search_symbols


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


def _portfolio(user: User) -> Portfolio:
    now = datetime(2026, 7, 16, 12, 0, tzinfo=timezone.utc)
    return Portfolio(
        id=uuid.uuid4(),
        user_id=user.id,
        name="Core Holdings",
        timezone="America/New_York",
        weight_preset="balanced",
        email_digest_enabled=False,
        email_digest_hour=8,
        created_at=now,
        updated_at=now,
        positions=[],
    )


def _client_for(user: User, db: MagicMock) -> TestClient:
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: user
    return TestClient(app)


def _clear() -> None:
    app.dependency_overrides.clear()


FIFTEEN_ROW_CSV = """symbol,shares,cost_basis_per_share,acquired_date,notes
NVDA,"$100.50",450.20,2024-03-15,keep
AAPL,50,"$180.50",,
SPY,25,510.00,11/02/2023,etf
MSFT,10,300.00,2023-01-01,
AMZN,5,150.00,2022-06-01,
META,8,400.00,2024-01-01,
GOOGL,12,140.00,2023-05-01,
AMD,20,110.00,2024-02-01,
TSLA,3,250.00,2023-08-01,
JPM,15,180.00,2023-09-01,
XYZQ,1,10.00,2024-01-01,unknown
BAD!,1,10.00,2024-01-01,bad ticker
AAPL,2,10.00,2024-01-01,duplicate
COST,0,10.00,2024-01-01,zero shares
PEP,1,-5.00,2024-01-01,negative cost
"""


def test_universe_seed_includes_common_symbols():
    symbols = load_universe_symbols()
    assert "NVDA" in symbols
    assert "SPY" in symbols
    assert "QQQ" in symbols
    assert len(symbols) >= 100


def test_search_symbols_prefix():
    items = search_symbols("NV", limit=5)
    assert items
    assert all(item["symbol"].startswith("NV") for item in items)


def test_parse_csv_mixed_validity_fifteen_rows():
    with patch(
        "app.services.csv_positions.resolve_symbol",
        side_effect=require_known_symbol,
    ):
        parsed = parse_positions_csv(FIFTEEN_ROW_CSV)
    accepted_symbols = [row.symbol for row in parsed.accepted]
    assert accepted_symbols == [
        "NVDA",
        "AAPL",
        "SPY",
        "MSFT",
        "AMZN",
        "META",
        "GOOGL",
        "AMD",
        "TSLA",
        "JPM",
    ]
    assert parsed.accepted[0].shares == Decimal("100.50")
    assert parsed.accepted[2].acquired_date == date(2023, 11, 2)
    assert any("Ignored extra columns" in warning for warning in parsed.warnings)

    reasons = {row.symbol: row.reason.lower() for row in parsed.rejected if row.symbol}
    assert "XYZQ" in reasons
    assert "unknown" in reasons["XYZQ"] or "no market data" in reasons["XYZQ"]
    assert "BAD!" in reasons
    assert "AAPL" in reasons
    assert "duplicate" in reasons["AAPL"]
    assert "COST" in reasons
    assert "PEP" in reasons
    assert any(
        "greater than 0" in row.reason.lower()
        or "shares" in row.reason.lower()
        for row in parsed.rejected
        if row.symbol == "COST"
    )
    assert any(
        "greater than or equal" in row.reason.lower()
        or "cost" in row.reason.lower()
        or "-" in row.reason
        for row in parsed.rejected
        if row.symbol == "PEP"
    )


def test_universe_symbols_endpoint():
    user = _user()
    db = MagicMock()
    client = _client_for(user, db)
    try:
        response = client.get("/v3/universe/symbols", params={"q": "AA", "limit": 5})
        assert response.status_code == 200
        items = response.json()["items"]
        assert items
        assert all(item["symbol"].startswith("AA") for item in items)
    finally:
        _clear()


def test_portfolio_template_endpoint():
    user = _user()
    db = MagicMock()
    client = _client_for(user, db)
    try:
        response = client.get("/v3/universe/portfolio-template.csv")
        assert response.status_code == 200
        assert "symbol,shares,cost_basis_per_share,acquired_date" in response.text
        assert "NVDA" in response.text
    finally:
        _clear()


def test_bulk_json_merge_updates_and_creates():
    user = _user()
    portfolio = _portfolio(user)
    existing = Position(
        id=uuid.uuid4(),
        portfolio_id=portfolio.id,
        symbol="AAPL",
        shares=Decimal("1"),
        cost_basis_per_share=Decimal("10"),
        acquired_date=None,
        created_at=datetime(2026, 7, 16, 12, 0, tzinfo=timezone.utc),
        updated_at=datetime(2026, 7, 16, 12, 0, tzinfo=timezone.utc),
    )
    db = MagicMock()
    db.scalar.return_value = portfolio
    db.scalars.return_value.all.return_value = [existing]

    def refresh(obj):
        if getattr(obj, "id", None) is None:
            obj.id = uuid.uuid4()
        now = datetime(2026, 7, 16, 12, 0, tzinfo=timezone.utc)
        obj.created_at = now
        obj.updated_at = now

    db.refresh.side_effect = refresh
    client = _client_for(user, db)
    try:
        with (
            patch("app.routes.portfolios.enqueue_position_change_reeval"),
            patch(
                "app.services.universe.resolve_symbol",
                side_effect=require_known_symbol,
            ),
            patch(
                "app.services.csv_positions.resolve_symbol",
                side_effect=require_known_symbol,
            ),
        ):
            response = client.post(
                f"/v3/portfolios/{portfolio.id}/positions/bulk",
                json={
                    "mode": "merge",
                    "positions": [
                        {
                            "symbol": "aapl",
                            "shares": "12.5",
                            "cost_basis_per_share": "180.50",
                            "acquired_date": "2024-01-01",
                        },
                        {
                            "symbol": "MSFT",
                            "shares": "3",
                            "cost_basis_per_share": "300",
                        },
                        {
                            "symbol": "XYZQ",
                            "shares": "1",
                            "cost_basis_per_share": "10",
                        },
                    ],
                },
            )
        assert response.status_code == 200
        data = response.json()
        assert [item["symbol"] for item in data["accepted"]] == ["AAPL", "MSFT"]
        assert existing.shares == Decimal("12.5")
        assert len(data["rejected"]) == 1
        assert data["rejected"][0]["symbol"] == "XYZQ"
        db.commit.assert_called_once()
        assert db.add.call_count == 1
    finally:
        _clear()


def test_bulk_json_replace_deletes_missing_symbols():
    user = _user()
    portfolio = _portfolio(user)
    keep = Position(
        id=uuid.uuid4(),
        portfolio_id=portfolio.id,
        symbol="AAPL",
        shares=Decimal("1"),
        cost_basis_per_share=Decimal("10"),
        acquired_date=None,
        created_at=datetime(2026, 7, 16, 12, 0, tzinfo=timezone.utc),
        updated_at=datetime(2026, 7, 16, 12, 0, tzinfo=timezone.utc),
    )
    drop = Position(
        id=uuid.uuid4(),
        portfolio_id=portfolio.id,
        symbol="TSLA",
        shares=Decimal("2"),
        cost_basis_per_share=Decimal("20"),
        acquired_date=None,
        created_at=datetime(2026, 7, 16, 12, 0, tzinfo=timezone.utc),
        updated_at=datetime(2026, 7, 16, 12, 0, tzinfo=timezone.utc),
    )
    db = MagicMock()
    db.scalar.return_value = portfolio
    db.scalars.return_value.all.return_value = [keep, drop]

    def refresh(obj):
        now = datetime(2026, 7, 16, 12, 0, tzinfo=timezone.utc)
        obj.created_at = now
        obj.updated_at = now

    db.refresh.side_effect = refresh
    client = _client_for(user, db)
    try:
        with patch("app.routes.portfolios.enqueue_position_change_reeval"):
            response = client.post(
                f"/v3/portfolios/{portfolio.id}/positions/bulk",
                json={
                    "mode": "replace",
                    "positions": [
                        {
                            "symbol": "AAPL",
                            "shares": "5",
                            "cost_basis_per_share": "100",
                        }
                    ],
                },
            )
        assert response.status_code == 200
        db.delete.assert_called_once_with(drop)
        assert keep.shares == Decimal("5")
        assert response.json()["accepted"][0]["symbol"] == "AAPL"
    finally:
        _clear()


def test_bulk_csv_upload():
    user = _user()
    portfolio = _portfolio(user)
    db = MagicMock()
    db.scalar.return_value = portfolio
    db.scalars.return_value.all.return_value = []

    def refresh(obj):
        obj.id = uuid.uuid4()
        now = datetime(2026, 7, 16, 12, 0, tzinfo=timezone.utc)
        obj.created_at = now
        obj.updated_at = now

    db.refresh.side_effect = refresh
    client = _client_for(user, db)
    try:
        with (
            patch("app.routes.portfolios.enqueue_position_change_reeval"),
            patch(
                "app.services.csv_positions.resolve_symbol",
                side_effect=require_known_symbol,
            ),
        ):
            response = client.post(
                f"/v3/portfolios/{portfolio.id}/positions/bulk",
                files={
                    "file": ("positions.csv", FIFTEEN_ROW_CSV, "text/csv"),
                },
                data={"mode": "merge"},
            )
        assert response.status_code == 200
        data = response.json()
        assert len(data["accepted"]) == 10
        assert len(data["rejected"]) == 5
        assert any("Ignored extra columns" in w for w in data["warnings"])
    finally:
        _clear()


def test_single_create_rejects_unknown_symbol():
    user = _user()
    portfolio = _portfolio(user)
    db = MagicMock()
    db.scalar.return_value = portfolio
    client = _client_for(user, db)
    try:
        response = client.post(
            f"/v3/portfolios/{portfolio.id}/positions",
            json={
                "symbol": "XYZQ",
                "shares": "1",
                "cost_basis_per_share": "10",
            },
        )
        assert response.status_code == 422
    finally:
        _clear()


def test_bulk_missing_columns_returns_422():
    user = _user()
    portfolio = _portfolio(user)
    db = MagicMock()
    db.scalar.return_value = portfolio
    client = _client_for(user, db)
    try:
        response = client.post(
            f"/v3/portfolios/{portfolio.id}/positions/bulk",
            files={
                "file": ("bad.csv", "ticker,qty\nAAPL,1\n", "text/csv"),
            },
            data={"mode": "merge"},
        )
        assert response.status_code == 422
        assert "missing required columns" in response.json()["detail"].lower()
    finally:
        _clear()
