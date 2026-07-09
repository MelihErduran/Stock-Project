from __future__ import annotations

import csv
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from backtest.config import BacktestConfig
from backtest.report import default_output_dir
from backtest.runner import run_backtest


def _parse_grid(grid_args: list[str]) -> dict[str, list]:
    grid: dict[str, list] = {}
    for item in grid_args:
        if "=" not in item:
            continue
        key, values = item.split("=", 1)
        grid[key.strip()] = [v.strip() for v in values.split(",") if v.strip()]
    return grid


def _apply_overrides(config: BacktestConfig, overrides: dict[str, str]) -> BacktestConfig:
    pine = config.pine
    weights = config.fusion_weights
    pine_updates: dict = {}
    weight_updates: dict = {}

    for key, value in overrides.items():
        if key.startswith("pine_"):
            field = key.removeprefix("pine_")
            if hasattr(pine, field):
                current = getattr(pine, field)
                pine_updates[field] = type(current)(value)
        elif key.startswith("fusion_"):
            field = key.removeprefix("fusion_")
            if hasattr(weights, field):
                weight_updates[field] = float(value)

    if pine_updates:
        pine = replace(pine, **pine_updates)
    if weight_updates:
        weights = replace(weights, **weight_updates)

    return replace(config, pine=pine, fusion_weights=weights)


def _metric_value(result, metric: str) -> float:
    horizon = result.config.horizon_days
    metrics = result.metrics
    if metric == "win_rate":
        return metrics.win_rate.get(horizon, 0.0)
    if metric == f"win_rate_{horizon}d":
        return metrics.win_rate.get(horizon, 0.0)
    if metric == "mean_return":
        return metrics.mean_return.get(horizon, 0.0)
    if metric == f"mean_return_{horizon}d":
        return metrics.mean_return.get(horizon, 0.0)
    if metric.startswith("alpha_"):
        benchmark = metric.removeprefix("alpha_").split("_")[0].upper()
        return metrics.benchmark_alpha.get(benchmark, {}).get(horizon, 0.0)
    return metrics.win_rate.get(horizon, 0.0)


def _expand_grid(grid: dict[str, list]) -> list[dict[str, str]]:
    if not grid:
        return [{}]
    keys = list(grid.keys())
    combos: list[dict[str, str]] = [{}]

    for key in keys:
        next_combos: list[dict[str, str]] = []
        for combo in combos:
            for value in grid[key]:
                item = dict(combo)
                item[key] = value
                next_combos.append(item)
        combos = next_combos
    return combos


def run_tune(
    base_config: BacktestConfig,
    *,
    metric: str,
    grid_args: list[str],
    output_dir: Path | None = None,
) -> Path:
    grid = _parse_grid(grid_args)
    combos = _expand_grid(grid)
    out = default_output_dir(output_dir)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    csv_path = out / f"tune_{stamp}.csv"

    rows: list[dict] = []

    for overrides in combos:
        config = _apply_overrides(base_config, overrides)
        results = run_backtest(config)
        in_sample = results[0]
        out_sample = results[1] if len(results) > 1 else None
        row = {
            **overrides,
            "metric": metric,
            "in_sample_score": _metric_value(in_sample, metric),
            "in_sample_actionable": in_sample.metrics.actionable_signals,
            "out_sample_score": _metric_value(out_sample, metric) if out_sample else None,
            "out_sample_actionable": out_sample.metrics.actionable_signals if out_sample else None,
        }
        rows.append(row)

    rows.sort(key=lambda r: r["in_sample_score"], reverse=True)

    fieldnames = list(rows[0].keys()) if rows else ["metric"]
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    best = rows[0] if rows else {}
    best_path = out / f"tune_best_{stamp}.json"
    best_path.write_text(
        __import__("json").dumps(
            {
                "metric": metric,
                "best_overrides": {k: v for k, v in best.items() if k not in {
                    "metric", "in_sample_score", "in_sample_actionable",
                    "out_sample_score", "out_sample_actionable",
                }},
                "in_sample_score": best.get("in_sample_score"),
                "out_sample_score": best.get("out_sample_score"),
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    return csv_path
