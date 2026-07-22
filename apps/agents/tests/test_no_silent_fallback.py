"""Live agents refuse silent fallback when allow_fallback=False."""

from datetime import datetime, timezone

import pytest

from agents.errors import AgentUnavailableError
from agents.technical_agent import run_technical_agent
from agents.technical_input import TechnicalSignalInput


def _input() -> TechnicalSignalInput:
    return TechnicalSignalInput(
        symbol="NVDA",
        timeframe="1D",
        signal="bullish_breakout",
        technical_score=72,
        trend_score=1,
        momentum_score=1,
        volume_score=0,
        relative_volume=1.2,
        atr=2.5,
        bar_time=datetime(2026, 7, 16, 16, 0, tzinfo=timezone.utc),
    )


def test_technical_agent_errors_without_key_when_fallback_disabled():
    with pytest.raises(AgentUnavailableError, match="API key"):
        run_technical_agent(_input(), api_key=None, allow_fallback=False)


def test_technical_agent_still_falls_back_by_default():
    out = run_technical_agent(_input(), api_key=None, allow_fallback=True)
    assert out.agent_name == "technical_agent"
