"""Translate v1 fusion labels into the v3 portfolio bias vocabulary.

v1 keeps cautious_* / high_risk_no_trade unchanged. Only the v3 boundary applies
these mappings before persisting bias_* fields.

Bias labels are derived from final_score (not the LLM's signal_label) so the
three horizon weight vectors can produce different displayed biases when scores
land in different bands. Lean bands (±15) sit between neutral and bullish/bearish
so typical weight-driven score spreads (often <35 pts) are visible on the card.
"""

from __future__ import annotations

from agents.fusion_result import FusionResult
from agents.risk_output import RiskAgentOutput

V3_BIAS_LABELS = (
    "strong_bullish",
    "bullish",
    "lean_bullish",
    "neutral",
    "lean_bearish",
    "bearish",
    "strong_bearish",
    "high_risk_watch",
)

_LEGACY_TO_V3 = {
    "strong_bullish": "strong_bullish",
    "cautious_bullish": "bullish",
    "bullish": "bullish",
    "lean_bullish": "lean_bullish",
    "neutral": "neutral",
    "lean_bearish": "lean_bearish",
    "cautious_bearish": "bearish",
    "bearish": "bearish",
    "strong_bearish": "strong_bearish",
    "high_risk_no_trade": "high_risk_watch",
    "high_risk_watch": "high_risk_watch",
}


def v3_bias_from_score(final_score: int) -> str:
    if final_score >= 70:
        return "strong_bullish"
    if final_score >= 35:
        return "bullish"
    if final_score >= 15:
        return "lean_bullish"
    if final_score <= -70:
        return "strong_bearish"
    if final_score <= -35:
        return "bearish"
    if final_score <= -15:
        return "lean_bearish"
    return "neutral"


def to_v3_bias(
    fusion: FusionResult,
    *,
    risk: RiskAgentOutput | None = None,
) -> str:
    if fusion.signal_label == "high_risk_no_trade" or (
        risk is not None and risk.no_trade_flag
    ):
        return "high_risk_watch"
    # Prefer the numeric score so horizon weight differences are not collapsed
    # by a coarse LLM signal_label that often repeats across 1d/5d/20d.
    return v3_bias_from_score(fusion.final_score)
