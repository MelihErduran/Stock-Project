from agents.base import AgentOutput
from agents.fallback import fallback_fusion_v2
from agents.macro_output import MacroAgentOutput


def test_fallback_fusion_v2_weighted_blend():
    technical = AgentOutput(
        agent_name="technical_agent",
        symbol="NVDA",
        score=80,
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
        score=-20,
        confidence=0.5,
        summary="No imminent macro risk.",
        regime_label="neutral",
    )
    fusion = fallback_fusion_v2(technical, news, macro)
    # (0.30*80 + 0.20*40 + 0.15*-20) / 0.65 = 45
    assert fusion.final_score == 45
    assert "Strong trend." in fusion.explanation


def test_fallback_fusion_v2_fomc_confidence_cap():
    technical = AgentOutput(
        agent_name="technical_agent",
        symbol="NVDA",
        score=80,
        confidence=0.9,
        summary="Strong trend.",
    )
    news = AgentOutput(
        agent_name="news_agent",
        symbol="NVDA",
        score=50,
        confidence=0.8,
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
    fusion = fallback_fusion_v2(technical, news, macro)
    assert fusion.confidence <= 0.55
    assert fusion.risk_level == "high"
