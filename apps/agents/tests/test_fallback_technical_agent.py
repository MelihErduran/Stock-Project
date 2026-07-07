from datetime import datetime, timezone

from agents.fallback import fallback_fusion_v0, fallback_technical_agent
from agents.base import AgentOutput
from agents.technical_input import TechnicalSignalInput


def _sample_input(**overrides) -> TechnicalSignalInput:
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
        "bar_time": datetime(2026, 7, 6, 20, 0, tzinfo=timezone.utc),
    }
    base.update(overrides)
    return TechnicalSignalInput(**base)


def test_bullish_score_maps_positive():
    output = fallback_technical_agent(_sample_input())
    assert output.score == 78
    assert output.agent_name == "technical_agent"
    assert output.confidence > 0


def test_bearish_score_maps_negative():
    output = fallback_technical_agent(_sample_input(signal="bearish"))
    assert output.score == -78


def test_neutral_uses_components():
    output = fallback_technical_agent(
        _sample_input(signal="neutral", technical_score=50, trend_score=-1)
    )
    assert -100 <= output.score <= 100


def test_positive_factors_listed():
    output = fallback_technical_agent(_sample_input())
    assert "EMA trend positive" in output.positive_factors
    assert "RSI and MACD momentum positive" in output.positive_factors


def test_fusion_strong_bullish_label():
    technical = AgentOutput(
        agent_name="technical_agent",
        symbol="NVDA",
        score=75,
        confidence=0.8,
        summary="Bullish setup",
    )
    fusion = fallback_fusion_v0(technical)
    assert fusion.signal_label == "strong_bullish"
    assert fusion.final_score == 75
    assert fusion.explanation


def test_fusion_cautious_bearish_label():
    technical = AgentOutput(
        agent_name="technical_agent",
        symbol="NVDA",
        score=-40,
        confidence=0.6,
        summary="Bearish setup",
    )
    fusion = fallback_fusion_v0(technical)
    assert fusion.signal_label == "cautious_bearish"
    assert fusion.recommended_mode == "paper_trade_only"


def test_fusion_v1_blends_technical_and_news():
    from agents.fallback import fallback_fusion_v1

    technical = AgentOutput(
        agent_name="technical_agent",
        symbol="NVDA",
        score=80,
        confidence=0.8,
        summary="Strong technicals.",
    )
    news = AgentOutput(
        agent_name="news_agent",
        symbol="NVDA",
        score=40,
        confidence=0.6,
        summary="Mildly positive news.",
    )
    fusion = fallback_fusion_v1(technical, news)
    # (0.30*80 + 0.20*40) / 0.50 = 64
    assert fusion.final_score == 64
    assert fusion.signal_label == "cautious_bullish"
    assert "news" in fusion.explanation.lower() or "Mildly" in fusion.explanation
