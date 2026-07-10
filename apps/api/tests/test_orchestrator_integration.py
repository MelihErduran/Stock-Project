import uuid
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock, patch

from agents.base import AgentOutput, AgentSource
from agents.fusion_result import FusionResult
from agents.fundamentals_output import FundamentalsAgentOutput, FundamentalsMetrics
from agents.macro_output import MacroAgentOutput
from agents.news_output import NewsAgentOutput
from agents.pipeline import PipelineResult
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
        metrics=FundamentalsMetrics(revenue_growth_pct=78.0),
    )
    mock_risk = RiskAgentOutput(
        agent_name="risk_agent",
        symbol="NVDA",
        score=-20,
        confidence=0.5,
        summary="Moderate risk.",
        risk_penalty=20,
        risk_note="Moderate risk factors present - proceed with caution.",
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

    mock_result = PipelineResult(
        technical_input=MagicMock(),
        technical=mock_technical,
        news=mock_news,
        macro=mock_macro,
        fundamentals=mock_fundamentals,
        risk=mock_risk,
        fusion=mock_fusion,
    )

    with patch(
        "app.services.signal_orchestrator.run_signal_pipeline",
        return_value=mock_result,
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


def test_orchestrator_passes_selected_llm_provider_to_pipeline():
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
    db.add.side_effect = lambda obj: None
    db.refresh.side_effect = lambda obj: setattr(obj, "id", uuid.uuid4())

    mock_technical = AgentOutput(
        agent_name="technical_agent",
        symbol="NVDA",
        score=78,
        confidence=0.78,
        summary="Trend aligned.",
        sources=[AgentSource(title="TradingView webhook")],
    )
    mock_result = PipelineResult(
        technical_input=MagicMock(),
        technical=mock_technical,
        news=NewsAgentOutput(
            agent_name="news_agent",
            symbol="NVDA",
            score=0,
            confidence=0.5,
            summary="News ok",
            catalyst="none",
        ),
        macro=MacroAgentOutput(
            agent_name="macro_agent",
            symbol="NVDA",
            score=0,
            confidence=0.5,
            summary="Macro ok",
            regime_label="neutral",
        ),
        fundamentals=FundamentalsAgentOutput(
            agent_name="fundamentals_agent",
            symbol="NVDA",
            score=0,
            confidence=0.5,
            summary="Fundamentals ok",
            quality_label="strong",
        ),
        risk=RiskAgentOutput(
            agent_name="risk_agent",
            symbol="NVDA",
            score=0,
            confidence=0.5,
            summary="Risk ok",
            risk_penalty=0,
            risk_note="Low risk",
        ),
        fusion=FusionResult(
            final_score=10,
            signal_label="neutral",
            confidence=0.5,
            explanation="Test",
            risk_level="low",
            invalidation_condition="N/A",
            recommended_mode="paper_trade_only",
        ),
    )

    with (
        patch("app.services.signal_orchestrator.settings") as mock_settings,
        patch(
            "app.services.signal_orchestrator.run_signal_pipeline",
            return_value=mock_result,
        ) as mock_pipeline,
        patch("app.services.signal_orchestrator.send_signal_alert"),
    ):
        mock_settings.llm_provider = "grok"
        mock_settings.gemini_api_key = ""
        mock_settings.gemini_model = "gemini-3.5-flash"
        mock_settings.xai_api_key = "xai-test"
        mock_settings.xai_model = "grok-3-mini"
        mock_settings.finnhub_api_key = "finnhub"
        mock_settings.news_lookback_days = 7
        mock_settings.macro_lookahead_days = 14
        mock_settings.earnings_risk_hours = 48

        process_technical_signal(db, technical_signal_id)

    kwargs = mock_pipeline.call_args.kwargs
    assert kwargs["api_key"] == "xai-test"
    assert kwargs["model"] == "grok-3-mini"
    assert kwargs["llm_provider"] == "grok"
