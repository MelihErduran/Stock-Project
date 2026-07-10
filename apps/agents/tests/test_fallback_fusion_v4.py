from agents.base import AgentOutput
from agents.fallback import fallback_fusion_v4
from agents.fundamentals_output import FundamentalsAgentOutput
from agents.macro_output import MacroAgentOutput
from agents.risk_output import RiskAgentOutput


def test_fallback_fusion_v4_applies_risk_penalty():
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
    risk = RiskAgentOutput(
        agent_name="risk_agent",
        symbol="NVDA",
        score=-20,
        confidence=0.5,
        summary="Moderate risk.",
        risk_penalty=20,
        risk_note="Moderate risk factors present - proceed with caution.",
    )

    fusion = fallback_fusion_v4(technical, news, macro, fundamentals, risk)
    # base = 0.30*80 + 0.20*40 + 0.15*-20 + 0.15*40 = 35
    # final = 35 - 0.20*20 = 31
    assert fusion.final_score == 31
    assert fusion.signal_label == "neutral"


def test_fallback_fusion_v4_no_trade_override():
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
    )
    fundamentals = FundamentalsAgentOutput(
        agent_name="fundamentals_agent",
        symbol="NVDA",
        score=40,
        confidence=0.55,
        summary="Strong fundamentals.",
        quality_label="strong",
    )
    risk = RiskAgentOutput(
        agent_name="risk_agent",
        symbol="NVDA",
        score=-45,
        confidence=0.45,
        summary="High risk.",
        risk_penalty=45,
        confidence_cap=0.55,
        no_trade_flag=True,
        risk_note="High-risk window detected. Recommend watch only.",
    )

    fusion = fallback_fusion_v4(technical, news, macro, fundamentals, risk)

    assert fusion.signal_label == "high_risk_no_trade"
    assert fusion.recommended_mode == "watch_only"
    assert fusion.confidence <= 0.55
    assert fusion.risk_level == "high"
