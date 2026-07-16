import pandas as pd

from backtest.config import PineParams
from backtest.technical_replay import replay_technical_events, warmup_calendar_days


def _sample_frame() -> pd.DataFrame:
    dates = pd.date_range("2024-01-02", periods=60, freq="B")
    close = pd.Series(range(100, 160), index=dates, dtype=float)
    frame = pd.DataFrame(
        {
            "open": close - 0.5,
            "high": close + 1.0,
            "low": close - 1.0,
            "close": close,
            "volume": 1_000_000 + (close * 1000),
        },
        index=dates,
    )
    return frame


def test_replay_produces_events_with_scores():
    events = replay_technical_events(
        "TEST",
        _sample_frame(),
        pine=PineParams(),
    )
    assert isinstance(events, list)
    if events:
        event = events[0]
        assert event.technical_input.symbol == "TEST"
        assert 0 <= event.technical_input.technical_score <= 100
        assert event.entry_price > 0


def test_replay_respects_pine_threshold():
    frame = _sample_frame()
    strict = PineParams(rel_vol_threshold=10.0)
    loose = PineParams(rel_vol_threshold=0.5)
    strict_events = replay_technical_events("TEST", frame, pine=strict)
    loose_events = replay_technical_events("TEST", frame, pine=loose)
    assert len(loose_events) >= len(strict_events)


def test_warmup_calendar_days_covers_indicator_lengths():
    days = warmup_calendar_days(PineParams())
    assert days >= 50


def test_replay_with_sufficient_history_populates_atr_and_rel_vol():
    import numpy as np

    dates = pd.date_range("2024-01-02", periods=120, freq="B")
    close = pd.Series(
        100 + 10 * np.sin(np.linspace(0, 20, 120)),
        index=dates,
        dtype=float,
    )
    frame = pd.DataFrame(
        {
            "open": close - 0.5,
            "high": close + 1.0,
            "low": close - 1.0,
            "close": close,
            "volume": 1_000_000 + (close.abs() * 1000),
        },
        index=dates,
    )
    analysis_start = dates[40]
    events = replay_technical_events("TEST", frame, pine=PineParams())
    in_range = [
        event
        for event in events
        if event.technical_input.bar_time.date() >= analysis_start.date()
    ]
    assert in_range, "expected events after indicator warmup window"
    for event in in_range:
        assert event.technical_input.atr is not None
        assert event.technical_input.relative_volume > 0.0


def test_short_history_can_leave_atr_unset():
    frame = _sample_frame().iloc[:25]
    events = replay_technical_events("TEST", frame, pine=PineParams())
    assert events
    assert any(event.technical_input.atr is None for event in events)


def test_build_latest_daily_bar_from_completed_history():
    from backtest.technical_replay import build_latest_daily_bar

    latest = build_latest_daily_bar("TEST", _sample_frame(), pine=PineParams())
    assert latest.technical_input.symbol == "TEST"
    assert latest.technical_input.source == "yfinance"
    assert latest.current_price > 0
    assert latest.previous_close is not None
    assert latest.day_change_pct is not None


def test_build_latest_daily_bar_rejects_empty_frame():
    from backtest.technical_replay import build_latest_daily_bar
    import pytest

    with pytest.raises(ValueError, match="no price data"):
        build_latest_daily_bar("TEST", pd.DataFrame())
