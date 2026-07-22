"""Day-over-day deltas, attention scoring, and deterministic card summaries."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

BULLISH = frozenset({"strong_bullish", "bullish", "lean_bullish"})
BEARISH = frozenset({"strong_bearish", "bearish", "lean_bearish"})
HORIZONS = ("1d", "5d", "20d")


@dataclass(frozen=True)
class DayOverDayResult:
    bias_change_1d: str | None
    bias_change_5d: str | None
    bias_change_20d: str | None
    driver_change: str | None
    new_risk_flags: list[str]
    attention_score: int
    card_summary: str
    what_to_watch: list[str]
    large_price_move: bool
    polarity_flip: bool
    high_risk_watch_new: bool


def format_bias_change(previous: str | None, current: str | None) -> str | None:
    if previous is None or current is None:
        return None
    if previous == current:
        return None
    return f"{previous} → {current}"


def _polarity(bias: str | None) -> str | None:
    if bias in BULLISH:
        return "bullish"
    if bias in BEARISH:
        return "bearish"
    return None


def has_polarity_flip(previous: str | None, current: str | None) -> bool:
    prev_p = _polarity(previous)
    curr_p = _polarity(current)
    if prev_p is None or curr_p is None:
        return False
    return prev_p != curr_p


def collect_risk_flags(
    *,
    risk_json: dict[str, Any] | None,
    bias_1d: str | None = None,
    bias_5d: str | None = None,
    bias_20d: str | None = None,
) -> list[str]:
    flags: list[str] = []
    seen: set[str] = set()

    def add(flag: str) -> None:
        text = flag.strip()
        if not text or text in seen:
            return
        seen.add(text)
        flags.append(text)

    if risk_json:
        for key in ("risk_flags", "risk_factors"):
            values = risk_json.get(key) or []
            if isinstance(values, list):
                for item in values:
                    if isinstance(item, str):
                        add(item)
        if risk_json.get("no_trade_flag"):
            add("high_risk_watch")

    for bias in (bias_1d, bias_5d, bias_20d):
        if bias == "high_risk_watch":
            add("high_risk_watch")
            break

    return flags


def new_risk_flags(previous: list[str], current: list[str]) -> list[str]:
    prior = set(previous)
    return [flag for flag in current if flag not in prior]


def top_drivers_from_agent_json(
    *,
    technical_json: dict[str, Any] | None,
    news_json: dict[str, Any] | None,
    macro_json: dict[str, Any] | None,
    fundamentals_json: dict[str, Any] | None,
    risk_json: dict[str, Any] | None,
) -> tuple[str | None, str | None]:
    scores: list[tuple[str, float]] = []
    for name, payload in (
        ("technical", technical_json),
        ("news", news_json),
        ("macro", macro_json),
        ("fundamentals", fundamentals_json),
        ("risk", risk_json),
    ):
        if not payload:
            continue
        score = payload.get("score")
        if isinstance(score, (int, float)):
            scores.append((name, float(score)))

    positive = [item for item in scores if item[1] > 0]
    negative = [item for item in scores if item[1] < 0]
    top_positive = max(positive, key=lambda item: item[1])[0] if positive else None
    top_negative = min(negative, key=lambda item: item[1])[0] if negative else None
    return top_positive, top_negative


def format_driver_change(
    *,
    previous_positive: str | None,
    previous_negative: str | None,
    current_positive: str | None,
    current_negative: str | None,
) -> str | None:
    parts: list[str] = []
    if (
        previous_positive
        and current_positive
        and previous_positive != current_positive
    ):
        parts.append(f"top positive: {previous_positive} → {current_positive}")
    if (
        previous_negative
        and current_negative
        and previous_negative != current_negative
    ):
        parts.append(f"top negative: {previous_negative} → {current_negative}")
    if not parts:
        return None
    return "; ".join(parts)


def is_large_price_move(
    day_change_pct: float | None, realized_vol_30d: float | None
) -> bool:
    if day_change_pct is None or realized_vol_30d is None:
        return False
    if realized_vol_30d <= 0:
        return False
    day_return = abs(day_change_pct) / 100.0
    return day_return > 1.5 * realized_vol_30d


def compute_attention_score(
    *,
    bias_changes: dict[str, str | None],
    new_flags: list[str],
    large_price_move: bool,
    polarity_flip: bool,
    high_risk_watch_new: bool,
) -> int:
    score = 0
    score += 3 * sum(1 for change in bias_changes.values() if change)
    score += 2 * len(new_flags)
    if large_price_move:
        score += 1
    if polarity_flip:
        score += 5
    if high_risk_watch_new:
        score += 5
    return score


def build_card_summary(
    *,
    has_prior: bool,
    bias_changes: dict[str, str | None],
    new_flags: list[str],
    driver_change: str | None,
    large_price_move: bool,
    attention_score: int,
    fallback_explanation: str | None = None,
) -> str:
    if not has_prior:
        return "Initial evaluation; no prior day to compare."

    parts: list[str] = []
    for horizon in HORIZONS:
        change = bias_changes.get(horizon)
        if change:
            parts.append(f"{horizon} bias {change}")
    if driver_change:
        parts.append(driver_change)
    if new_flags:
        parts.append(
            f"{len(new_flags)} new risk flag"
            + ("s" if len(new_flags) != 1 else "")
            + f": {', '.join(new_flags[:3])}"
        )
    if large_price_move:
        parts.append("large price move vs 30d volatility")

    if not parts and attention_score == 0:
        return "No significant change since yesterday."
    if parts:
        summary = "; ".join(parts) + "."
        return summary[0].upper() + summary[1:]
    if fallback_explanation:
        return fallback_explanation
    return "No significant change since yesterday."


def build_what_to_watch(
    *,
    new_flags: list[str],
    fusion_5d_json: dict[str, Any] | None,
    bias_changes: dict[str, str | None],
) -> list[str]:
    items: list[str] = []
    for flag in new_flags[:3]:
        items.append(f"Watch risk: {flag}")
    if fusion_5d_json:
        invalidation = fusion_5d_json.get("invalidation_condition")
        if isinstance(invalidation, str) and invalidation.strip():
            items.append(invalidation.strip())
    for horizon, change in bias_changes.items():
        if change:
            items.append(f"Monitor {horizon} bias ({change})")
        if len(items) >= 4:
            break
    return items[:4]


def compute_day_over_day(
    *,
    current_biases: dict[str, str | None],
    previous_biases: dict[str, str | None] | None,
    current_risk_flags: list[str],
    previous_risk_flags: list[str] | None,
    current_drivers: tuple[str | None, str | None],
    previous_drivers: tuple[str | None, str | None] | None,
    day_change_pct: float | None,
    realized_vol_30d: float | None,
    fusion_5d_json: dict[str, Any] | None = None,
    fallback_explanation: str | None = None,
) -> DayOverDayResult:
    has_prior = previous_biases is not None
    prior = previous_biases or {}
    prior_flags = previous_risk_flags or []
    prior_drivers = previous_drivers or (None, None)

    bias_changes = {
        horizon: format_bias_change(prior.get(horizon), current_biases.get(horizon))
        if has_prior
        else None
        for horizon in HORIZONS
    }
    flags_new = new_risk_flags(prior_flags, current_risk_flags) if has_prior else []
    driver_change = (
        format_driver_change(
            previous_positive=prior_drivers[0],
            previous_negative=prior_drivers[1],
            current_positive=current_drivers[0],
            current_negative=current_drivers[1],
        )
        if has_prior
        else None
    )
    large_move = (
        is_large_price_move(day_change_pct, realized_vol_30d) if has_prior else False
    )
    polarity_flip = False
    if has_prior:
        polarity_flip = any(
            has_polarity_flip(prior.get(horizon), current_biases.get(horizon))
            for horizon in HORIZONS
        )
    high_risk_new = has_prior and (
        "high_risk_watch" in flags_new
        or (
            "high_risk_watch" not in prior_flags
            and any(
                current_biases.get(horizon) == "high_risk_watch" for horizon in HORIZONS
            )
        )
    )
    attention = (
        compute_attention_score(
            bias_changes=bias_changes,
            new_flags=flags_new,
            large_price_move=large_move,
            polarity_flip=polarity_flip,
            high_risk_watch_new=high_risk_new,
        )
        if has_prior
        else 0
    )
    card_summary = build_card_summary(
        has_prior=has_prior,
        bias_changes=bias_changes,
        new_flags=flags_new,
        driver_change=driver_change,
        large_price_move=large_move,
        attention_score=attention,
        fallback_explanation=fallback_explanation,
    )
    what_to_watch = build_what_to_watch(
        new_flags=flags_new,
        fusion_5d_json=fusion_5d_json,
        bias_changes=bias_changes,
    )
    return DayOverDayResult(
        bias_change_1d=bias_changes["1d"],
        bias_change_5d=bias_changes["5d"],
        bias_change_20d=bias_changes["20d"],
        driver_change=driver_change,
        new_risk_flags=flags_new,
        attention_score=attention,
        card_summary=card_summary,
        what_to_watch=what_to_watch,
        large_price_move=large_move,
        polarity_flip=polarity_flip,
        high_risk_watch_new=high_risk_new,
    )
