from datetime import datetime, timezone

from agents.pipeline import run_signal_pipeline
from agents.technical_input import TechnicalSignalInput

from backtest.cache import load_cached_pipeline, save_cached_pipeline
from backtest.config import BacktestConfig


def _sample_pipeline():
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
        bar_time=datetime(2024, 3, 15, 12, 0, tzinfo=timezone.utc),
        source="test",
    )
    return run_signal_pipeline(technical_input, api_key=None)


def test_pipeline_cache_round_trip(tmp_path):
    config = BacktestConfig(
        llm_provider="grok",
        xai_model="grok-3-mini",
        finnhub_api_key="finnhub-test",
        news_lookback_days=7,
        macro_lookahead_days=14,
        earnings_risk_hours=48,
    )
    result = _sample_pipeline()
    bar_time = result.technical_input.bar_time.isoformat()

    save_cached_pipeline(
        symbol="NVDA",
        bar_time=bar_time,
        config=config,
        effective_mode="fallback",
        result=result,
        root=tmp_path,
    )

    cached = load_cached_pipeline(
        symbol="NVDA",
        bar_time=bar_time,
        config=config,
        effective_mode="fallback",
        root=tmp_path,
    )

    assert cached is not None
    assert cached.fusion.signal_label == result.fusion.signal_label
    assert cached.news_article_count == result.news_article_count
    assert cached.technical.score == result.technical.score


def test_pipeline_cache_miss_on_mode_change(tmp_path):
    config = BacktestConfig()
    result = _sample_pipeline()
    bar_time = result.technical_input.bar_time.isoformat()

    save_cached_pipeline(
        symbol="NVDA",
        bar_time=bar_time,
        config=config,
        effective_mode="fallback",
        result=result,
        root=tmp_path,
    )

    cached = load_cached_pipeline(
        symbol="NVDA",
        bar_time=bar_time,
        config=config,
        effective_mode="live",
        root=tmp_path,
    )

    assert cached is None
