import uuid
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock, patch

from agents.base import AgentOutput, AgentSource
from agents.fusion_result import FusionResult
from agents.fundamentals_output import FundamentalsAgentOutput
from agents.macro_output import MacroAgentOutput
from agents.news_output import NewsAgentOutput
from agents.risk_output import RiskAgentOutput

from app.models.technical_signal import TechnicalSignal
from app.services.signal_orchestrator import process_technical_signal


def test_orchestrator_persists_six_agent_outputs():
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
        sources=[AgentSource(title="TradingView webhook")],
    )
    mock_news = NewsAgentOutput(
        agent_name="news_agent",
        symbol="NVDA",
        score=50,
        confidence=0.65,
        summary="Positive earnings headlines.",
        sources=[AgentSource(title="Earnings beat", url="https://example.com")],
        catalyst="earnings",
    )
    mock_macro = MacroAgentOutput(
        agent_name="macro_agent",
        symbol="NVDA",
        score=-20,
        confidence=0.6,
        summary="CPI release approaching.",
        regime_label="risk_off",
        risk_flags=["US CPI Release within 48 hours"],
    )
    mock_fundamentals = FundamentalsAgentOutput(
        agent_name="fundamentals_agent",
        symbol="NVDA",
        score=40,
        confidence=0.55,
        summary="Strong revenue growth.",
        quality_label="strong",
        metrics={"revenue_growth_pct": 78.0},
    )
    mock_risk = RiskAgentOutput(
        agent_name="risk_agent",
        symbol="NVDA",
        score=-20,
        confidence=0.5,
        summary="Moderate risk.",
        risk_penalty=20,
        risk_note="Moderate risk factors present — proceed with caution.",
    )
    mock_fusion = FusionResult(
        final_score=48,
        signal_label="cautious_bullish",
        confidence=0.58,
        explanation="Technical, news, macro, fundamentals, and risk considered.",
        risk_level="medium",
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
        patch("app.services.signal_orchestrator.fetch_company_news", return_value=[]),
        patch("app.services.signal_orchestrator.run_news_agent", return_value=mock_news),
        patch("app.services.signal_orchestrator.get_upcoming_macro_events", return_value=[]),
        patch("app.services.signal_orchestrator.run_macro_agent", return_value=mock_macro),
        patch("app.services.signal_orchestrator.fetch_fundamentals", return_value=None),
        patch("app.services.signal_orchestrator.run_fundamentals_agent", return_value=mock_fundamentals),
        patch("app.services.signal_orchestrator.run_risk_agent", return_value=mock_risk),
        patch("app.services.signal_orchestrator.run_fusion_v4", return_value=mock_fusion),
    ):
        signal_run = process_technical_signal(db, technical_signal_id)

    assert signal_run is not None
    assert signal_run.signal_label == "cautious_bullish"
    assert len(added) == 8  # signal_run + 6 agent outputs + alert log
    agent_names = {
        obj.agent_name for obj in added if getattr(obj, "agent_name", None)
    }
    assert agent_names == {
        "technical_agent",
        "news_agent",
        "macro_agent",
        "fundamentals_agent",
        "risk_agent",
        "fusion_agent",
    }
    db.commit.assert_called()
    assert db.commit.call_count == 2  # signal run + alert log
