from __future__ import annotations

from dataclasses import dataclass, field

from backtest.forward_returns import directional_return, direction_from_signal_label


@dataclass
class TradeOutcome:
    symbol: str
    bar_time: str
    signal_label: str
    final_score: int
    direction: str
    entry_price: float
    returns: dict[int, float | None] = field(default_factory=dict)
    benchmark_returns: dict[str, dict[int, float | None]] = field(default_factory=dict)
    watch_only: bool = False
    agent_mode: str | None = None
    news_article_count: int | None = None
    news_source: str | None = None
    news_summary: str | None = None
    macro_regime: str | None = None
    fundamentals_quality: str | None = None
    risk_penalty: int | None = None
    explanation: str | None = None


@dataclass
class BacktestMetrics:
    total_events: int
    actionable_signals: int
    watch_only_count: int
    watch_only_rate: float
    win_rate: dict[int, float]
    mean_return: dict[int, float]
    avg_win: dict[int, float]
    avg_loss: dict[int, float]
    max_drawdown: dict[int, float]
    benchmark_mean: dict[str, dict[int, float]]
    benchmark_alpha: dict[str, dict[int, float]]


def _max_drawdown(returns: list[float]) -> float:
    if not returns:
        return 0.0
    cumulative = 0.0
    peak = 0.0
    max_dd = 0.0
    for value in returns:
        cumulative += value
        peak = max(peak, cumulative)
        max_dd = min(max_dd, cumulative - peak)
    return max_dd


def compute_metrics(
    outcomes: list[TradeOutcome],
    *,
    horizons: tuple[int, ...],
    benchmarks: tuple[str, ...],
) -> BacktestMetrics:
    total = len(outcomes)
    watch_only = sum(1 for o in outcomes if o.watch_only)
    actionable = [o for o in outcomes if not o.watch_only]

    win_rate: dict[int, float] = {}
    mean_return: dict[int, float] = {}
    avg_win: dict[int, float] = {}
    avg_loss: dict[int, float] = {}
    max_drawdown: dict[int, float] = {}
    benchmark_mean: dict[str, dict[int, float]] = {
        b: {} for b in benchmarks
    }
    benchmark_alpha: dict[str, dict[int, float]] = {
        b: {} for b in benchmarks
    }

    for horizon in horizons:
        rets = [
            o.returns[horizon]
            for o in actionable
            if horizon in o.returns and o.returns[horizon] is not None
        ]
        if rets:
            wins = [r for r in rets if r > 0]
            losses = [r for r in rets if r <= 0]
            win_rate[horizon] = len(wins) / len(rets)
            mean_return[horizon] = sum(rets) / len(rets)
            avg_win[horizon] = sum(wins) / len(wins) if wins else 0.0
            avg_loss[horizon] = sum(losses) / len(losses) if losses else 0.0
            max_drawdown[horizon] = _max_drawdown(rets)
        else:
            win_rate[horizon] = 0.0
            mean_return[horizon] = 0.0
            avg_win[horizon] = 0.0
            avg_loss[horizon] = 0.0
            max_drawdown[horizon] = 0.0

        for benchmark in benchmarks:
            bench_rets = [
                o.benchmark_returns.get(benchmark, {}).get(horizon)
                for o in actionable
                if o.benchmark_returns.get(benchmark, {}).get(horizon) is not None
            ]
            if bench_rets:
                bm = sum(bench_rets) / len(bench_rets)
                benchmark_mean[benchmark][horizon] = bm
                benchmark_alpha[benchmark][horizon] = mean_return.get(horizon, 0.0) - bm
            else:
                benchmark_mean[benchmark][horizon] = 0.0
                benchmark_alpha[benchmark][horizon] = 0.0

    return BacktestMetrics(
        total_events=total,
        actionable_signals=len(actionable),
        watch_only_count=watch_only,
        watch_only_rate=(watch_only / total) if total else 0.0,
        win_rate=win_rate,
        mean_return=mean_return,
        avg_win=avg_win,
        avg_loss=avg_loss,
        max_drawdown=max_drawdown,
        benchmark_mean=benchmark_mean,
        benchmark_alpha=benchmark_alpha,
    )


def label_outcome(
    *,
    symbol: str,
    bar_time,
    signal_label: str,
    final_score: int,
    recommended_mode: str,
    entry_price: float,
    price_series: list[float],
    entry_index: int,
    benchmark_data: dict[str, tuple[int, list[float]]],
    horizons: tuple[int, ...],
    agent_mode: str | None = None,
    news_article_count: int | None = None,
    news_source: str | None = None,
    news_summary: str | None = None,
    macro_regime: str | None = None,
    fundamentals_quality: str | None = None,
    risk_penalty: int | None = None,
    explanation: str | None = None,
) -> TradeOutcome:
    watch_only = (
        recommended_mode == "watch_only" or signal_label == "high_risk_no_trade"
    )
    direction = direction_from_signal_label(signal_label)
    outcome = TradeOutcome(
        symbol=symbol,
        bar_time=bar_time.isoformat() if hasattr(bar_time, "isoformat") else str(bar_time),
        signal_label=signal_label,
        final_score=final_score,
        direction=direction,
        entry_price=entry_price,
        watch_only=watch_only,
        agent_mode=agent_mode,
        news_article_count=news_article_count,
        news_source=news_source,
        news_summary=news_summary,
        macro_regime=macro_regime,
        fundamentals_quality=fundamentals_quality,
        risk_penalty=risk_penalty,
        explanation=explanation,
    )

    if watch_only:
        return outcome

    outcome.benchmark_returns = {}
    for benchmark in benchmark_data:
        outcome.benchmark_returns[benchmark] = {}

    for horizon in horizons:
        exit_price = price_series[entry_index + horizon] if entry_index + horizon < len(price_series) else None
        if exit_price is None:
            outcome.returns[horizon] = None
        else:
            outcome.returns[horizon] = directional_return(direction, entry_price, exit_price)

        for benchmark, (bench_index, series) in benchmark_data.items():
            bench_exit = (
                series[bench_index + horizon]
                if bench_index + horizon < len(series)
                else None
            )
            if bench_exit is None:
                outcome.benchmark_returns[benchmark][horizon] = None
            else:
                bench_entry = series[bench_index]
                outcome.benchmark_returns[benchmark][horizon] = directional_return(
                    "long", bench_entry, bench_exit
                )

    return outcome
