from agents.base import AgentOutput
from agents.fallback import fallback_fusion_v0


def test_neutral_band():
    technical = AgentOutput(
        agent_name="technical_agent",
        symbol="SPY",
        score=10,
        confidence=0.5,
        summary="Mixed",
    )
    fusion = fallback_fusion_v0(technical)
    assert fusion.signal_label == "neutral"
    assert fusion.risk_level in {"low", "medium", "high"}


def test_strong_bearish_threshold():
    technical = AgentOutput(
        agent_name="technical_agent",
        symbol="SPY",
        score=-80,
        confidence=0.7,
        summary="Weak",
    )
    fusion = fallback_fusion_v0(technical)
    assert fusion.signal_label == "strong_bearish"
    assert fusion.invalidation_condition
