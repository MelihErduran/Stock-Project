from dataclasses import dataclass
from datetime import datetime, timezone

from agents.base import AgentOutput
from agents.fusion_agent import run_fusion_v4
from agents.fusion_result import FusionResult
from agents.fusion_weights import BALANCED_HORIZON_WEIGHTS, FusionWeights, Horizon
from agents.fundamentals_agent import run_fundamentals_agent
from agents.fundamentals_fetcher import fetch_fundamentals
from agents.fundamentals_output import FundamentalsAgentOutput
from agents.macro_agent import run_macro_agent
from agents.macro_calendar import get_upcoming_macro_events
from agents.macro_output import MacroAgentOutput
from agents.news_agent import run_news_agent
from agents.news_fetcher import fetch_company_news_with_meta
from agents.risk_agent import run_risk_agent
from agents.risk_output import RiskAgentOutput
from agents.technical_agent import run_technical_agent
from agents.technical_input import TechnicalSignalInput

# Bump when fusion prompts or horizon weight contracts change.
MULTI_HORIZON_PROMPT_VERSION = "fusion_v4_horizons_balanced_2"


@dataclass
class UpstreamPipelineResult:
    technical_input: TechnicalSignalInput
    technical: AgentOutput
    news: AgentOutput
    macro: MacroAgentOutput
    fundamentals: FundamentalsAgentOutput
    risk: RiskAgentOutput
    news_article_count: int = 0
    news_source: str | None = None


@dataclass
class PipelineResult:
    technical_input: TechnicalSignalInput
    technical: AgentOutput
    news: AgentOutput
    macro: MacroAgentOutput
    fundamentals: FundamentalsAgentOutput
    risk: RiskAgentOutput
    fusion: FusionResult
    news_article_count: int = 0
    news_source: str | None = None


@dataclass
class MultiHorizonPipelineResult:
    technical_input: TechnicalSignalInput
    technical: AgentOutput
    news: AgentOutput
    macro: MacroAgentOutput
    fundamentals: FundamentalsAgentOutput
    risk: RiskAgentOutput
    fusion_1d: FusionResult
    fusion_5d: FusionResult
    fusion_20d: FusionResult
    news_article_count: int = 0
    news_source: str | None = None
    prompt_version: str = MULTI_HORIZON_PROMPT_VERSION

    @property
    def fusion(self) -> FusionResult:
        """5d fusion for callers that expect a single primary result."""
        return self.fusion_5d


def run_upstream_pipeline(
    technical_input: TechnicalSignalInput,
    *,
    finnhub_api_key: str = "",
    news_lookback_days: int = 7,
    macro_lookahead_days: int = 14,
    earnings_risk_hours: int = 48,
    api_key: str | None = None,
    model: str = "gemini-3.5-flash",
    llm_provider: str = "gemini",
    allow_fallback: bool = True,
) -> UpstreamPipelineResult:
    agent_kwargs: dict[str, object] = {
        "api_key": api_key,
        "model": model,
        "llm_provider": llm_provider,
        "allow_fallback": allow_fallback,
    }
    bar_time = technical_input.bar_time
    if isinstance(bar_time, datetime) and bar_time.tzinfo is None:
        bar_time = bar_time.replace(tzinfo=timezone.utc)

    technical_output = run_technical_agent(technical_input, **agent_kwargs)

    articles, news_source = fetch_company_news_with_meta(
        technical_input.symbol,
        finnhub_api_key,
        days_back=news_lookback_days,
        reference_time=bar_time,
    )
    news_output = run_news_agent(
        technical_input.symbol,
        articles,
        **agent_kwargs,
    )

    macro_events = get_upcoming_macro_events(
        bar_time,
        days_ahead=macro_lookahead_days,
        finnhub_api_key=finnhub_api_key,
    )
    macro_output = run_macro_agent(
        technical_input.symbol,
        macro_events,
        bar_time,
        **agent_kwargs,
    )

    fundamentals_snapshot = fetch_fundamentals(
        technical_input.symbol,
        bar_time,
        finnhub_api_key=finnhub_api_key,
    )
    fundamentals_output = run_fundamentals_agent(
        technical_input.symbol,
        fundamentals_snapshot,
        bar_time,
        earnings_risk_hours=earnings_risk_hours,
        **agent_kwargs,
    )

    risk_output = run_risk_agent(
        technical_input,
        technical_output,
        news_output,
        macro_output,
        fundamentals_output,
        **agent_kwargs,
    )

    return UpstreamPipelineResult(
        technical_input=technical_input,
        technical=technical_output,
        news=news_output,
        macro=macro_output,
        fundamentals=fundamentals_output,
        risk=risk_output,
        news_article_count=len(articles),
        news_source=news_source,
    )


def fuse_multi_horizon(
    upstream: UpstreamPipelineResult,
    *,
    api_key: str | None = None,
    model: str = "gemini-3.5-flash",
    llm_provider: str = "gemini",
    horizon_weights: dict[Horizon, FusionWeights] | None = None,
    allow_fallback: bool = True,
) -> MultiHorizonPipelineResult:
    """Run three fusion passes over one shared upstream agent result."""
    weights = horizon_weights or BALANCED_HORIZON_WEIGHTS
    agent_kwargs: dict[str, object] = {
        "api_key": api_key,
        "model": model,
        "llm_provider": llm_provider,
        "allow_fallback": allow_fallback,
    }
    from agents.horizon_explanation import apply_horizon_explanations

    fusions: dict[Horizon, FusionResult] = {}
    for horizon in ("1d", "5d", "20d"):
        fusions[horizon] = run_fusion_v4(
            upstream.technical,
            upstream.news,
            upstream.macro,
            upstream.fundamentals,
            upstream.risk,
            fusion_weights=weights[horizon],
            horizon=horizon,
            **agent_kwargs,
        )

    # Always rewrite — LLMs copy one paragraph across horizons; cache can too.
    fusions = apply_horizon_explanations(
        fusions,
        technical=upstream.technical,
        news=upstream.news,
        macro=upstream.macro,
        fundamentals=upstream.fundamentals,
        risk=upstream.risk,
        weights=weights,
    )

    return MultiHorizonPipelineResult(
        technical_input=upstream.technical_input,
        technical=upstream.technical,
        news=upstream.news,
        macro=upstream.macro,
        fundamentals=upstream.fundamentals,
        risk=upstream.risk,
        fusion_1d=fusions["1d"],
        fusion_5d=fusions["5d"],
        fusion_20d=fusions["20d"],
        news_article_count=upstream.news_article_count,
        news_source=upstream.news_source,
    )


def run_multi_horizon_pipeline(
    technical_input: TechnicalSignalInput,
    *,
    finnhub_api_key: str = "",
    news_lookback_days: int = 7,
    macro_lookahead_days: int = 14,
    earnings_risk_hours: int = 48,
    api_key: str | None = None,
    model: str = "gemini-3.5-flash",
    llm_provider: str = "gemini",
    horizon_weights: dict[Horizon, FusionWeights] | None = None,
    allow_fallback: bool = True,
) -> MultiHorizonPipelineResult:
    upstream = run_upstream_pipeline(
        technical_input,
        finnhub_api_key=finnhub_api_key,
        news_lookback_days=news_lookback_days,
        macro_lookahead_days=macro_lookahead_days,
        earnings_risk_hours=earnings_risk_hours,
        api_key=api_key,
        model=model,
        llm_provider=llm_provider,
        allow_fallback=allow_fallback,
    )
    return fuse_multi_horizon(
        upstream,
        api_key=api_key,
        model=model,
        llm_provider=llm_provider,
        horizon_weights=horizon_weights,
        allow_fallback=allow_fallback,
    )


def run_signal_pipeline(
    technical_input: TechnicalSignalInput,
    *,
    finnhub_api_key: str = "",
    news_lookback_days: int = 7,
    macro_lookahead_days: int = 14,
    earnings_risk_hours: int = 48,
    api_key: str | None = None,
    model: str = "gemini-3.5-flash",
    llm_provider: str = "gemini",
    fusion_weights: FusionWeights | None = None,
) -> PipelineResult:
    """v1-compatible single-fusion pipeline (defaults to balanced 5d weights)."""
    upstream = run_upstream_pipeline(
        technical_input,
        finnhub_api_key=finnhub_api_key,
        news_lookback_days=news_lookback_days,
        macro_lookahead_days=macro_lookahead_days,
        earnings_risk_hours=earnings_risk_hours,
        api_key=api_key,
        model=model,
        llm_provider=llm_provider,
    )
    fusion_result = run_fusion_v4(
        upstream.technical,
        upstream.news,
        upstream.macro,
        upstream.fundamentals,
        upstream.risk,
        fusion_weights=fusion_weights,
        horizon="5d",
        api_key=api_key,
        model=model,
        llm_provider=llm_provider,
    )
    return PipelineResult(
        technical_input=upstream.technical_input,
        technical=upstream.technical,
        news=upstream.news,
        macro=upstream.macro,
        fundamentals=upstream.fundamentals,
        risk=upstream.risk,
        fusion=fusion_result,
        news_article_count=upstream.news_article_count,
        news_source=upstream.news_source,
    )
