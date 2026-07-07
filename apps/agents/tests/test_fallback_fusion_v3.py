from agents.base import AgentOutput
from agents.fallback import fallback_fusion_v3
from agents.fundamentals_output import FundamentalsAgentOutput
from agents.macro_output import MacroAgentOutput


def test_fallback_fusion_v3_weighted_blend():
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
    fundamentals = FundamentalsAgentOutput(
        agent_name="fundamentals_agent",
        symbol="NVDA",
        score=40,
        confidence=0.55,
        summary="Strong revenue growth.",
        quality_label="strong",
    )
    fusion = fallback_fusion_v3(technical, news, macro, fundamentals)
    # (0.30*80 + 0.20*40 + 0.15*-20 + 0.15*40) / 0.80 = 44
    assert fusion.final_score == 44
    assert "Strong trend." in fusion.explanation


def test_fallback_fusion_v3_earnings_confidence_cap():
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
        score=0,
        confidence=0.7,
        summary="Calm macro.",
        regime_label="neutral",
    )
    fundamentals = FundamentalsAgentOutput(
        agent_name="fundamentals_agent",
        symbol="NVDA",
        score=-50,
        confidence=0.7,
        summary="Earnings imminent.",
        quality_label="earnings_risk_high",
        earnings_risk_flag=True,
        risk_flags=["Earnings within 12 hours"],
    )
    fusion = fallback_fusion_v3(technical, news, macro, fundamentals)
    assert fusion.confidence <= 0.60
    assert fusion.risk_level == "high"
