from datetime import datetime, timezone

from agents.technical_input import TechnicalSignalInput
from agents.pipeline import run_signal_pipeline


def test_run_signal_pipeline_fallback_smoke():
    technical_input = TechnicalSignalInput(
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

    result = run_signal_pipeline(technical_input, api_key=None)

    assert result.fusion.signal_label
    assert result.technical.agent_name == "technical_agent"
    assert result.fusion.final_score >= -100
    assert result.fusion.final_score <= 100
