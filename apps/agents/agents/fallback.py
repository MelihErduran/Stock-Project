from agents.base import AgentOutput, AgentSource
from agents.fusion_result import FusionResult
from agents.technical_input import TechnicalSignalInput


def _normalized_score(input_data: TechnicalSignalInput) -> int:
    if input_data.signal == "bullish":
        return input_data.technical_score
    if input_data.signal == "bearish":
        return -input_data.technical_score
    component_sum = (
        input_data.trend_score + input_data.momentum_score + input_data.volume_score
    )
    return max(-100, min(100, component_sum * 25))


def _confidence(input_data: TechnicalSignalInput) -> float:
    aligned = sum(
        1
        for score in (
            input_data.trend_score,
            input_data.momentum_score,
            input_data.volume_score,
        )
        if score != 0
    )
    base = input_data.technical_score / 100
    volume_boost = 0.1 if float(input_data.relative_volume) >= 1.5 else 0.0
    alignment_boost = 0.05 * aligned
    return round(min(1.0, max(0.0, base + volume_boost + alignment_boost)), 2)


def _positive_factors(input_data: TechnicalSignalInput) -> list[str]:
    factors: list[str] = []
    if input_data.trend_score > 0:
        factors.append("EMA trend positive")
    if input_data.momentum_score > 0:
        factors.append("RSI and MACD momentum positive")
    if input_data.volume_score > 0:
        factors.append(
            f"Relative volume elevated ({input_data.relative_volume}x)"
        )
    return factors


def _negative_factors(input_data: TechnicalSignalInput) -> list[str]:
    factors: list[str] = []
    if input_data.trend_score < 0:
        factors.append("EMA trend negative")
    if input_data.momentum_score < 0:
        factors.append("RSI and MACD momentum negative")
    if input_data.volume_score < 0:
        factors.append("Relative volume weak on down move")
    return factors


def _risk_flags(input_data: TechnicalSignalInput) -> list[str]:
    flags: list[str] = []
    if input_data.signal == "bullish":
        flags.append("Signal depends on price holding above recent support")
    elif input_data.signal == "bearish":
        flags.append("Signal depends on price staying below breakdown level")
    if float(input_data.relative_volume) < 1.0:
        flags.append("Relative volume below average")
    return flags


def fallback_technical_agent(input_data: TechnicalSignalInput) -> AgentOutput:
    return AgentOutput(
        agent_name="technical_agent",
        symbol=input_data.symbol,
        score=_normalized_score(input_data),
        confidence=_confidence(input_data),
        summary=(
            f"Technical layer: {input_data.signal} on {input_data.timeframe} "
            f"with composite score {input_data.technical_score}."
        ),
        positive_factors=_positive_factors(input_data),
        negative_factors=_negative_factors(input_data),
        risk_flags=_risk_flags(input_data),
        sources=[AgentSource(title="TradingView webhook", url=None)],
        needs_human_review=False,
    )


def _signal_label(final_score: int) -> str:
    if final_score >= 70:
        return "strong_bullish"
    if final_score >= 35:
        return "cautious_bullish"
    if final_score <= -70:
        return "strong_bearish"
    if final_score <= -35:
        return "cautious_bearish"
    return "neutral"


def _risk_level(technical: AgentOutput) -> str:
    if technical.score <= -70:
        return "high"
    if not technical.positive_factors:
        return "medium"
    return "low"


def _invalidation(technical: AgentOutput) -> str:
    if technical.score >= 35:
        return (
            "Signal weakens on a close below recent support or fading relative volume."
        )
    if technical.score <= -35:
        return "Signal weakens on a close back above the breakdown level."
    return "Signal remains neutral until trend and momentum align."


def fallback_fusion_v0(technical: AgentOutput) -> FusionResult:
    # Day 5 v0: technical-only fusion; full weighted formula arrives with Days 6–9.
    final_score = max(-100, min(100, technical.score))
    return FusionResult(
        final_score=final_score,
        signal_label=_signal_label(final_score),
        confidence=technical.confidence,
        explanation=technical.summary,
        risk_level=_risk_level(technical),
        invalidation_condition=_invalidation(technical),
        recommended_mode="paper_trade_only",
    )
