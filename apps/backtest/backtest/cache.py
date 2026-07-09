from __future__ import annotations

import hashlib
import json
from pathlib import Path

from agents.base import AgentOutput
from agents.fusion_result import FusionResult
from agents.fundamentals_output import FundamentalsAgentOutput
from agents.macro_output import MacroAgentOutput
from agents.pipeline import PipelineResult
from agents.risk_output import RiskAgentOutput
from agents.technical_input import TechnicalSignalInput

from backtest.config import BacktestConfig
from backtest.report import default_output_dir


def cache_dir(root: Path | None = None) -> Path:
    path = default_output_dir(root) / "cache"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _cache_key(
    *,
    symbol: str,
    bar_time: str,
    config: BacktestConfig,
    effective_mode: str,
) -> str:
    finnhub_present = "1" if config.finnhub_api_key else "0"
    llm_model = config.xai_model if config.llm_provider == "grok" else config.gemini_model
    payload = "|".join(
        [
            symbol.upper(),
            bar_time,
            effective_mode,
            config.llm_provider,
            llm_model,
            finnhub_present,
            str(config.news_lookback_days),
            str(config.macro_lookahead_days),
            str(config.earnings_risk_hours),
        ]
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def _serialize_pipeline(result: PipelineResult) -> dict:
    return {
        "technical_input": result.technical_input.model_dump(mode="json"),
        "technical": result.technical.model_dump(mode="json"),
        "news": result.news.model_dump(mode="json"),
        "macro": result.macro.model_dump(mode="json"),
        "fundamentals": result.fundamentals.model_dump(mode="json"),
        "risk": result.risk.model_dump(mode="json"),
        "fusion": result.fusion.model_dump(mode="json"),
        "news_article_count": result.news_article_count,
        "news_source": result.news_source,
    }


def _deserialize_pipeline(data: dict) -> PipelineResult:
    return PipelineResult(
        technical_input=TechnicalSignalInput.model_validate(data["technical_input"]),
        technical=AgentOutput.model_validate(data["technical"]),
        news=AgentOutput.model_validate(data["news"]),
        macro=MacroAgentOutput.model_validate(data["macro"]),
        fundamentals=FundamentalsAgentOutput.model_validate(data["fundamentals"]),
        risk=RiskAgentOutput.model_validate(data["risk"]),
        fusion=FusionResult.model_validate(data["fusion"]),
        news_article_count=int(data.get("news_article_count", 0)),
        news_source=data.get("news_source"),
    )


def load_cached_pipeline(
    *,
    symbol: str,
    bar_time: str,
    config: BacktestConfig,
    effective_mode: str,
    root: Path | None = None,
) -> PipelineResult | None:
    key = _cache_key(
        symbol=symbol,
        bar_time=bar_time,
        config=config,
        effective_mode=effective_mode,
    )
    path = cache_dir(root) / f"{key}.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return _deserialize_pipeline(data)


def save_cached_pipeline(
    *,
    symbol: str,
    bar_time: str,
    config: BacktestConfig,
    effective_mode: str,
    result: PipelineResult,
    root: Path | None = None,
) -> None:
    key = _cache_key(
        symbol=symbol,
        bar_time=bar_time,
        config=config,
        effective_mode=effective_mode,
    )
    path = cache_dir(root) / f"{key}.json"
    path.write_text(
        json.dumps(_serialize_pipeline(result), indent=2),
        encoding="utf-8",
    )
