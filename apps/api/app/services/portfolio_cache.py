from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path

from agents.base import AgentOutput
from agents.fusion_result import FusionResult
from agents.fundamentals_output import FundamentalsAgentOutput
from agents.macro_output import MacroAgentOutput
from agents.pipeline import MULTI_HORIZON_PROMPT_VERSION, MultiHorizonPipelineResult
from agents.risk_output import RiskAgentOutput
from agents.technical_input import TechnicalSignalInput


def portfolio_cache_dir(root: Path | None = None) -> Path:
    if root is None:
        # apps/api/app/services -> repo root
        root = Path(__file__).resolve().parents[4] / ".signal"
    path = root / "portfolio_cache"
    path.mkdir(parents=True, exist_ok=True)
    return path


def portfolio_cache_key(
    *,
    symbol: str,
    evaluation_date: date,
    mode: str,
    provider: str,
    prompt_version: str = MULTI_HORIZON_PROMPT_VERSION,
    model: str = "",
    weight_preset: str = "balanced",
) -> str:
    payload = "|".join(
        [
            symbol.upper(),
            evaluation_date.isoformat(),
            mode,
            provider,
            model,
            prompt_version,
            (weight_preset or "balanced").strip().lower(),
        ]
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def _serialize(result: MultiHorizonPipelineResult) -> dict:
    return {
        "technical_input": result.technical_input.model_dump(mode="json"),
        "technical": result.technical.model_dump(mode="json"),
        "news": result.news.model_dump(mode="json"),
        "macro": result.macro.model_dump(mode="json"),
        "fundamentals": result.fundamentals.model_dump(mode="json"),
        "risk": result.risk.model_dump(mode="json"),
        "fusion_1d": result.fusion_1d.model_dump(mode="json"),
        "fusion_5d": result.fusion_5d.model_dump(mode="json"),
        "fusion_20d": result.fusion_20d.model_dump(mode="json"),
        "news_article_count": result.news_article_count,
        "news_source": result.news_source,
        "prompt_version": result.prompt_version,
    }


def _deserialize(data: dict) -> MultiHorizonPipelineResult:
    return MultiHorizonPipelineResult(
        technical_input=TechnicalSignalInput.model_validate(data["technical_input"]),
        technical=AgentOutput.model_validate(data["technical"]),
        news=AgentOutput.model_validate(data["news"]),
        macro=MacroAgentOutput.model_validate(data["macro"]),
        fundamentals=FundamentalsAgentOutput.model_validate(data["fundamentals"]),
        risk=RiskAgentOutput.model_validate(data["risk"]),
        fusion_1d=FusionResult.model_validate(data["fusion_1d"]),
        fusion_5d=FusionResult.model_validate(data["fusion_5d"]),
        fusion_20d=FusionResult.model_validate(data["fusion_20d"]),
        news_article_count=int(data.get("news_article_count", 0)),
        news_source=data.get("news_source"),
        prompt_version=str(
            data.get("prompt_version", MULTI_HORIZON_PROMPT_VERSION)
        ),
    )


def load_cached_multi_horizon(
    *,
    symbol: str,
    evaluation_date: date,
    mode: str,
    provider: str,
    prompt_version: str = MULTI_HORIZON_PROMPT_VERSION,
    model: str = "",
    weight_preset: str = "balanced",
    root: Path | None = None,
) -> MultiHorizonPipelineResult | None:
    key = portfolio_cache_key(
        symbol=symbol,
        evaluation_date=evaluation_date,
        mode=mode,
        provider=provider,
        prompt_version=prompt_version,
        model=model,
        weight_preset=weight_preset,
    )
    path = portfolio_cache_dir(root) / f"{key}.json"
    if not path.exists():
        return None
    return _deserialize(json.loads(path.read_text(encoding="utf-8")))


def save_cached_multi_horizon(
    *,
    symbol: str,
    evaluation_date: date,
    mode: str,
    provider: str,
    result: MultiHorizonPipelineResult,
    prompt_version: str = MULTI_HORIZON_PROMPT_VERSION,
    model: str = "",
    weight_preset: str = "balanced",
    root: Path | None = None,
) -> None:
    key = portfolio_cache_key(
        symbol=symbol,
        evaluation_date=evaluation_date,
        mode=mode,
        provider=provider,
        prompt_version=prompt_version,
        model=model,
        weight_preset=weight_preset,
    )
    path = portfolio_cache_dir(root) / f"{key}.json"
    path.write_text(json.dumps(_serialize(result), indent=2), encoding="utf-8")


def portfolio_agent_cache_key(
    *,
    metrics: dict,
    bias_summary: list[dict],
    prompt_version: str,
    provider: str,
    model: str = "",
) -> str:
    payload = json.dumps(
        {
            "metrics": metrics,
            "bias_summary": bias_summary,
            "prompt_version": prompt_version,
            "provider": provider,
            "model": model,
        },
        sort_keys=True,
        default=str,
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def load_cached_portfolio_agent(
    *,
    metrics: dict,
    bias_summary: list[dict],
    prompt_version: str,
    provider: str,
    model: str = "",
    root: Path | None = None,
) -> dict | None:
    key = portfolio_agent_cache_key(
        metrics=metrics,
        bias_summary=bias_summary,
        prompt_version=prompt_version,
        provider=provider,
        model=model,
    )
    path = portfolio_cache_dir(root) / f"pa_{key}.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else None


def save_cached_portfolio_agent(
    *,
    metrics: dict,
    bias_summary: list[dict],
    prompt_version: str,
    provider: str,
    output: dict,
    model: str = "",
    root: Path | None = None,
) -> None:
    key = portfolio_agent_cache_key(
        metrics=metrics,
        bias_summary=bias_summary,
        prompt_version=prompt_version,
        provider=provider,
        model=model,
    )
    path = portfolio_cache_dir(root) / f"pa_{key}.json"
    path.write_text(json.dumps(output, indent=2, default=str), encoding="utf-8")
