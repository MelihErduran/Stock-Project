"""Grounded Portfolio Agent — multi-position research brief (v3 Day 7)."""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Sequence

from agents.portfolio_agent_output import (
    PortfolioAgentOutput,
    PortfolioAgentSections,
)

logger = logging.getLogger(__name__)

PORTFOLIO_AGENT_PROMPT_VERSION = "portfolio_agent_v1"
PORTFOLIO_AGENT_INSTRUCTION = "portfolio_agent.md"

# Rough token budget for the compact user payload (~4 chars/token).
MAX_INPUT_CHARS = 1500 * 4
MAX_POSITIONS_IN_PROMPT = 20
MAX_FACTORS_PER_POSITION = 2

ACTION_VERBS = re.compile(
    r"\b(buy|sell|trim|add|hold|rotate|hedge|underweight|overweight)\b",
    re.IGNORECASE,
)

# Common words that look like tickers but are not holdings.
TICKER_STOPWORDS = frozenset(
    {
        "A",
        "I",
        "OR",
        "AND",
        "THE",
        "TO",
        "OF",
        "IN",
        "ON",
        "FOR",
        "AT",
        "BY",
        "IS",
        "IT",
        "AS",
        "BE",
        "AN",
        "IF",
        "SO",
        "NO",
        "YES",
        "ALL",
        "ETF",
        "ETFS",
        "USD",
        "US",
        "UK",
        "CEO",
        "CFO",
        "FOMC",
        "CPI",
        "GDP",
        "AI",
        "IT",
        "PE",
        "EPS",
        "YOY",
        "QOQ",
        "AM",
        "PM",
        "ET",
        "UTC",
        "JSON",
        "API",
        "MVP",
        "PCT",
        "TOP",
        "DAY",
        "VS",
        "REIT",
        "REITS",
    }
)

TICKER_RE = re.compile(r"\b([A-Z]{1,5}(?:-[A-Z])?)\b")

METRIC_FLAG_PREFIXES = (
    "concentration_",
    "sector_",
    "macro_",
    "earnings_",
    "correlation_",
)

_FLAG_DISPLAY: dict[str, str] = {
    "concentration_top1": "Top-1 concentration",
    "concentration_top3": "Top-3 concentration",
    "earnings_cluster": "Earnings cluster",
    "macro_fed_sensitive": "Fed-sensitive exposure",
    "macro_fed_sensitive_event_risk": "Fed-sensitive event risk",
    "correlation_mega_cap_tech": "Mega-cap tech correlation",
    "correlation_energy": "Energy correlation",
}


def _flag_label(flag: str) -> str:
    if flag in _FLAG_DISPLAY:
        return _FLAG_DISPLAY[flag]
    if flag.startswith("sector_"):
        return f"{flag[len('sector_'):].replace('_', ' ')} sector"
    if flag.startswith("macro_"):
        return flag[len("macro_") :].replace("_", " ")
    if flag.startswith("correlation_"):
        return f"{flag[len('correlation_'):].replace('_', ' ')} correlation"
    return flag.replace("_", " ")



def estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def _top_factors_from_eval(evaluation: Any) -> list[str]:
    factors: list[str] = []
    for blob_name in ("fusion_5d_json", "technical_json", "news_json", "risk_json"):
        blob = getattr(evaluation, blob_name, None)
        if not isinstance(blob, dict):
            continue
        for key in ("positive_factors", "negative_factors", "risk_factors", "risk_flags"):
            values = blob.get(key) or []
            if isinstance(values, list):
                for item in values:
                    if isinstance(item, str) and item.strip():
                        factors.append(item.strip())
                        if len(factors) >= MAX_FACTORS_PER_POSITION:
                            return factors
        explanation = blob.get("explanation") or blob.get("summary") or blob.get("risk_note")
        if isinstance(explanation, str) and explanation.strip() and not factors:
            factors.append(explanation.strip()[:120])
            return factors
    return factors[:MAX_FACTORS_PER_POSITION]


def _position_risk_flags(evaluation: Any) -> list[str]:
    flags: list[str] = []
    risk = getattr(evaluation, "risk_json", None)
    if isinstance(risk, dict):
        for key in ("risk_flags", "risk_factors"):
            values = risk.get(key) or []
            if isinstance(values, list):
                for item in values:
                    if isinstance(item, str) and item.strip():
                        flags.append(item.strip())
        if risk.get("no_trade_flag"):
            flags.append("high_risk_watch")
    for bias in (
        getattr(evaluation, "bias_1d", None),
        getattr(evaluation, "bias_5d", None),
        getattr(evaluation, "bias_20d", None),
    ):
        if bias == "high_risk_watch":
            flags.append("high_risk_watch")
    # Dedupe preserving order
    seen: set[str] = set()
    out: list[str] = []
    for flag in flags:
        if flag not in seen:
            seen.add(flag)
            out.append(flag)
    return out


def build_portfolio_agent_input(
    *,
    metrics: dict[str, Any],
    evaluations: Sequence[Any],
    max_chars: int = MAX_INPUT_CHARS,
) -> dict[str, Any]:
    """Compact payload for the LLM (target ≤1500 tokens)."""
    positions: list[dict[str, Any]] = []
    done = [e for e in evaluations if getattr(e, "status", None) == "done"]
    done.sort(
        key=lambda e: (
            -(getattr(e, "attention_score", None) or 0),
            getattr(e, "symbol", "") or "",
        )
    )
    for evaluation in done[:MAX_POSITIONS_IN_PROMPT]:
        weight = None
        for row in metrics.get("positions") or []:
            if isinstance(row, dict) and row.get("symbol") == evaluation.symbol:
                weight = row.get("weight_pct")
                break
        positions.append(
            {
                "symbol": evaluation.symbol,
                "weight_pct": weight,
                "bias_1d": evaluation.bias_1d,
                "bias_5d": evaluation.bias_5d,
                "bias_20d": evaluation.bias_20d,
                "attention_score": evaluation.attention_score,
                "top_factors": _top_factors_from_eval(evaluation),
                "risk_flags": _position_risk_flags(evaluation),
            }
        )

    compact_metrics = {
        "total_value": metrics.get("total_value"),
        "day_pnl": metrics.get("day_pnl"),
        "day_pnl_pct": metrics.get("day_pnl_pct"),
        "concentration": metrics.get("concentration"),
        "sector_exposure": metrics.get("sector_exposure"),
        "sector_unknown_weight_pct": metrics.get("sector_unknown_weight_pct"),
        "sector_footnote": metrics.get("sector_footnote"),
        "macro_exposure": metrics.get("macro_exposure"),
        "earnings_cluster": metrics.get("earnings_cluster"),
        "flags": metrics.get("flags") or [],
        "as_of": metrics.get("as_of"),
    }
    payload: dict[str, Any] = {"metrics": compact_metrics, "positions": positions}

    # Shrink if over budget: drop factors, then drop lowest-attention positions.
    encoded = json.dumps(payload, separators=(",", ":"), default=str)
    while len(encoded) > max_chars and positions:
        if any(p.get("top_factors") for p in positions):
            for p in positions:
                p["top_factors"] = []
        elif len(positions) > 5:
            positions.pop()
            payload["positions"] = positions
        else:
            break
        encoded = json.dumps(payload, separators=(",", ":"), default=str)

    payload["_meta"] = {
        "prompt_version": PORTFOLIO_AGENT_PROMPT_VERSION,
        "approx_tokens": estimate_tokens(encoded),
        "char_len": len(encoded),
    }
    return payload


def _collect_text(output: PortfolioAgentOutput, *, include_compliance: bool = True) -> str:
    parts = [
        output.headline,
        output.sections.concentration_note,
        output.sections.sector_note,
        output.sections.macro_note,
        output.sections.earnings_cluster_note,
        " ".join(output.sections.cross_position_themes),
        " ".join(output.risk_flags),
    ]
    if include_compliance:
        parts.append(output.compliance_note)
    for source in output.sources:
        parts.append(source.title)
    return " ".join(p for p in parts if p)


def _portfolio_symbols(payload: dict[str, Any]) -> set[str]:
    symbols: set[str] = set()
    for row in payload.get("positions") or []:
        if isinstance(row, dict) and row.get("symbol"):
            symbols.add(str(row["symbol"]).upper())
    for row in (payload.get("metrics") or {}).get("positions") or []:
        if isinstance(row, dict) and row.get("symbol"):
            symbols.add(str(row["symbol"]).upper())
    return symbols


def _allowed_flags(payload: dict[str, Any]) -> set[str]:
    allowed: set[str] = set()
    metrics = payload.get("metrics") or {}
    for flag in metrics.get("flags") or []:
        if isinstance(flag, str):
            allowed.add(flag)
    for row in payload.get("positions") or []:
        if not isinstance(row, dict):
            continue
        for flag in row.get("risk_flags") or []:
            if isinstance(flag, str):
                allowed.add(flag)
    return allowed


def _known_universe_symbols() -> set[str]:
    """Symbols we treat as real tickers for anti-hallucination checks."""
    try:
        from pathlib import Path

        # apps/agents/agents/portfolio_agent.py → apps/api/app/data/sectors_seed.json
        seed_path = (
            Path(__file__).resolve().parents[2]
            / "api"
            / "app"
            / "data"
            / "sectors_seed.json"
        )
        if not seed_path.exists():
            return set()
        raw = json.loads(seed_path.read_text(encoding="utf-8"))
        return {
            str(item["symbol"]).upper()
            for item in raw
            if isinstance(item, dict) and item.get("symbol")
        }
    except Exception:
        return set()


def validate_portfolio_agent_output(
    output: PortfolioAgentOutput,
    *,
    payload: dict[str, Any],
) -> list[str]:
    """Return list of validation errors (empty = valid)."""
    errors: list[str] = []
    symbols = _portfolio_symbols(payload)
    metrics = payload.get("metrics") or {}
    metric_flags = [
        f for f in (metrics.get("flags") or []) if isinstance(f, str)
    ]
    hard_flags = {
        f
        for f in metric_flags
        if f.startswith(METRIC_FLAG_PREFIXES)
    }
    universe = _known_universe_symbols()

    if output.agent_name != "portfolio_agent":
        errors.append("agent_name must be portfolio_agent")

    text = _collect_text(output, include_compliance=False)
    if ACTION_VERBS.search(text):
        errors.append("contains forbidden action verbs")

    # Reject only real universe tickers that are not in this portfolio.
    for match in TICKER_RE.findall(text.upper()):
        token = match.upper()
        if token in TICKER_STOPWORDS or token in symbols:
            continue
        if universe and token in universe:
            errors.append(f"cited unknown ticker: {token}")

    allowed = _allowed_flags(payload)
    for flag in output.risk_flags:
        if flag not in allowed:
            errors.append(f"risk_flag not in input: {flag}")

    # Steady condition: no hard metric flags → must be steady.
    if not hard_flags and output.verdict != "steady":
        errors.append("verdict must be steady when metrics.flags has no hard flags")

    # If concentration is flagged, note should mention at least one top holding.
    if any(f.startswith("concentration_") for f in hard_flags):
        note = output.sections.concentration_note.upper()
        ranked = sorted(
            [r for r in (payload.get("positions") or []) if isinstance(r, dict)],
            key=lambda r: float(r.get("weight_pct") or 0),
            reverse=True,
        )[:3]
        top_syms = [
            str(p["symbol"]).upper() for p in ranked if p.get("symbol")
        ]
        if top_syms and not any(sym in note for sym in top_syms):
            errors.append(
                "concentration_note must name a top holding when concentration is flagged"
            )

    seen: set[str] = set()
    unique: list[str] = []
    for err in errors:
        if err not in seen:
            seen.add(err)
            unique.append(err)
    return unique


def fallback_portfolio_agent(payload: dict[str, Any]) -> PortfolioAgentOutput:
    """Deterministic brief when LLM is unavailable or validation fails."""
    metrics = payload.get("metrics") or {}
    flags = [f for f in (metrics.get("flags") or []) if isinstance(f, str)]
    hard_flags = [f for f in flags if f.startswith(METRIC_FLAG_PREFIXES)]
    concentration = metrics.get("concentration") or {}
    positions = [
        p
        for p in (payload.get("positions") or [])
        if isinstance(p, dict) and p.get("symbol")
    ]
    positions_sorted = sorted(
        positions, key=lambda p: float(p.get("weight_pct") or 0), reverse=True
    )
    top_names = [str(p["symbol"]) for p in positions_sorted[:3]]

    top1 = concentration.get("top1_pct")
    top3 = concentration.get("top3_pct")

    if hard_flags:
        verdict = "attention_needed"
        headline = (
            "Portfolio attention elevated: "
            + ", ".join(_flag_label(f) for f in hard_flags[:3])
            + "."
        )
        confidence = 0.55
    else:
        verdict = "steady"
        headline = "Portfolio metrics are within normal ranges; no portfolio-wide flags."
        confidence = 0.7

    if any(f.startswith("concentration_") for f in hard_flags) and top_names:
        conc_note = (
            f"Top holdings {', '.join(top_names)} account for "
            f"top-1 {top1}% / top-3 {top3}% of portfolio value."
        )
    elif top_names:
        conc_note = (
            f"Concentration is within normal ranges "
            f"(top-1 {top1}%, top-3 {top3}%)."
        )
    else:
        conc_note = "No priced positions available for concentration analysis."

    sector_exposure = metrics.get("sector_exposure") or {}
    sector_flags = [f for f in hard_flags if f.startswith("sector_")]
    if sector_flags and sector_exposure:
        top_sector = max(sector_exposure.items(), key=lambda kv: float(kv[1]))
        sector_note = (
            f"{top_sector[0]} is {top_sector[1]}% of known-sector value "
            f"({', '.join(_flag_label(f) for f in sector_flags)})."
        )
    else:
        footnote = metrics.get("sector_footnote")
        sector_note = (
            f"Sector exposure is within normal ranges."
            + (f" {footnote}" if footnote else "")
        )

    if "macro_fed_sensitive_event_risk" in hard_flags:
        fed = (metrics.get("macro_exposure") or {}).get("fed_sensitive")
        macro_note = (
            f"Event risk is elevated while Fed-sensitive exposure is {fed}% of portfolio value."
        )
    else:
        macro_note = "Macro exposure does not currently trigger a portfolio-wide flag."

    earnings = metrics.get("earnings_cluster") or {}
    if "earnings_cluster" in hard_flags:
        symbols = earnings.get("symbols") or []
        earnings_note = (
            f"Earnings cluster: {earnings.get('count', 0)} positions "
            f"({', '.join(str(s) for s in symbols[:5])}) "
            f"representing {earnings.get('weight_pct')}% of portfolio value."
        )
    else:
        earnings_note = "No earnings-cluster flag for the next 7 days."

    themes: list[str] = []
    if top_names and hard_flags:
        themes.append(f"Attention centered on {', '.join(top_names[:2])}.")

    return PortfolioAgentOutput(
        agent_name="portfolio_agent",
        headline=headline,
        verdict=verdict,  # type: ignore[arg-type]
        confidence=confidence,
        sections=PortfolioAgentSections(
            concentration_note=conc_note,
            sector_note=sector_note.strip(),
            macro_note=macro_note,
            earnings_cluster_note=earnings_note,
            cross_position_themes=themes,
        ),
        risk_flags=list(hard_flags),
    )


def run_portfolio_agent(
    *,
    metrics: dict[str, Any],
    evaluations: Sequence[Any],
    api_key: str | None = None,
    model: str = "gemini-3.5-flash",
    llm_provider: str = "gemini",
    allow_fallback: bool = True,
) -> PortfolioAgentOutput:
    from agents.errors import refuse_or_fallback

    payload = build_portfolio_agent_input(metrics=metrics, evaluations=evaluations)
    # Strip internal meta before sending to LLM
    llm_payload = {k: v for k, v in payload.items() if not k.startswith("_")}
    user_message = json.dumps(llm_payload, separators=(",", ":"), default=str)

    if not api_key:
        return refuse_or_fallback(
            allow_fallback=allow_fallback,
            agent_name="portfolio_agent",
            reason="LLM API key not configured",
            fallback=lambda: fallback_portfolio_agent(payload),
        )

    try:
        from agents.llm_config import normalize_provider
        from agents.llm_runner import run_structured_agent

        provider = normalize_provider(llm_provider)
        result = run_structured_agent(
            name="portfolio_agent",
            instruction_path=PORTFOLIO_AGENT_INSTRUCTION,
            user_message=user_message,
            output_schema=PortfolioAgentOutput,
            output_key="portfolio_agent_output",
            api_key=api_key,
            model=model,
            llm_provider=provider,
        )
    except Exception as exc:
        logger.exception("portfolio agent LLM call failed")
        return refuse_or_fallback(
            allow_fallback=allow_fallback,
            agent_name="portfolio_agent",
            reason=f"LLM call failed: {exc}",
            fallback=lambda: fallback_portfolio_agent(payload),
        )

    errors = validate_portfolio_agent_output(result, payload=payload)
    if errors:
        logger.warning("portfolio agent validation failed: %s", "; ".join(errors))
        return refuse_or_fallback(
            allow_fallback=allow_fallback,
            agent_name="portfolio_agent",
            reason=f"validation failed: {'; '.join(errors)}",
            fallback=lambda: fallback_portfolio_agent(payload),
        )
    return result
