from agents.base import AgentOutput
from agents.fusion_result import FusionResult
from agents.fusion_weights import BALANCED_HORIZON_WEIGHTS
from agents.fundamentals_output import FundamentalsAgentOutput
from agents.horizon_explanation import (
    apply_horizon_explanations,
    compose_horizon_explanation,
    explanations_are_duplicates,
)
from agents.macro_output import MacroAgentOutput
from agents.news_output import NewsAgentOutput
from agents.risk_output import RiskAgentOutput


def _agents():
    technical = AgentOutput(
        agent_name="technical_agent",
        symbol="JNJ",
        score=20,
        confidence=0.6,
        summary="Technicals mixed near support.",
    )
    news = NewsAgentOutput(
        agent_name="news_agent",
        symbol="JNJ",
        score=55,
        confidence=0.8,
        summary="Blowout earnings and dividend-king coverage.",
    )
    macro = MacroAgentOutput(
        agent_name="macro_agent",
        symbol="JNJ",
        score=5,
        confidence=0.5,
        summary="Calm macro window.",
        regime_label="neutral",
    )
    fundamentals = FundamentalsAgentOutput(
        agent_name="fundamentals_agent",
        symbol="JNJ",
        score=10,
        confidence=0.7,
        summary="Positive revenue growth, soft EPS growth.",
        quality_label="neutral",
    )
    risk = RiskAgentOutput(
        agent_name="risk_agent",
        symbol="JNJ",
        score=-10,
        confidence=0.5,
        summary="Moderate risk.",
        risk_penalty=20,
        risk_note="Moderate risk factors present.",
    )
    return technical, news, macro, fundamentals, risk


def test_compose_horizon_explanation_keeps_top_weighted_only():
    technical, news, macro, fundamentals, risk = _agents()
    text_1d = compose_horizon_explanation(
        technical,
        news,
        macro,
        fundamentals,
        risk,
        horizon="1d",
        weights=BALANCED_HORIZON_WEIGHTS["1d"],
    )
    text_20d = compose_horizon_explanation(
        technical,
        news,
        macro,
        fundamentals,
        risk,
        horizon="20d",
        weights=BALANCED_HORIZON_WEIGHTS["20d"],
    )
    assert text_1d.startswith("1-day read:")
    assert text_20d.startswith("20-day read:")
    assert text_1d != text_20d
    assert "Technicals:" in text_1d
    assert "News:" in text_1d
    assert "Macro:" not in text_1d
    assert "Fundamentals:" not in text_1d
    assert "Fundamentals:" in text_20d
    assert "Macro:" in text_20d
    assert text_20d.index("Fundamentals:") < text_20d.index("Macro:")

    text_5d = compose_horizon_explanation(
        technical,
        news,
        macro,
        fundamentals,
        risk,
        horizon="5d",
        weights=BALANCED_HORIZON_WEIGHTS["5d"],
    )
    assert "Macro:" in text_5d or "Fundamentals:" in text_5d
    assert text_5d != text_1d
    assert text_5d != text_20d


def test_apply_horizon_explanations_always_rewrites():
    technical, news, macro, fundamentals, risk = _agents()
    shared = (
        "Apple shares reached all-time highs with HSBC remaining bullish. "
        "Calm macro window. Strong EPS growth. Moderate risk."
    )
    blank = FusionResult(
        final_score=10,
        signal_label="neutral",
        confidence=0.5,
        explanation=shared,
        risk_level="medium",
        invalidation_condition="n/a",
    )
    fusions = {
        "1d": blank.model_copy(update={"final_score": 54}),
        "5d": blank.model_copy(update={"final_score": 39}),
        "20d": blank.model_copy(update={"final_score": 26}),
    }
    assert explanations_are_duplicates(fusions) is True

    rewritten = apply_horizon_explanations(
        fusions,
        technical=technical,
        news=news,
        macro=macro,
        fundamentals=fundamentals,
        risk=risk,
        weights=BALANCED_HORIZON_WEIGHTS,
    )
    assert explanations_are_duplicates(rewritten) is False
    assert "1-day read:" in rewritten["1d"].explanation
    assert "5-day read:" in rewritten["5d"].explanation
    assert "20-day read:" in rewritten["20d"].explanation
    assert shared not in rewritten["1d"].explanation
    assert rewritten["1d"].final_score == 54
    assert rewritten["20d"].final_score == 26
