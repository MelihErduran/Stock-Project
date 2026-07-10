from __future__ import annotations

import sys
import time
from dataclasses import dataclass, replace
from datetime import date, timedelta

import pandas as pd

from agents.pipeline import PipelineResult

from backtest.cache import load_cached_pipeline, save_cached_pipeline
from backtest.config import BacktestConfig
from backtest.env import validate_live_preflight
from backtest.metrics import BacktestMetrics, TradeOutcome, compute_metrics, label_outcome
from backtest.pipeline import effective_agent_mode, run_backtest_pipeline
from backtest.price_fetcher import fetch_ohlcv
from backtest.technical_replay import replay_technical_events, warmup_calendar_days


@dataclass
class BacktestResult:
    config: BacktestConfig
    metrics: BacktestMetrics
    outcomes: list[TradeOutcome]
    split_label: str
    effective_agent_mode: str
    cache_hits: int = 0
    cache_misses: int = 0


def _date_index_map(frame: pd.DataFrame) -> dict:
    return {ts.date(): idx for idx, ts in enumerate(frame.index)}


def _split_config(config: BacktestConfig) -> tuple[BacktestConfig, BacktestConfig | None]:
    if config.validation_split <= 0:
        return config, None
    total_days = (config.end_date - config.start_date).days
    if total_days < 30:
        return config, None
    split_days = int(total_days * (1 - config.validation_split))
    in_sample_end = config.start_date + timedelta(days=split_days)
    in_sample = replace(config, end_date=in_sample_end)
    out_sample = replace(config, start_date=in_sample_end + timedelta(days=1))
    if out_sample.start_date >= out_sample.end_date:
        return config, None
    return in_sample, out_sample


def _agent_snapshot(
    pipeline: PipelineResult,
    *,
    effective_mode: str,
) -> dict:
    return {
        "agent_mode": effective_mode,
        "news_article_count": pipeline.news_article_count,
        "news_source": pipeline.news_source,
        "news_summary": pipeline.news.summary or None,
        "macro_regime": pipeline.macro.regime_label,
        "fundamentals_quality": pipeline.fundamentals.quality_label,
        "risk_penalty": pipeline.risk.risk_penalty,
        "explanation": pipeline.fusion.explanation or None,
    }


def _run_for_config(config: BacktestConfig, split_label: str) -> BacktestResult:
    effective_mode = effective_agent_mode(config)
    validate_live_preflight(
        effective_mode=effective_mode,
        finnhub_api_key=config.finnhub_api_key,
    )

    all_symbols = list(dict.fromkeys([*config.symbols, *config.benchmarks]))
    warmup_days = warmup_calendar_days(config.pine)
    fetch_start = config.start_date - timedelta(days=warmup_days)
    frames = fetch_ohlcv(all_symbols, fetch_start, config.end_date)

    benchmark_frames: dict[str, pd.DataFrame] = {}
    for benchmark in config.benchmarks:
        frame = frames.get(benchmark)
        if frame is not None and not frame.empty:
            benchmark_frames[benchmark] = frame

    outcomes: list[TradeOutcome] = []
    cache_hits = 0
    cache_misses = 0
    events_processed = 0

    for symbol in config.symbols:
        frame = frames.get(symbol.upper())
        if frame is None or frame.empty:
            continue

        closes = frame["close"].tolist()
        date_map = _date_index_map(frame)
        events = replay_technical_events(
            symbol.upper(),
            frame,
            pine=config.pine,
            timeframe=config.timeframe,
        )
        in_range_events = [
            event
            for event in events
            if config.start_date
            <= event.technical_input.bar_time.date()
            <= config.end_date
        ]

        for event_index, event in enumerate(in_range_events, start=1):
            if config.max_events is not None and events_processed >= config.max_events:
                break

            bar_date = event.technical_input.bar_time.date()
            entry_index = date_map.get(bar_date)
            if entry_index is None:
                continue

            bar_time_str = (
                event.technical_input.bar_time.isoformat()
                if hasattr(event.technical_input.bar_time, "isoformat")
                else str(event.technical_input.bar_time)
            )
            print(
                f"Processing {symbol.upper()} event {event_index}/{len(in_range_events)} "
                f"({bar_date})...",
                file=sys.stderr,
            )

            pipeline: PipelineResult | None = None
            if config.use_cache:
                pipeline = load_cached_pipeline(
                    symbol=symbol.upper(),
                    bar_time=bar_time_str,
                    config=config,
                    effective_mode=effective_mode,
                )
                if pipeline is not None:
                    cache_hits += 1

            if pipeline is None:
                cache_misses += 1
                pipeline = run_backtest_pipeline(event, config)
                if config.use_cache:
                    save_cached_pipeline(
                        symbol=symbol.upper(),
                        bar_time=bar_time_str,
                        config=config,
                        effective_mode=effective_mode,
                        result=pipeline,
                    )
                if effective_mode == "live" and config.llm_delay_ms > 0:
                    time.sleep(config.llm_delay_ms / 1000.0)

            fusion = pipeline.fusion
            snapshot = _agent_snapshot(pipeline, effective_mode=effective_mode)

            benchmark_data: dict[str, tuple[int, list[float]]] = {}
            for benchmark, b_frame in benchmark_frames.items():
                b_date_map = _date_index_map(b_frame)
                b_idx = b_date_map.get(bar_date)
                if b_idx is not None:
                    benchmark_data[benchmark] = (
                        b_idx,
                        b_frame["close"].tolist(),
                    )

            outcome = label_outcome(
                symbol=symbol.upper(),
                bar_time=event.technical_input.bar_time,
                signal_label=fusion.signal_label,
                final_score=fusion.final_score,
                recommended_mode=fusion.recommended_mode,
                entry_price=event.entry_price,
                price_series=closes,
                entry_index=entry_index,
                benchmark_data=benchmark_data,
                horizons=config.horizons,
                **snapshot,
            )
            outcomes.append(outcome)
            events_processed += 1

        if config.max_events is not None and events_processed >= config.max_events:
            break

    metrics = compute_metrics(
        outcomes,
        horizons=config.horizons,
        benchmarks=config.benchmarks,
    )
    return BacktestResult(
        config=config,
        metrics=metrics,
        outcomes=outcomes,
        split_label=split_label,
        effective_agent_mode=effective_mode,
        cache_hits=cache_hits,
        cache_misses=cache_misses,
    )


def run_backtest(config: BacktestConfig) -> list[BacktestResult]:
    in_sample, out_sample = _split_config(config)
    results = [_run_for_config(in_sample, "in_sample")]
    if out_sample is not None:
        results.append(_run_for_config(out_sample, "out_sample"))
    return results
