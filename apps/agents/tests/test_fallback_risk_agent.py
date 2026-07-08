from datetime import datetime, timezone

from agents.base import AgentOutput
from agents.fallback import fallback_risk_agent
from agents.fundamentals_output import FundamentalsAgentOutput
from agents.macro_output import MacroAgentOutput
from agents.technical_input import TechnicalSignalInput


def _technical_input(**overrides) -> TechnicalSignalInput:
    base = {
        "symbol": "NVDA",
        "timeframe": "1D",
        "signal": "bullish",
        "technical_score": 78,
        "trend_score": 1,
        "momentum_score": 1,
        "volume_score": 1,
        "relative_volume": 2.4,
        "atr": 12.5,
        "bar_time": datetime(2026, 7, 29, 12, 0, tzinfo=timezone.utc),
        "source": "tradingview",
    }
    base.update(overrides)
    return TechnicalSignalInput(**base)


def test_fomc_triggers_no_trade_and_confidence_cap():
    technical = AgentOutput(
        agent_name="technical_agent",
        symbol="NVDA",
        score=78,
        confidence=0.8,
        summary="Strong trend.",
    )
    news = AgentOutput(
        agent_name="news_agent",
        symbol="NVDA",
        score=40,
        confidence=0.6,
        summary="Positive headlines.",
    )
    macro = MacroAgentOutput(
        agent_name="macro_agent",
        symbol="NVDA",
        score=-60,
        confidence=0.7,
        summary="FOMC imminent.",
        regime_label="event_risk_high",
        risk_flags=["FOMC decision within 12 hours"],
    )
    fundamentals = FundamentalsAgentOutput(
        agent_name="fundamentals_agent",
        symbol="NVDA",
        score=40,
        confidence=0.55,
        summary="Strong fundamentals.",
        quality_label="strong",
    )

    output = fallback_risk_agent(
        _technical_input(),
        technical,
        news,
        macro,
        fundamentals,
    )

    assert output.no_trade_flag is True
    assert output.confidence_cap == 0.55
    assert output.risk_penalty >= 45
    assert any("FOMC" in factor for factor in output.risk_factors)


def test_earnings_plus_low_volume_watch_only_eligible():
    technical = AgentOutput(
        agent_name="technical_agent",
        symbol="NVDA",
        score=78,
        confidence=0.8,
        summary="Strong trend.",
    )
    news = AgentOutput(
        agent_name="news_agent",
        symbol="NVDA",
        score=40,
        confidence=0.6,
        summary="Positive headlines.",
    )
    macro = MacroAgentOutput(
        agent_name="macro_agent",
        symbol="NVDA",
        score=0,
        confidence=0.5,
        summary="Calm macro.",
        regime_label="neutral",
    )
    fundamentals = FundamentalsAgentOutput(
        agent_name="fundamentals_agent",
        symbol="NVDA",
        score=-50,
        confidence=0.6,
        summary="Earnings imminent.",
        quality_label="earnings_risk_high",
        earnings_risk_flag=True,
        risk_flags=["Earnings within 24 hours"],
    )

    output = fallback_risk_agent(
        _technical_input(relative_volume=0.8),
        technical,
        news,
        macro,
        fundamentals,
    )

    assert output.confidence_cap == 0.60
    assert output.no_trade_flag is True
    assert output.risk_penalty >= 50


def test_agent_disagreement_adds_penalty():
    technical = AgentOutput(
        agent_name="technical_agent",
        symbol="NVDA",
        score=80,
        confidence=0.8,
        summary="Bullish.",
    )
    news = AgentOutput(
        agent_name="news_agent",
        symbol="NVDA",
        score=-60,
        confidence=0.6,
        summary="Negative headlines.",
    )
    macro = MacroAgentOutput(
        agent_name="macro_agent",
        symbol="NVDA",
        score=50,
        confidence=0.5,
        summary="Risk on.",
        regime_label="risk_on",
    )
    fundamentals = FundamentalsAgentOutput(
        agent_name="fundamentals_agent",
        symbol="NVDA",
        score=-40,
        confidence=0.55,
        summary="Weak quality.",
        quality_label="weak",
    )

    output = fallback_risk_agent(
        _technical_input(),
        technical,
        news,
        macro,
        fundamentals,
    )

    assert output.risk_penalty > 0
    assert any("disagreement" in factor.lower() for factor in output.risk_factors)
