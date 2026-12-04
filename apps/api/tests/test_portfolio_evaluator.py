import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock, patch

from agents.base import AgentOutput, AgentSource
from agents.fusion_result import FusionResult
from agents.fundamentals_output import FundamentalsAgentOutput, FundamentalsMetrics
from agents.macro_output import MacroAgentOutput
from agents.news_output import NewsAgentOutput
from agents.pipeline import MultiHorizonPipelineResult
from agents.risk_output import RiskAgentOutput
from agents.technical_input import TechnicalSignalInput
from fastapi.testclient import TestClient

from app.db import get_db
from app.dependencies.auth import get_current_user
from app.main import app
from app.models.evaluation_job import EvaluationJob
from app.models.portfolio import Portfolio
from app.models.portfolio_snapshot import PortfolioSnapshot
from app.models.position import Position
from app.models.position_evaluation import PositionEvaluation
from app.models.user import User
from app.services.portfolio_evaluator import (
    enqueue_portfolio_refresh,
    process_evaluation_job,
)
from backtest.technical_replay import LatestDailyBar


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


def _portfolio(user: User) -> Portfolio:
    now = datetime(2026, 7, 16, 12, 0, tzinfo=timezone.utc)
    portfolio = Portfolio(
        id=uuid.uuid4(),
        user_id=user.id,
        name="Core",
        timezone="America/New_York",
        weight_preset="balanced",
        email_digest_enabled=False,
        email_digest_hour=8,
        created_at=now,
        updated_at=now,
    )
    position = Position(
        id=uuid.uuid4(),
        portfolio_id=portfolio.id,
        symbol="AAPL",
        shares=Decimal("10"),
        cost_basis_per_share=Decimal("150"),
        acquired_date=date(2024, 1, 1),
        created_at=now,
        updated_at=now,
    )
    portfolio.positions = [position]
    portfolio.user = user
    return portfolio


def _pipeline_result(symbol: str = "AAPL") -> MultiHorizonPipelineResult:
    technical_input = TechnicalSignalInput(
        symbol=symbol,
        timeframe="1D",
        signal="bullish",
        technical_score=72,
        trend_score=1,
        momentum_score=1,
        volume_score=0,
        relative_volume=1.2,
        atr=2.5,
        bar_time=datetime(2026, 7, 15, 20, 0, tzinfo=timezone.utc),
        source="yfinance",
    )
    technical = AgentOutput(
        agent_name="technical_agent",
        symbol=symbol,
        score=72,
        confidence=0.8,
        summary="Bullish technicals",
        sources=[AgentSource(title="yfinance daily bar")],
    )
    news = NewsAgentOutput(
        agent_name="news_agent",
        symbol=symbol,
        score=10,
        confidence=0.5,
        summary="Quiet news",
        catalyst="none",
    )
    macro = MacroAgentOutput(
        agent_name="macro_agent",
        symbol=symbol,
        score=0,
        confidence=0.5,
        summary="Neutral macro",
        regime_label="neutral",
    )
    fundamentals = FundamentalsAgentOutput(
        agent_name="fundamentals_agent",
        symbol=symbol,
        score=20,
        confidence=0.6,
        summary="Solid fundamentals",
        quality_label="neutral",
        metrics=FundamentalsMetrics(),
    )
    risk = RiskAgentOutput(
        agent_name="risk_agent",
        symbol=symbol,
        score=0,
        confidence=0.7,
        summary="No major risks",
        risk_penalty=0,
        risk_note="Clear",
    )
    fusion_1d = FusionResult(
        final_score=60,
        signal_label="cautious_bullish",
        confidence=0.70,
        explanation="Near-term constructive.",
        risk_level="medium",
        invalidation_condition="Break below support",
    )
    fusion_5d = FusionResult(
        final_score=55,
        signal_label="cautious_bullish",
        confidence=0.74,
        explanation="Constructive bias on balance.",
        risk_level="medium",
        invalidation_condition="Break below support",
    )
    fusion_20d = FusionResult(
        final_score=40,
        signal_label="cautious_bullish",
        confidence=0.66,
        explanation="Longer-term constructive.",
        risk_level="medium",
        invalidation_condition="Break below support",
    )
    return MultiHorizonPipelineResult(
        technical_input=technical_input,
        technical=technical,
        news=news,
        macro=macro,
        fundamentals=fundamentals,
        risk=risk,
        fusion_1d=fusion_1d,
        fusion_5d=fusion_5d,
        fusion_20d=fusion_20d,
    )


def _latest_bar(symbol: str = "AAPL") -> LatestDailyBar:
    result = _pipeline_result(symbol)
    return LatestDailyBar(
        technical_input=result.technical_input,
        current_price=190.25,
        previous_close=188.0,
        day_change_pct=1.1968,
        realized_vol_30d=0.012,
    )


def _client_for(user: User, db: MagicMock) -> TestClient:
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: user
    return TestClient(app)


def _clear() -> None:
    app.dependency_overrides.clear()


def test_refresh_returns_202_and_enqueues_job():
    user = _user()
    portfolio = _portfolio(user)
    db = MagicMock()

    created: dict[str, object] = {}

    def add(obj):
        if isinstance(obj, PortfolioSnapshot):
            obj.id = uuid.uuid4()
            created["snapshot"] = obj
        elif isinstance(obj, EvaluationJob):
            obj.id = uuid.uuid4()
            created["job"] = obj
        elif isinstance(obj, PositionEvaluation):
            obj.id = uuid.uuid4()

    def flush():
        snapshot = created.get("snapshot")
        if isinstance(snapshot, PortfolioSnapshot) and snapshot.id is None:
            snapshot.id = uuid.uuid4()

    def refresh(obj):
        now = datetime(2026, 7, 16, 16, 0, tzinfo=timezone.utc)
        if isinstance(obj, PortfolioSnapshot):
            obj.created_at = now
        if isinstance(obj, EvaluationJob):
            obj.created_at = now

    db.scalar.side_effect = [portfolio, None, 0]
    db.add.side_effect = add
    db.flush.side_effect = flush
    db.refresh.side_effect = refresh

    client = _client_for(user, db)
    try:
        with (
            patch(
                "app.routes.snapshots.process_evaluation_job",
                return_value=None,
            ),
            patch(
                "app.routes.snapshots.consume_manual_refresh",
                return_value=None,
            ),
        ):
            response = client.post(f"/v3/portfolios/{portfolio.id}/refresh")
        assert response.status_code == 202
        data = response.json()
        assert data["status"] == "accepted"
        assert "snapshot_id" in data
        assert "job_id" in data
        snapshot = created["snapshot"]
        assert isinstance(snapshot, PortfolioSnapshot)
        assert snapshot.status == "running"
        assert snapshot.positions_total == 1
        assert snapshot.revision == 1
    finally:
        _clear()


def test_process_evaluation_job_persists_three_horizon_biases():
    user = _user()
    portfolio = _portfolio(user)
    position = portfolio.positions[0]
    snapshot = PortfolioSnapshot(
        id=uuid.uuid4(),
        portfolio_id=portfolio.id,
        snapshot_date=date(2026, 7, 16),
        revision=1,
        evaluated_at=datetime(2026, 7, 16, 16, 0, tzinfo=timezone.utc),
        status="running",
        phase="fetching_prices",
        positions_total=1,
        positions_done=0,
        cache_hits=0,
        cache_misses=0,
    )
    evaluation = PositionEvaluation(
        id=uuid.uuid4(),
        portfolio_snapshot_id=snapshot.id,
        position_id=position.id,
        symbol="AAPL",
        evaluated_at=datetime(2026, 7, 16, 16, 0, tzinfo=timezone.utc),
        status="pending",
    )
    snapshot.position_evaluations = [evaluation]
    job = EvaluationJob(
        id=uuid.uuid4(),
        portfolio_id=portfolio.id,
        snapshot_id=snapshot.id,
        trigger="manual_refresh",
        status="queued",
        idempotency_key="test-key",
        priority=100,
        attempts=0,
    )

    db = MagicMock()
    db.get.return_value = job
    # snapshot, portfolio, then the post-loop cancellation status check
    db.scalar.side_effect = [snapshot, portfolio, "running"]

    with (
        patch(
            "app.services.portfolio_evaluator.fetch_latest_daily_bar",
            return_value=_latest_bar(),
        ),
        patch(
            "app.services.portfolio_evaluator.load_cached_multi_horizon",
            return_value=None,
        ),
        patch(
            "app.services.portfolio_evaluator.save_cached_multi_horizon",
        ) as save_cache,
        patch(
            "app.services.portfolio_evaluator.run_multi_horizon_pipeline",
            return_value=_pipeline_result(),
        ) as run_pipeline,
        patch(
            "app.services.portfolio_evaluator.find_prior_position_evaluation",
            return_value=None,
        ),
        patch(
            "app.services.portfolio_evaluator.resolve_llm_credentials",
            return_value=("test-gemini-key", "gemini-3.5-flash", "gemini"),
        ),
        patch(
            "app.services.portfolio_evaluator.apply_snapshot_metrics",
            return_value={},
        ),
        patch(
            "app.services.portfolio_evaluator.run_portfolio_agent_for_snapshot",
            return_value={
                "agent_name": "portfolio_agent",
                "headline": "Steady.",
                "verdict": "steady",
                "confidence": 0.7,
                "sections": {
                    "concentration_note": "ok",
                    "sector_note": "ok",
                    "macro_note": "ok",
                    "earnings_cluster_note": "ok",
                    "cross_position_themes": [],
                },
                "risk_flags": [],
                "sources": [],
                "compliance_note": "Research only.",
            },
        ),
    ):
        result = process_evaluation_job(db, job.id)

    assert result is snapshot
    assert snapshot.status == "done"
    assert snapshot.phase == "done"
    assert snapshot.positions_done == 1
    assert snapshot.cache_misses == 1
    assert snapshot.cache_hits == 0
    assert evaluation.status == "done"
    assert evaluation.bias_1d == "bullish"
    assert evaluation.bias_5d == "bullish"
    assert evaluation.bias_20d == "bullish"
    assert evaluation.confidence_5d == Decimal("0.740")
    assert evaluation.current_price == Decimal("190.2500")
    assert evaluation.fusion_1d_json is not None
    assert evaluation.fusion_5d_json is not None
    assert evaluation.fusion_20d_json is not None
    assert evaluation.attention_score == 0
    assert evaluation.card_summary == "Initial evaluation; no prior day to compare."
    assert job.status == "done"
    run_pipeline.assert_called_once()
    save_cache.assert_called_once()


def test_process_evaluation_job_marks_partial_on_position_failure():
    user = _user()
    portfolio = _portfolio(user)
    position = portfolio.positions[0]
    snapshot = PortfolioSnapshot(
        id=uuid.uuid4(),
        portfolio_id=portfolio.id,
        snapshot_date=date(2026, 7, 16),
        revision=1,
        evaluated_at=datetime(2026, 7, 16, 16, 0, tzinfo=timezone.utc),
        status="running",
        phase="fetching_prices",
        positions_total=1,
        positions_done=0,
    )
    evaluation = PositionEvaluation(
        id=uuid.uuid4(),
        portfolio_snapshot_id=snapshot.id,
        position_id=position.id,
        symbol="AAPL",
        evaluated_at=datetime(2026, 7, 16, 16, 0, tzinfo=timezone.utc),
        status="pending",
    )
    snapshot.position_evaluations = [evaluation]
    job = EvaluationJob(
        id=uuid.uuid4(),
        portfolio_id=portfolio.id,
        snapshot_id=snapshot.id,
        trigger="manual_refresh",
        status="queued",
        idempotency_key="test-key-2",
        priority=100,
        attempts=0,
    )
    db = MagicMock()
    db.get.return_value = job
    # snapshot, portfolio, then the post-loop cancellation status check
    db.scalar.side_effect = [snapshot, portfolio, "running"]

    with (
        patch(
            "app.services.portfolio_evaluator.fetch_latest_daily_bar",
            side_effect=ValueError("no price data"),
        ),
        patch(
            "app.services.portfolio_evaluator.resolve_llm_credentials",
            return_value=("test-gemini-key", "gemini-3.5-flash", "gemini"),
        ),
        patch(
            "app.services.portfolio_evaluator.apply_snapshot_metrics",
            return_value={},
        ),
        patch(
            "app.services.portfolio_evaluator.run_portfolio_agent_for_snapshot",
            return_value={"agent_name": "portfolio_agent", "verdict": "steady"},
        ),
    ):
        process_evaluation_job(db, job.id)

    assert evaluation.status == "failed"
    assert evaluation.error == "no price data"
    assert snapshot.status == "failed"
    assert snapshot.phase == "done"


def test_snapshot_status_endpoint():
    user = _user()
    snapshot = PortfolioSnapshot(
        id=uuid.uuid4(),
        portfolio_id=uuid.uuid4(),
        snapshot_date=date(2026, 7, 16),
        revision=2,
        evaluated_at=datetime(2026, 7, 16, 16, 0, tzinfo=timezone.utc),
        status="running",
        phase="evaluating_positions",
        positions_total=3,
        positions_done=1,
        cache_hits=0,
        cache_misses=1,
        created_at=datetime(2026, 7, 16, 16, 0, tzinfo=timezone.utc),
    )
    db = MagicMock()
    db.scalar.return_value = snapshot
    client = _client_for(user, db)
    try:
        response = client.get(f"/v3/snapshots/{snapshot.id}/status")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "running"
        assert data["phase"] == "evaluating_positions"
        assert data["positions_total"] == 3
        assert data["positions_done"] == 1
        assert data["revision"] == 2
    finally:
        _clear()


def test_cancel_running_snapshot():
    user = _user()
    snapshot_id = uuid.uuid4()
    portfolio_id = uuid.uuid4()
    eval_pending = PositionEvaluation(
        id=uuid.uuid4(),
        portfolio_snapshot_id=snapshot_id,
        position_id=uuid.uuid4(),
        symbol="AAPL",
        evaluated_at=datetime(2026, 7, 16, 16, 0, tzinfo=timezone.utc),
        status="pending",
    )
    eval_done = PositionEvaluation(
        id=uuid.uuid4(),
        portfolio_snapshot_id=snapshot_id,
        position_id=uuid.uuid4(),
        symbol="MSFT",
        evaluated_at=datetime(2026, 7, 16, 16, 0, tzinfo=timezone.utc),
        status="done",
    )
    snapshot = PortfolioSnapshot(
        id=snapshot_id,
        portfolio_id=portfolio_id,
        snapshot_date=date(2026, 7, 16),
        revision=1,
        evaluated_at=datetime(2026, 7, 16, 16, 0, tzinfo=timezone.utc),
        status="running",
        phase="evaluating_positions",
        positions_total=2,
        positions_done=1,
        cache_hits=0,
        cache_misses=1,
        created_at=datetime(2026, 7, 16, 16, 0, tzinfo=timezone.utc),
    )
    snapshot.position_evaluations = [eval_pending, eval_done]
    job = EvaluationJob(
        id=uuid.uuid4(),
        portfolio_id=portfolio_id,
        snapshot_id=snapshot_id,
        trigger="manual_refresh",
        status="running",
        idempotency_key="test-cancel",
        priority=50,
    )

    db = MagicMock()
    db.scalar.return_value = snapshot
    db.scalars.return_value.all.return_value = [job]

    client = _client_for(user, db)
    try:
        response = client.post(f"/v3/snapshots/{snapshot.id}/cancel")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "cancelled"
        assert data["error"] == "Stopped by user"
        assert eval_pending.status == "failed"
        assert eval_pending.error == "Stopped by user"
        assert eval_done.status == "done"
        assert job.status == "cancelled"
    finally:
        _clear()


def test_cancel_non_running_snapshot_conflicts():
    user = _user()
    snapshot = PortfolioSnapshot(
        id=uuid.uuid4(),
        portfolio_id=uuid.uuid4(),
        snapshot_date=date(2026, 7, 16),
        revision=1,
        evaluated_at=datetime(2026, 7, 16, 16, 0, tzinfo=timezone.utc),
        status="done",
        phase="done",
        positions_total=1,
        positions_done=1,
        cache_hits=0,
        cache_misses=0,
        created_at=datetime(2026, 7, 16, 16, 0, tzinfo=timezone.utc),
    )
    snapshot.position_evaluations = []
    db = MagicMock()
    db.scalar.return_value = snapshot
    client = _client_for(user, db)
    try:
        response = client.post(f"/v3/snapshots/{snapshot.id}/cancel")
        assert response.status_code == 409
    finally:
        _clear()

    user = _user()
    portfolio = _portfolio(user)
    db = MagicMock()
    # idempotency miss, then max revision = 2
    db.scalar.side_effect = [None, 2]

    def add(obj):
        if isinstance(obj, (PortfolioSnapshot, EvaluationJob, PositionEvaluation)):
            obj.id = uuid.uuid4()

    db.add.side_effect = add
    db.refresh.side_effect = lambda obj: None

    snapshot, job = enqueue_portfolio_refresh(
        db, portfolio=portfolio, trigger="manual_refresh"
    )
    assert snapshot.revision == 3
    assert job.trigger == "manual_refresh"
