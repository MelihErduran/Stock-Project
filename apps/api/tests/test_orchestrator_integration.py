import uuid
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock, patch

from agents.base import AgentOutput, AgentSource
from agents.fusion_result import FusionResult

from app.models.technical_signal import TechnicalSignal
from app.services.signal_orchestrator import process_technical_signal


def test_orchestrator_persists_signal_run_and_agent_outputs():
    technical_signal_id = uuid.uuid4()
    technical_signal = TechnicalSignal(
        id=technical_signal_id,
        symbol="NVDA",
        source="tradingview",
        timeframe="1D",
        signal="bullish",
        technical_score=78,
        trend_score=1,
        momentum_score=1,
        volume_score=1,
        relative_volume=Decimal("2.40"),
        atr=Decimal("12.5000"),
        bar_time=datetime(2026, 7, 6, 20, 0, tzinfo=timezone.utc),
    )

    db = MagicMock()
    db.get.return_value = technical_signal

    mock_technical = AgentOutput(
        agent_name="technical_agent",
        symbol="NVDA",
        score=78,
        confidence=0.78,
        summary="Trend and volume aligned.",
        positive_factors=["EMA trend positive"],
        sources=[AgentSource(title="TradingView webhook")],
    )
    mock_fusion = FusionResult(
        final_score=78,
        signal_label="strong_bullish",
        confidence=0.78,
        explanation="Trend and volume aligned.",
        risk_level="low",
        invalidation_condition="Close below support.",
    )

    added: list = []
    db.add.side_effect = lambda obj: added.append(obj)

    def _refresh(obj):
        if not getattr(obj, "id", None):
            obj.id = uuid.uuid4()

    db.refresh.side_effect = _refresh

    with (
        patch("app.services.signal_orchestrator.run_technical_agent", return_value=mock_technical),
        patch("app.services.signal_orchestrator.run_fusion_v0", return_value=mock_fusion),
    ):
        signal_run = process_technical_signal(db, technical_signal_id)

    assert signal_run is not None
    assert signal_run.signal_label == "strong_bullish"
    assert len(added) == 3  # signal_run + 2 agent_outputs
    agent_names = {
        obj.agent_name for obj in added if getattr(obj, "agent_name", None)
    }
    assert agent_names == {"technical_agent", "fusion_agent"}
    db.commit.assert_called_once()
