import uuid
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.main import app
from app.models.paper_trade import PaperTrade
from app.models.signal_run import SignalRun
from app.models.technical_signal import TechnicalSignal
from app.services.paper_trades import compute_pnl_percent

client = TestClient(app)


def test_compute_pnl_percent_long():
    pnl = compute_pnl_percent(Decimal("100"), Decimal("100"), Decimal("110"))
    assert pnl == Decimal("10.0000")


def test_compute_pnl_percent_short():
    pnl = compute_pnl_percent("short", Decimal("100"), Decimal("90"))
    assert pnl == Decimal("10.0000")


def test_open_paper_trade_requires_entry_price_when_missing_signal_price():
    from app.db import get_db

    run_id = uuid.uuid4()
    signal_run = SignalRun(
        id=run_id,
        symbol="ZZZZ",
        final_score=55,
        signal_label="cautious_bullish",
        confidence=Decimal("0.75"),
        explanation="Blended signal",
        risk_level="medium",
        invalidation_condition="Break support",
        recommended_mode="paper_trade_only",
        created_at=datetime(2026, 7, 7, 12, 0, tzinfo=timezone.utc),
    )

    db = MagicMock()
    db.get.return_value = signal_run
    db.scalars.return_value.first.return_value = None

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        response = client.post(
            "/paper-trades",
            json={"signal_run_id": str(run_id)},
        )
        assert response.status_code == 400
        assert "derive entry price" in response.json()["detail"]
    finally:
        app.dependency_overrides.clear()


def test_open_paper_trade_uses_reference_price_for_known_symbol():
    from app.db import get_db

    run_id = uuid.uuid4()
    signal_run = SignalRun(
        id=run_id,
        symbol="NVDA",
        final_score=55,
        signal_label="cautious_bullish",
        confidence=Decimal("0.75"),
        explanation="Blended signal",
        risk_level="medium",
        invalidation_condition="Break support",
        recommended_mode="paper_trade_only",
        created_at=datetime(2026, 7, 7, 12, 0, tzinfo=timezone.utc),
    )

    db = MagicMock()
    db.get.return_value = signal_run
    db.scalars.return_value.first.return_value = None

    def add_side_effect(trade):
        trade.id = uuid.uuid4()
        trade.created_at = datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc)

    db.add.side_effect = add_side_effect
    db.refresh.side_effect = lambda trade: None

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        response = client.post(
            "/paper-trades",
            json={"signal_run_id": str(run_id)},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["symbol"] == "NVDA"
        assert data["status"] == "open"
        assert float(data["entry_price"]) > 0
        assert data["pricing_model"] == "gbm"
    finally:
        app.dependency_overrides.clear()


def test_open_paper_trade_uses_derived_price():
    from app.db import get_db

    run_id = uuid.uuid4()
    technical_id = uuid.uuid4()
    signal_run = SignalRun(
        id=run_id,
        technical_signal_id=technical_id,
        symbol="NVDA",
        final_score=55,
        signal_label="cautious_bullish",
        confidence=Decimal("0.75"),
        explanation="Blended signal",
        risk_level="medium",
        invalidation_condition="Break support",
        recommended_mode="paper_trade_only",
        created_at=datetime(2026, 7, 7, 12, 0, tzinfo=timezone.utc),
    )
    technical_signal = TechnicalSignal(
        id=technical_id,
        symbol="NVDA",
        source="tradingview",
        timeframe="1D",
        signal="bullish",
        technical_score=70,
        trend_score=1,
        momentum_score=1,
        volume_score=1,
        relative_volume=Decimal("2.0"),
        atr=Decimal("12.5"),
        price=Decimal("125.50"),
        bar_time=datetime(2026, 7, 7, 12, 0, tzinfo=timezone.utc),
        received_at=datetime(2026, 7, 7, 12, 0, tzinfo=timezone.utc),
    )

    db = MagicMock()

    def get_side_effect(model, obj_id):
        if model is SignalRun:
            return signal_run
        if model is TechnicalSignal:
            return technical_signal
        return None

    db.get.side_effect = get_side_effect
    db.scalars.return_value.first.return_value = None

    created_trade = PaperTrade(
        id=uuid.uuid4(),
        signal_run_id=run_id,
        symbol="NVDA",
        direction="long",
        entry_price=Decimal("125.50"),
        entry_time=datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc),
        status="open",
        created_at=datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc),
    )

    def add_side_effect(trade):
        trade.id = created_trade.id
        trade.created_at = created_trade.created_at

    db.add.side_effect = add_side_effect

    def refresh_side_effect(trade):
        trade.id = created_trade.id
        trade.created_at = created_trade.created_at

    db.refresh.side_effect = refresh_side_effect

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        response = client.post(
            "/paper-trades",
            json={"signal_run_id": str(run_id)},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["symbol"] == "NVDA"
        assert data["status"] == "open"
        assert data["entry_price"] in {"125.50", "125.5000"}
    finally:
        app.dependency_overrides.clear()


def test_close_paper_trade_computes_pnl_with_auto_exit():
    from app.db import get_db

    trade_id = uuid.uuid4()
    run_id = uuid.uuid4()
    trade = PaperTrade(
        id=trade_id,
        signal_run_id=run_id,
        symbol="NVDA",
        direction="long",
        entry_price=Decimal("100"),
        entry_time=datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc),
        status="open",
        created_at=datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc),
    )
    signal_run = SignalRun(
        id=run_id,
        symbol="NVDA",
        final_score=60,
        signal_label="cautious_bullish",
        confidence=Decimal("0.75"),
        explanation="Blended signal",
        risk_level="medium",
        invalidation_condition="Break support",
        recommended_mode="paper_trade_only",
        created_at=datetime(2026, 7, 7, 12, 0, tzinfo=timezone.utc),
    )

    db = MagicMock()

    def get_side_effect(model, obj_id):
        if model is PaperTrade:
            return trade
        if model is SignalRun:
            return signal_run
        return None

    db.get.side_effect = get_side_effect

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        response = client.patch(
            f"/paper-trades/{trade_id}/close",
            json={},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "closed"
        assert data["exit_price"] is not None
        assert data["pnl_percent"] is not None
    finally:
        app.dependency_overrides.clear()


def test_signal_detail_includes_paper_trade_status():
    from decimal import Decimal

    from app.db import get_db

    from app.models.agent_output import AgentOutputRecord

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
        sources=[],
        raw_json={},
    )
    paper_trade = PaperTrade(
        id=uuid.uuid4(),
        signal_run_id=run_id,
        symbol="AAPL",
        direction="long",
        entry_price=Decimal("150"),
        entry_time=datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc),
        status="open",
        created_at=datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc),
    )

    db = MagicMock()
    db.get.return_value = signal_run
    db.scalars.return_value.all.return_value = [news_output]
    db.scalars.return_value.first.return_value = paper_trade

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        response = client.get(f"/signals/{run_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["paper_trade_status"] == "open"
        assert data["paper_trade"]["symbol"] == "AAPL"
    finally:
        app.dependency_overrides.clear()
