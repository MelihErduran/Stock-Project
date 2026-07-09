from __future__ import annotations

import csv
import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from backtest.metrics import BacktestMetrics, TradeOutcome


def default_output_dir(root: Path | None = None) -> Path:
    base = root or Path.cwd()
    output = base / ".signal" / "backtests"
    output.mkdir(parents=True, exist_ok=True)
    return output


def write_report(
    *,
    config_dict: dict,
    metrics: BacktestMetrics,
    outcomes: list[TradeOutcome],
    split_label: str,
    output_dir: Path | None = None,
) -> tuple[Path, Path]:
    out = default_output_dir(output_dir)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    json_path = out / f"backtest_{split_label}_{stamp}.json"
    csv_path = out / f"backtest_{split_label}_{stamp}.csv"

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "split": split_label,
        "config": config_dict,
        "metrics": asdict(metrics),
        "outcomes": [asdict(o) for o in outcomes],
    }
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "symbol",
                "bar_time",
                "signal_label",
                "final_score",
                "direction",
                "entry_price",
                "watch_only",
                "agent_mode",
                "news_article_count",
                "news_source",
                "news_summary",
                "macro_regime",
                "fundamentals_quality",
                "risk_penalty",
                "explanation",
                "return_1d",
                "return_5d",
                "return_20d",
            ]
        )
        for outcome in outcomes:
            writer.writerow(
                [
                    outcome.symbol,
                    outcome.bar_time,
                    outcome.signal_label,
                    outcome.final_score,
                    outcome.direction,
                    outcome.entry_price,
                    outcome.watch_only,
                    outcome.agent_mode,
                    outcome.news_article_count,
                    outcome.news_source,
                    outcome.news_summary,
                    outcome.macro_regime,
                    outcome.fundamentals_quality,
                    outcome.risk_penalty,
                    outcome.explanation,
                    outcome.returns.get(1),
                    outcome.returns.get(5),
                    outcome.returns.get(20),
                ]
            )

    return json_path, csv_path
