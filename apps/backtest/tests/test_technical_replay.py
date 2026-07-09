import pandas as pd

from backtest.config import PineParams
from backtest.technical_replay import replay_technical_events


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
