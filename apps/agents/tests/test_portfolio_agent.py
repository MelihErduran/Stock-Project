"""Day 7 Portfolio Agent — input budget, validation, fallback, ship criterion."""

from __future__ import annotations

import json
from types import SimpleNamespace

from agents.portfolio_agent import (
    PORTFOLIO_AGENT_PROMPT_VERSION,
    build_portfolio_agent_input,
    estimate_tokens,
    fallback_portfolio_agent,
    run_portfolio_agent,
    validate_portfolio_agent_output,
)
from agents.portfolio_agent_output import PortfolioAgentOutput, PortfolioAgentSections


def _eval(
    symbol: str,
    *,
    weight_hint: float | None = None,
    bias_5d: str = "neutral",
    attention: int = 0,
    factors: list[str] | None = None,
) -> SimpleNamespace:
    return SimpleNamespace(
        symbol=symbol,
        status="done",
        bias_1d="neutral",
        bias_5d=bias_5d,
        bias_20d="neutral",
        attention_score=attention,
        fusion_5d_json={
            "explanation": "quiet tape",
            "positive_factors": factors or [],
            "negative_factors": [],
        },
        technical_json={},
        news_json={},
        risk_json={"risk_flags": [], "risk_factors": []},
        _weight=weight_hint,
    )


def _concentrated_12_payload() -> tuple[dict, list]:
    """12-position demo with top-3 ≈ 68% — Day 7 ship criterion fixture."""
    weights = [30.0, 22.0, 16.0, 6.0, 5.0, 4.0, 4.0, 3.0, 3.0, 3.0, 2.0, 2.0]
    symbols = [
        "NVDA",
        "AAPL",
        "MSFT",
        "JNJ",
        "XOM",
        "JPM",
        "WMT",
        "PG",
        "KO",
        "VZ",
        "T",
        "PFE",
    ]
    assert abs(sum(weights) - 100.0) < 1e-6
    assert sum(weights[:3]) == 68.0

    positions_metrics = []
    evaluations = []
    for sym, w in zip(symbols, weights, strict=True):
        positions_metrics.append(
            {
                "symbol": sym,
                "weight_pct": w,
                "value": w * 100,
                "sector": "Technology" if sym in {"NVDA", "AAPL", "MSFT"} else "Other",
            }
        )
        evaluations.append(_eval(sym, attention=int(w), bias_5d="bullish" if w >= 16 else "neutral"))

    metrics = {
        "total_value": 10000.0,
        "concentration": {
            "top1_pct": 30.0,
            "top3_pct": 68.0,
            "top5_pct": 79.0,
            "herfindahl": 0.18,
        },
        "sector_exposure": {"Technology": 68.0, "Other": 32.0},
        "macro_exposure": {"fed_sensitive": 68.0, "defensive": 20.0, "cyclical": 8.0, "commodity": 4.0, "other": 0.0},
        "earnings_cluster": {"count": 0, "weight_pct": 0.0, "symbols": [], "window_days": 7},
        "flags": ["concentration_top1", "concentration_top3", "sector_Technology", "correlation_mega_cap_tech"],
        "positions": positions_metrics,
        "as_of": "2026-07-16",
    }
    return metrics, evaluations


def test_prompt_version_constant():
    assert PORTFOLIO_AGENT_PROMPT_VERSION.startswith("portfolio_agent_")


def test_input_under_token_budget():
    metrics, evaluations = _concentrated_12_payload()
    payload = build_portfolio_agent_input(metrics=metrics, evaluations=evaluations)
    encoded = json.dumps(
        {k: v for k, v in payload.items() if not k.startswith("_")},
        separators=(",", ":"),
        default=str,
    )
    assert estimate_tokens(encoded) <= 1500
    assert payload["_meta"]["approx_tokens"] <= 1500
    assert len(payload["positions"]) == 12


def test_fallback_concentration_ship_criterion():
    metrics, evaluations = _concentrated_12_payload()
    payload = build_portfolio_agent_input(metrics=metrics, evaluations=evaluations)
    result = fallback_portfolio_agent(payload)

    assert result.verdict == "attention_needed"
    note = result.sections.concentration_note
    assert "NVDA" in note
    assert "AAPL" in note or "MSFT" in note
    assert "68" in note or "top-3" in note.lower()
    assert "concentration_top3" in result.risk_flags


def test_run_portfolio_agent_uses_fallback_without_api_key():
    metrics, evaluations = _concentrated_12_payload()
    result = run_portfolio_agent(
        metrics=metrics,
        evaluations=evaluations,
        api_key=None,
    )
    assert result.verdict == "attention_needed"
    assert "NVDA" in result.sections.concentration_note


def test_steady_when_no_hard_flags():
    metrics = {
        "total_value": 1000.0,
        "concentration": {"top1_pct": 20.0, "top3_pct": 50.0, "top5_pct": 70.0, "herfindahl": 0.1},
        "sector_exposure": {"Technology": 30.0, "Health Care": 30.0, "Financials": 40.0},
        "macro_exposure": {"fed_sensitive": 30.0, "defensive": 30.0, "cyclical": 40.0, "commodity": 0.0, "other": 0.0},
        "earnings_cluster": {"count": 0, "weight_pct": 0.0, "symbols": []},
        "flags": [],
        "positions": [
            {"symbol": "AAPL", "weight_pct": 20.0},
            {"symbol": "JNJ", "weight_pct": 30.0},
            {"symbol": "JPM", "weight_pct": 50.0},
        ],
    }
    evaluations = [_eval("AAPL"), _eval("JNJ"), _eval("JPM")]
    result = run_portfolio_agent(metrics=metrics, evaluations=evaluations, api_key=None)
    assert result.verdict == "steady"
    assert result.risk_flags == []


def test_validation_rejects_foreign_ticker():
    metrics, evaluations = _concentrated_12_payload()
    payload = build_portfolio_agent_input(metrics=metrics, evaluations=evaluations)
    bad = PortfolioAgentOutput(
        headline="TSLA dominates risk.",
        verdict="attention_needed",
        confidence=0.6,
        sections=PortfolioAgentSections(
            concentration_note="TSLA is 40% of the book.",
            sector_note="ok",
            macro_note="ok",
            earnings_cluster_note="ok",
        ),
        risk_flags=["concentration_top3"],
    )
    errors = validate_portfolio_agent_output(bad, payload=payload)
    assert any("TSLA" in e for e in errors)


def test_validation_rejects_action_verbs():
    metrics, evaluations = _concentrated_12_payload()
    payload = build_portfolio_agent_input(metrics=metrics, evaluations=evaluations)
    bad = PortfolioAgentOutput(
        headline="You should sell NVDA.",
        verdict="attention_needed",
        sections=PortfolioAgentSections(
            concentration_note="Sell NVDA and AAPL.",
        ),
        risk_flags=["concentration_top3"],
    )
    errors = validate_portfolio_agent_output(bad, payload=payload)
    assert any("action verbs" in e for e in errors)


def test_validation_rejects_wrong_steady_verdict():
    payload = {
        "metrics": {
            "flags": [],
            "concentration": {"top1_pct": 10, "top3_pct": 25},
            "positions": [{"symbol": "AAPL", "weight_pct": 10}],
        },
        "positions": [{"symbol": "AAPL", "weight_pct": 10, "risk_flags": []}],
    }
    bad = PortfolioAgentOutput(
        headline="Attention needed.",
        verdict="attention_needed",
        sections=PortfolioAgentSections(concentration_note="AAPL is fine."),
    )
    errors = validate_portfolio_agent_output(bad, payload=payload)
    assert any("steady" in e for e in errors)


def test_validation_requires_top_holding_in_concentration_note():
    metrics, evaluations = _concentrated_12_payload()
    payload = build_portfolio_agent_input(metrics=metrics, evaluations=evaluations)
    bad = PortfolioAgentOutput(
        headline="Concentrated book.",
        verdict="attention_needed",
        sections=PortfolioAgentSections(
            concentration_note="Top-3 weight is elevated at 68%.",
        ),
        risk_flags=["concentration_top3"],
    )
    errors = validate_portfolio_agent_output(bad, payload=payload)
    assert any("concentration_note" in e for e in errors)


def test_validation_accepts_grounded_output():
    metrics, evaluations = _concentrated_12_payload()
    payload = build_portfolio_agent_input(metrics=metrics, evaluations=evaluations)
    good = fallback_portfolio_agent(payload)
    assert validate_portfolio_agent_output(good, payload=payload) == []
