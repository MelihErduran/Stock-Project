import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.main import app
from app.models.agent_output import AgentOutputRecord
from app.models.signal_run import SignalRun

client = TestClient(app)


def test_signal_detail_not_found():
    from app.db import get_db

    db = MagicMock()
    db.get.return_value = None

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        response = client.get(f"/signals/{uuid.uuid4()}")
        assert response.status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_signal_detail_returns_agent_outputs():
    from decimal import Decimal

    from app.db import get_db

    run_id = uuid.uuid4()
    signal_run = SignalRun(
        id=run_id,
        symbol="AAPL",
        final_score=55,
        signal_label="cautious_bullish",
        confidence=Decimal("0.75"),
        explanation="Blended signal",
        risk_level="medium",
        invalidation_condition="Break support",
        recommended_mode="paper_trade_only",
        created_at=datetime(2026, 7, 7, 12, 0, tzinfo=timezone.utc),
    )
    news_output = AgentOutputRecord(
        signal_run_id=run_id,
        agent_name="news_agent",
        symbol="AAPL",
        score=40,
        confidence=Decimal("0.70"),
        summary="Recent positive headlines.",
        risks=[],
        sources=[{"title": "AAPL news", "url": "https://example.com", "published_at": None}],
        raw_json={"catalyst": "earnings", "agent_name": "news_agent"},
    )

    db = MagicMock()
    db.get.return_value = signal_run
    scalars_result = MagicMock()
    scalars_result.all.return_value = [news_output]
    scalars_result.first.return_value = None
    db.scalars.return_value = scalars_result

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        response = client.get(f"/signals/{run_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["signal"]["symbol"] == "AAPL"
        assert len(data["agent_outputs"]) == 1
        assert data["agent_outputs"][0]["agent_name"] == "news_agent"
        assert data["agent_outputs"][0]["raw_json"]["catalyst"] == "earnings"
        assert data["paper_trade_status"] == "none"
        assert data["paper_trade"] is None
    finally:
        app.dependency_overrides.clear()
