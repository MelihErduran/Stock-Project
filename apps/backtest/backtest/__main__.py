from __future__ import annotations

import argparse
import os
from dataclasses import asdict
from datetime import date

from agents.fusion_weights import FusionWeights

from backtest.config import AgentMode, BacktestConfig, PineParams
from backtest.env import load_backtest_env, _normalize_provider
from backtest.report import write_report
from backtest.runner import run_backtest
from backtest.tune import run_tune
from backtest.universe import resolve_symbols


def _parse_date(value: str) -> date:
    return date.fromisoformat(value)


def _resolve_agent_mode_arg(args: argparse.Namespace) -> AgentMode:
    if args.live:
        return "live"
    if args.fallback:
        return "fallback"
    return "auto"


def _build_config(args: argparse.Namespace) -> BacktestConfig:
    env = load_backtest_env()
    symbols = resolve_symbols(
        symbols=args.symbols,
        symbols_file=args.symbols_file,
        universe=args.universe,
    )
    return BacktestConfig(
        symbols=symbols,
        start_date=_parse_date(args.start),
        end_date=_parse_date(args.end),
        horizon_days=args.horizon,
        finnhub_api_key=os.environ.get("FINNHUB_API_KEY", env.finnhub_api_key),
        news_lookback_days=env.news_lookback_days,
        macro_lookahead_days=env.macro_lookahead_days,
        earnings_risk_hours=env.earnings_risk_hours,
        agent_mode=_resolve_agent_mode_arg(args),
        llm_provider=_normalize_provider(
            args.llm_provider or os.environ.get("LLM_PROVIDER", env.llm_provider)
        ),
        gemini_api_key=os.environ.get("GEMINI_API_KEY", env.gemini_api_key),
        gemini_model=os.environ.get("GEMINI_MODEL", env.gemini_model),
        xai_api_key=os.environ.get("XAI_API_KEY", env.xai_api_key),
        xai_model=os.environ.get("XAI_MODEL", env.xai_model),
        use_cache=not args.no_cache,
        max_events=args.max_events,
        llm_delay_ms=args.llm_delay_ms,
        fusion_weights=FusionWeights(
            technical=args.fusion_technical,
            news=args.fusion_news,
            macro=args.fusion_macro,
            fundamentals=args.fusion_fundamentals,
            risk_penalty=args.fusion_risk_penalty,
        ),
        pine=PineParams(
            rel_vol_threshold=args.pine_rel_vol_threshold,
            bullish_cutoff=args.pine_bullish_cutoff,
            bearish_cutoff=args.pine_bearish_cutoff,
        ),
    )


def _config_dict(config: BacktestConfig, *, effective_agent_mode: str) -> dict:
    data = asdict(config)
    data["start_date"] = config.start_date.isoformat()
    data["end_date"] = config.end_date.isoformat()
    data["effective_agent_mode"] = effective_agent_mode
    data["gemini_api_key"] = "***" if config.gemini_api_key else ""
    data["xai_api_key"] = "***" if config.xai_api_key else ""
    data["finnhub_api_key"] = "***" if config.finnhub_api_key else ""
    return data


def cmd_run(args: argparse.Namespace) -> None:
    config = _build_config(args)
    results = run_backtest(config)
    for result in results:
        json_path, csv_path = write_report(
            config_dict=_config_dict(
                result.config,
                effective_agent_mode=result.effective_agent_mode,
            ),
            metrics=result.metrics,
            outcomes=result.outcomes,
            split_label=result.split_label,
        )
        horizon = config.horizon_days
        print(f"\n=== {result.split_label} ===")
        print(f"LLM provider: {result.config.llm_provider}")
        print(f"Agent mode: {result.effective_agent_mode}")
        print(f"Events: {result.metrics.total_events}")
        print(f"Actionable: {result.metrics.actionable_signals}")
        print(f"Watch-only rate: {result.metrics.watch_only_rate:.1%}")
        print(f"Win rate ({horizon}d): {result.metrics.win_rate.get(horizon, 0):.1%}")
        print(f"Mean return ({horizon}d): {result.metrics.mean_return.get(horizon, 0):.2%}")
        for benchmark in config.benchmarks:
            alpha = result.metrics.benchmark_alpha.get(benchmark, {}).get(horizon, 0)
            print(f"Alpha vs {benchmark} ({horizon}d): {alpha:.2%}")
        cache_total = result.cache_hits + result.cache_misses
        if cache_total:
            hit_rate = result.cache_hits / cache_total
            print(
                f"Cache: {result.cache_hits}/{cache_total} hits "
                f"({hit_rate:.1%})"
            )
        print(f"JSON: {json_path}")
        print(f"CSV: {csv_path}")


def cmd_tune(args: argparse.Namespace) -> None:
    config = _build_config(args)
    metric = args.metric or f"win_rate_{config.horizon_days}d"
    csv_path = run_tune(config, metric=metric, grid_args=args.grid)
    print(f"Tune results: {csv_path}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="backtest")
    sub = parser.add_subparsers(dest="command", required=True)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--symbols", default="NVDA,AAPL,MSFT")
    common.add_argument(
        "--symbols-file",
        default=None,
        help="Path to newline/comma-separated tickers (comments with # supported)",
    )
    common.add_argument(
        "--universe",
        default=None,
        choices=["top100"],
        help="Built-in symbol list (apps/backtest/data/)",
    )
    common.add_argument("--from", dest="start", default="2023-01-01")
    common.add_argument("--to", dest="end", default="2025-06-01")
    common.add_argument("--horizon", type=int, default=5)
    common.add_argument("--fusion-technical", type=float, default=0.30)
    common.add_argument("--fusion-news", type=float, default=0.20)
    common.add_argument("--fusion-macro", type=float, default=0.15)
    common.add_argument("--fusion-fundamentals", type=float, default=0.15)
    common.add_argument("--fusion-risk-penalty", type=float, default=0.20)
    common.add_argument("--pine-rel-vol-threshold", type=float, default=2.0)
    common.add_argument("--pine-bullish-cutoff", type=int, default=60)
    common.add_argument("--pine-bearish-cutoff", type=int, default=40)
    common.add_argument(
        "--llm-provider",
        choices=["gemini", "grok"],
        default=None,
        help="LLM provider for live agents (default: LLM_PROVIDER from apps/api/.env)",
    )
    mode = common.add_mutually_exclusive_group()
    mode.add_argument(
        "--live",
        action="store_true",
        help="Require live LLM agents (fail if provider API key missing)",
    )
    mode.add_argument(
        "--fallback",
        action="store_true",
        help="Force deterministic fallback agents",
    )
    common.add_argument(
        "--no-cache",
        action="store_true",
        help="Skip disk cache for pipeline results",
    )
    common.add_argument(
        "--max-events",
        type=int,
        default=None,
        help="Cap events per run for smoke tests",
    )
    common.add_argument(
        "--llm-delay-ms",
        type=int,
        default=200,
        help="Delay between uncached live LLM pipeline calls",
    )

    run_parser = sub.add_parser("run", parents=[common], help="Run historical backtest")
    run_parser.set_defaults(func=cmd_run)

    tune_parser = sub.add_parser("tune", parents=[common], help="Grid search parameters")
    tune_parser.add_argument(
        "--metric",
        default="",
        help="Metric to optimize (default: win_rate_{horizon}d)",
    )
    tune_parser.add_argument(
        "--grid",
        nargs="*",
        default=["fusion_technical=0.25,0.30,0.35"],
        help="Grid overrides, e.g. fusion_technical=0.25,0.30,0.35",
    )
    tune_parser.set_defaults(func=cmd_tune)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
