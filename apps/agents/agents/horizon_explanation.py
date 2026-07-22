"""Horizon-specific fusion explanation helpers.

Multi-horizon fusion reuses the same upstream agent summaries. LLMs usually
paste one paragraph into all three horizons, and disk cache can replay that.
We always rewrite explanations from the weight vector so 1d / 5d / 20d stay
distinct (top-weighted drivers only).
"""

from __future__ import annotations

from agents.base import AgentOutput
from agents.fusion_result import FusionResult
from agents.fusion_weights import FusionWeights, Horizon
from agents.fundamentals_output import FundamentalsAgentOutput
from agents.macro_output import MacroAgentOutput
from agents.risk_output import RiskAgentOutput

HORIZON_LEADS: dict[Horizon, str] = {
    "1d": (
        "1-day read: near-term bias is driven mainly by price action and fresh news."
    ),
    "5d": (
        "5-day read: a balanced view across technicals, news, macro, and fundamentals."
    ),
    "20d": (
        "20-day read: longer-horizon bias leans on fundamentals and the macro regime."
    ),
}

# Agents below this weight are omitted from the horizon blurb so 1d vs 20d
# don't restate the same full stack.
_MIN_WEIGHT_TO_INCLUDE = 0.15
_MAX_DRIVERS: dict[Horizon, int] = {"1d": 2, "5d": 3, "20d": 3}


def compose_horizon_explanation(
    technical: AgentOutput,
    news: AgentOutput,
    macro: MacroAgentOutput,
    fundamentals: FundamentalsAgentOutput,
    risk: RiskAgentOutput,
    *,
    horizon: Horizon,
    weights: FusionWeights,
) -> str:
    lead = HORIZON_LEADS[horizon]
    candidates: list[tuple[float, str, str]] = [
        (weights.technical, "Technicals", (technical.summary or "").strip()),
        (
            weights.news,
            "News",
            (news.summary or "").strip() if news.confidence > 0 else "",
        ),
        (weights.macro, "Macro", (macro.summary or "").strip()),
        (
            weights.fundamentals,
            "Fundamentals",
            (fundamentals.summary or "").strip(),
        ),
    ]
    candidates.sort(key=lambda row: row[0], reverse=True)

    parts = [lead]
    included = 0
    max_drivers = _MAX_DRIVERS[horizon]
    for weight, label, summary in candidates:
        if not summary:
            continue
        # Always keep the top driver; after that only material weights.
        if included >= 1 and weight < _MIN_WEIGHT_TO_INCLUDE:
            continue
        if included >= max_drivers:
            break
        parts.append(f"{label}: {summary}")
        included += 1

    risk_note = (risk.risk_note or risk.summary or "").strip()
    if risk_note:
        parts.append(f"Risk: {risk_note}")

    return " ".join(parts)


def explanations_are_duplicates(fusions: dict[Horizon, FusionResult]) -> bool:
    texts = {
        (fusions[horizon].explanation or "").strip()
        for horizon in ("1d", "5d", "20d")
    }
    texts.discard("")
    return len(texts) < 3


def apply_horizon_explanations(
    fusions: dict[Horizon, FusionResult],
    *,
    technical: AgentOutput,
    news: AgentOutput,
    macro: MacroAgentOutput,
    fundamentals: FundamentalsAgentOutput,
    risk: RiskAgentOutput,
    weights: dict[Horizon, FusionWeights],
) -> dict[Horizon, FusionResult]:
    """Always replace fusion explanations with horizon-weighted copy."""
    rewritten: dict[Horizon, FusionResult] = {}
    for horizon in ("1d", "5d", "20d"):
        rewritten[horizon] = fusions[horizon].model_copy(
            update={
                "explanation": compose_horizon_explanation(
                    technical,
                    news,
                    macro,
                    fundamentals,
                    risk,
                    horizon=horizon,
                    weights=weights[horizon],
                )
            }
        )
    return rewritten


# Back-compat alias used by older tests / imports.
def rewrite_duplicate_horizon_explanations(
    fusions: dict[Horizon, FusionResult],
    *,
    technical: AgentOutput,
    news: AgentOutput,
    macro: MacroAgentOutput,
    fundamentals: FundamentalsAgentOutput,
    risk: RiskAgentOutput,
    weights: dict[Horizon, FusionWeights],
) -> dict[Horizon, FusionResult]:
    return apply_horizon_explanations(
        fusions,
        technical=technical,
        news=news,
        macro=macro,
        fundamentals=fundamentals,
        risk=risk,
        weights=weights,
    )
