from datetime import datetime, timezone
from unittest.mock import patch

from agents.base import AgentOutput
from agents.fusion_result import FusionResult
from agents.fusion_weights import BALANCED_HORIZON_WEIGHTS, FusionWeights
from agents.fundamentals_output import FundamentalsAgentOutput
from agents.macro_output import MacroAgentOutput
from agents.news_output import NewsAgentOutput
from agents.pipeline import (
    UpstreamPipelineResult,
    fuse_multi_horizon,
    run_multi_horizon_pipeline,
    run_signal_pipeline,
    run_upstream_pipeline,
)
from agents.risk_output import RiskAgentOutput
from agents.technical_input import TechnicalSignalInput
from agents.v3_labels import to_v3_bias, v3_bias_from_score


def _technical_input() -> TechnicalSignalInput:
    return TechnicalSignalInput(
        symbol="NVDA",
        timeframe="1D",
        signal="bullish",
        technical_score=78,
        trend_score=1,
        momentum_score=1,
        volume_score=1,
        relative_volume=2.4,
        atr=12.5,
        bar_time=datetime(2026, 7, 6, 12, 0, tzinfo=timezone.utc),
        source="test",
    )


def test_balanced_horizon_weights_match_spec():
    assert BALANCED_HORIZON_WEIGHTS["1d"].technical == 0.45
    assert BALANCED_HORIZON_WEIGHTS["5d"] == FusionWeights()
    assert BALANCED_HORIZON_WEIGHTS["20d"].fundamentals == 0.35


def test_aggressive_and_conservative_presets():
    from agents.fusion_weights import (
        AGGRESSIVE_HORIZON_WEIGHTS,
        CONSERVATIVE_HORIZON_WEIGHTS,
        horizon_weights,
        weights_for_preset,
    )

    assert weights_for_preset("aggressive") is AGGRESSIVE_HORIZON_WEIGHTS
    assert weights_for_preset("conservative") is CONSERVATIVE_HORIZON_WEIGHTS
    assert horizon_weights("5d", preset="aggressive").technical == 0.40
    assert horizon_weights("5d", preset="conservative").risk_penalty == 0.25
    # Aggressive tilts more technical than balanced; conservative less.
    assert (
        horizon_weights("5d", preset="aggressive").technical
        > horizon_weights("5d", preset="balanced").technical
    )
    assert (
        horizon_weights("5d", preset="conservative").technical
        < horizon_weights("5d", preset="balanced").technical
    )


def test_v3_label_translation():
    assert v3_bias_from_score(70) == "strong_bullish"
    assert v3_bias_from_score(35) == "bullish"
    assert v3_bias_from_score(15) == "lean_bullish"
    assert v3_bias_from_score(0) == "neutral"
    assert v3_bias_from_score(-15) == "lean_bearish"
    assert v3_bias_from_score(-35) == "bearish"
    assert v3_bias_from_score(-70) == "strong_bearish"

    # Bias follows final_score, not the legacy cautious_* label.
    fusion = FusionResult(
        final_score=22,
        signal_label="cautious_bullish",
        confidence=0.7,
        explanation="x",
        risk_level="medium",
        invalidation_condition="y",
    )
    assert to_v3_bias(fusion) == "lean_bullish"

    no_trade = FusionResult(
        final_score=10,
        signal_label="high_risk_no_trade",
        confidence=0.5,
        explanation="x",
        risk_level="high",
        invalidation_condition="y",
        recommended_mode="watch_only",
    )
    assert to_v3_bias(no_trade) == "high_risk_watch"


def test_horizon_scores_map_to_distinct_lean_bands():
    """Typical weight-driven spreads should not all collapse to neutral."""
    assert v3_bias_from_score(32) == "lean_bullish"
    assert v3_bias_from_score(15) == "lean_bullish"
    assert v3_bias_from_score(-8) == "neutral"
    assert [v3_bias_from_score(s) for s in (54, 39, 26)] == [
        "bullish",
        "bullish",
        "lean_bullish",
    ]


def test_fuse_multi_horizon_reuses_upstream_and_varies_by_weights():
    upstream = UpstreamPipelineResult(
        technical_input=_technical_input(),
        technical=AgentOutput(
            agent_name="technical_agent",
            symbol="NVDA",
            score=80,
            confidence=0.8,
            summary="Tech strong",
        ),
        news=NewsAgentOutput(
            agent_name="news_agent",
            symbol="NVDA",
            score=40,
            confidence=0.6,
            summary="News ok",
        ),
        macro=MacroAgentOutput(
            agent_name="macro_agent",
            symbol="NVDA",
            score=0,
            confidence=0.5,
            summary="Macro quiet",
            regime_label="neutral",
        ),
        fundamentals=FundamentalsAgentOutput(
            agent_name="fundamentals_agent",
            symbol="NVDA",
            score=-20,
            confidence=0.5,
            summary="Fundamentals soft",
        ),
        risk=RiskAgentOutput(
            agent_name="risk_agent",
            symbol="NVDA",
            score=0,
            confidence=0.5,
            summary="Clear",
            risk_penalty=10,
        ),
    )

    calls: list[FusionWeights] = []

    def fake_fusion(*_args, fusion_weights=None, **_kwargs):
        weights = fusion_weights or FusionWeights()
        calls.append(weights)
        # Emphasize technical so 1d > 20d when fundamentals are weak.
        score = round(
            weights.technical * 80
            + weights.news * 40
            + weights.macro * 0
            + weights.fundamentals * -20
            - weights.risk_penalty * 10
        )
        return FusionResult(
            final_score=score,
            signal_label="cautious_bullish" if score >= 35 else "neutral",
            confidence=0.6,
            explanation="test",
            risk_level="medium",
            invalidation_condition="n/a",
        )

    with patch("agents.pipeline.run_fusion_v4", side_effect=fake_fusion):
        result = fuse_multi_horizon(upstream, api_key=None)

    assert len(calls) == 3
    assert calls[0] == BALANCED_HORIZON_WEIGHTS["1d"]
    assert calls[1] == BALANCED_HORIZON_WEIGHTS["5d"]
    assert calls[2] == BALANCED_HORIZON_WEIGHTS["20d"]
    assert result.fusion_1d.final_score > result.fusion_20d.final_score
    assert result.fusion is result.fusion_5d


def test_run_multi_horizon_pipeline_fallback_smoke():
    result = run_multi_horizon_pipeline(_technical_input(), api_key=None)
    assert result.fusion_1d.signal_label
    assert result.fusion_5d.signal_label
    assert result.fusion_20d.signal_label
    assert result.technical.agent_name == "technical_agent"


def test_run_signal_pipeline_still_single_fusion():
    result = run_signal_pipeline(_technical_input(), api_key=None)
    assert result.fusion.signal_label
    upstream = run_upstream_pipeline(_technical_input(), api_key=None)
    assert upstream.technical.agent_name == "technical_agent"
