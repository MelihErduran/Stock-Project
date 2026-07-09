from backtest.metrics import TradeOutcome, compute_metrics, label_outcome
import pytest


def test_compute_metrics_win_rate_and_drawdown():
    outcomes = [
        TradeOutcome(
            symbol="NVDA",
            bar_time="2024-01-02T00:00:00+00:00",
            signal_label="cautious_bullish",
            final_score=40,
            direction="long",
            entry_price=100.0,
            returns={5: 0.05},
            benchmark_returns={"SPY": {5: 0.01}},
        ),
        TradeOutcome(
            symbol="NVDA",
            bar_time="2024-01-03T00:00:00+00:00",
            signal_label="cautious_bullish",
            final_score=35,
            direction="long",
            entry_price=100.0,
            returns={5: -0.02},
            benchmark_returns={"SPY": {5: 0.005}},
        ),
        TradeOutcome(
            symbol="NVDA",
            bar_time="2024-01-04T00:00:00+00:00",
            signal_label="high_risk_no_trade",
            final_score=10,
            direction="long",
            entry_price=100.0,
            watch_only=True,
        ),
    ]

    metrics = compute_metrics(outcomes, horizons=(5,), benchmarks=("SPY",))

    assert metrics.total_events == 3
    assert metrics.actionable_signals == 2
    assert metrics.watch_only_count == 1
    assert metrics.win_rate[5] == 0.5
    assert metrics.mean_return[5] == pytest.approx(0.015)
    assert metrics.benchmark_alpha["SPY"][5] == pytest.approx(0.0075)


def test_label_outcome_skips_returns_for_watch_only():
    outcome = label_outcome(
        symbol="NVDA",
        bar_time="2024-01-02",
        signal_label="high_risk_no_trade",
        final_score=0,
        recommended_mode="watch_only",
        entry_price=100.0,
        price_series=[100, 101, 102],
        entry_index=0,
        benchmark_data={},
        horizons=(1,),
    )
    assert outcome.watch_only is True
    assert outcome.returns == {}
