from datetime import date, datetime, timezone
from pathlib import Path

from agents.base import AgentOutput
from agents.fusion_result import FusionResult
from agents.fundamentals_output import FundamentalsAgentOutput
from agents.macro_output import MacroAgentOutput
from agents.news_output import NewsAgentOutput
from agents.pipeline import MultiHorizonPipelineResult
from agents.risk_output import RiskAgentOutput
from agents.technical_input import TechnicalSignalInput

from app.services.portfolio_cache import (
    load_cached_multi_horizon,
    portfolio_cache_key,
    save_cached_multi_horizon,
)


def _result() -> MultiHorizonPipelineResult:
    technical_input = TechnicalSignalInput(
        symbol="AAPL",
        timeframe="1D",
        signal="bullish",
        technical_score=70,
        trend_score=1,
        momentum_score=1,
        volume_score=0,
        relative_volume=1.1,
        atr=1.5,
        bar_time=datetime(2026, 7, 15, 20, 0, tzinfo=timezone.utc),
        source="yfinance",
    )
    fusion = FusionResult(
        final_score=40,
        signal_label="cautious_bullish",
        confidence=0.6,
        explanation="ok",
        risk_level="medium",
        invalidation_condition="n/a",
    )
    return MultiHorizonPipelineResult(
        technical_input=technical_input,
        technical=AgentOutput(
            agent_name="technical_agent",
            symbol="AAPL",
            score=70,
            confidence=0.7,
            summary="t",
        ),
        news=NewsAgentOutput(
            agent_name="news_agent",
            symbol="AAPL",
            score=0,
            confidence=0.4,
            summary="n",
        ),
        macro=MacroAgentOutput(
            agent_name="macro_agent",
            symbol="AAPL",
            score=0,
            confidence=0.4,
            summary="m",
            regime_label="neutral",
        ),
        fundamentals=FundamentalsAgentOutput(
            agent_name="fundamentals_agent",
            symbol="AAPL",
            score=10,
            confidence=0.5,
            summary="f",
        ),
        risk=RiskAgentOutput(
            agent_name="risk_agent",
            symbol="AAPL",
            score=0,
            confidence=0.5,
            summary="r",
        ),
        fusion_1d=fusion,
        fusion_5d=fusion,
        fusion_20d=fusion,
    )


def test_portfolio_cache_round_trip(tmp_path: Path):
    root = tmp_path / ".signal"
    result = _result()
    save_cached_multi_horizon(
        symbol="AAPL",
        evaluation_date=date(2026, 7, 16),
        mode="fallback",
        provider="gemini",
        result=result,
        model="gemini-3.5-flash",
        root=root,
    )
    loaded = load_cached_multi_horizon(
        symbol="AAPL",
        evaluation_date=date(2026, 7, 16),
        mode="fallback",
        provider="gemini",
        model="gemini-3.5-flash",
        root=root,
    )
    assert loaded is not None
    assert loaded.fusion_5d.final_score == 40
    assert loaded.technical.symbol == "AAPL"

    other_key = portfolio_cache_key(
        symbol="AAPL",
        evaluation_date=date(2026, 7, 16),
        mode="live",
        provider="gemini",
        model="gemini-3.5-flash",
    )
    same_day_fallback = portfolio_cache_key(
        symbol="AAPL",
        evaluation_date=date(2026, 7, 16),
        mode="fallback",
        provider="gemini",
        model="gemini-3.5-flash",
    )
    assert other_key != same_day_fallback
