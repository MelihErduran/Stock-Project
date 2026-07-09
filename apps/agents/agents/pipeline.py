from dataclasses import dataclass
from datetime import datetime, timezone

from agents.base import AgentOutput
from agents.fusion_agent import run_fusion_v4
from agents.fusion_result import FusionResult
from agents.fusion_weights import FusionWeights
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
    agent_kwargs: dict[str, str | None] = {
        "api_key": api_key,
        "model": model,
        "llm_provider": llm_provider,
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

    fusion_result = run_fusion_v4(
        technical_output,
        news_output,
        macro_output,
        fundamentals_output,
        risk_output,
        fusion_weights=fusion_weights,
        **agent_kwargs,
    )

    return PipelineResult(
        technical_input=technical_input,
        technical=technical_output,
        news=news_output,
        macro=macro_output,
        fundamentals=fundamentals_output,
        risk=risk_output,
        fusion=fusion_result,
        news_article_count=len(articles),
        news_source=news_source,
    )
