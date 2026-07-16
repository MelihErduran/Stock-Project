import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.db import get_db
from app.dependencies.auth import get_current_user
from app.main import app
from app.models.portfolio_snapshot import PortfolioSnapshot
from app.models.position import Position
from app.models.position_evaluation import PositionEvaluation
from app.models.user import User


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


def test_position_history_endpoint_orders_and_dedupes_revisions():
    user = _user()
    position_id = uuid.uuid4()
    portfolio_id = uuid.uuid4()
    position = Position(
        id=position_id,
        portfolio_id=portfolio_id,
        symbol="AAPL",
        shares=Decimal("10"),
        cost_basis_per_share=Decimal("100"),
        acquired_date=None,
        created_at=datetime(2026, 7, 16, 12, 0, tzinfo=timezone.utc),
        updated_at=datetime(2026, 7, 16, 12, 0, tzinfo=timezone.utc),
    )

    snap_old = PortfolioSnapshot(
        id=uuid.uuid4(),
        portfolio_id=portfolio_id,
        snapshot_date=date(2026, 7, 14),
        revision=1,
        evaluated_at=datetime(2026, 7, 14, 16, 0, tzinfo=timezone.utc),
        status="done",
        phase="done",
        positions_total=1,
        positions_done=1,
        created_at=datetime(2026, 7, 14, 16, 0, tzinfo=timezone.utc),
    )
    snap_new_r1 = PortfolioSnapshot(
        id=uuid.uuid4(),
        portfolio_id=portfolio_id,
        snapshot_date=date(2026, 7, 16),
        revision=1,
        evaluated_at=datetime(2026, 7, 16, 15, 0, tzinfo=timezone.utc),
        status="done",
        phase="done",
        positions_total=1,
        positions_done=1,
        created_at=datetime(2026, 7, 16, 15, 0, tzinfo=timezone.utc),
    )
    snap_new_r2 = PortfolioSnapshot(
        id=uuid.uuid4(),
        portfolio_id=portfolio_id,
        snapshot_date=date(2026, 7, 16),
        revision=2,
        evaluated_at=datetime(2026, 7, 16, 16, 0, tzinfo=timezone.utc),
        status="done",
        phase="done",
        positions_total=1,
        positions_done=1,
        created_at=datetime(2026, 7, 16, 16, 0, tzinfo=timezone.utc),
    )

    def eval_for(snapshot: PortfolioSnapshot, bias: str) -> PositionEvaluation:
        return PositionEvaluation(
            id=uuid.uuid4(),
            portfolio_snapshot_id=snapshot.id,
            position_id=position_id,
            symbol="AAPL",
            evaluated_at=snapshot.evaluated_at,
            status="done",
            bias_5d=bias,
            attention_score=5 if bias == "bearish" else 0,
            card_summary="test",
            current_price=Decimal("190"),
            day_change_pct=Decimal("1.0"),
        )

    rows = [
        (eval_for(snap_new_r2, "bearish"), snap_new_r2),
        (eval_for(snap_new_r1, "bullish"), snap_new_r1),
        (eval_for(snap_old, "neutral"), snap_old),
    ]

    db = MagicMock()
    db.scalar.return_value = position
    db.execute.return_value.all.return_value = rows

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: user
    client = TestClient(app)
    try:
        response = client.get(f"/v3/positions/{position_id}/history?days=30")
        assert response.status_code == 200
        data = response.json()
        assert data["symbol"] == "AAPL"
        assert len(data["items"]) == 2
        assert data["items"][0]["snapshot_date"] == "2026-07-14"
        assert data["items"][1]["snapshot_date"] == "2026-07-16"
        assert data["items"][1]["revision"] == 2
        assert data["items"][1]["bias_5d"] == "bearish"
        assert data["items"][1]["attention_score"] == 5
    finally:
        app.dependency_overrides.clear()


def test_position_history_foreign_returns_404():
    user = _user()
    db = MagicMock()
    db.scalar.return_value = None

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: user
    client = TestClient(app)
    try:
        response = client.get(f"/v3/positions/{uuid.uuid4()}/history")
        assert response.status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_position_detail_endpoint():
    user = _user()
    portfolio_id = uuid.uuid4()
    position_id = uuid.uuid4()
    position = Position(
        id=position_id,
        portfolio_id=portfolio_id,
        symbol="NVDA",
        shares=Decimal("5"),
        cost_basis_per_share=Decimal("400"),
        acquired_date=None,
        created_at=datetime(2026, 7, 16, 12, 0, tzinfo=timezone.utc),
        updated_at=datetime(2026, 7, 16, 12, 0, tzinfo=timezone.utc),
    )
    from app.models.portfolio import Portfolio

    portfolio = Portfolio(
        id=portfolio_id,
        user_id=user.id,
        name="Demo",
        timezone="America/Los_Angeles",
        weight_preset="balanced",
        email_digest_enabled=False,
        email_digest_hour=8,
        created_at=datetime(2026, 7, 16, 12, 0, tzinfo=timezone.utc),
        updated_at=datetime(2026, 7, 16, 12, 0, tzinfo=timezone.utc),
    )
    evaluation = PositionEvaluation(
        id=uuid.uuid4(),
        portfolio_snapshot_id=uuid.uuid4(),
        position_id=position_id,
        symbol="NVDA",
        evaluated_at=datetime(2026, 7, 16, 16, 0, tzinfo=timezone.utc),
        status="done",
        bias_5d="bullish",
        attention_score=3,
        card_summary="Quiet day.",
    )

    db = MagicMock()
    db.execute.return_value.first.return_value = (position, portfolio)
    db.scalar.return_value = evaluation

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: user
    client = TestClient(app)
    try:
        response = client.get(f"/v3/positions/{position_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["symbol"] == "NVDA"
        assert data["portfolio_name"] == "Demo"
        assert data["latest_evaluation"]["bias_5d"] == "bullish"
        assert data["latest_evaluation"]["card_summary"] == "Quiet day."
    finally:
        app.dependency_overrides.clear()
