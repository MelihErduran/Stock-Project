from agents.pipeline import PipelineResult, run_signal_pipeline

from agents.llm_config import resolve_llm_credentials

from backtest.config import BacktestConfig
from backtest.env import live_llm_api_key, resolve_agent_mode


def effective_agent_mode(config: BacktestConfig) -> str:
    return resolve_agent_mode(
        agent_mode=config.agent_mode,
        llm_provider=config.llm_provider,
        gemini_api_key=config.gemini_api_key,
        xai_api_key=config.xai_api_key,
    )


def llm_credentials_for_config(
    config: BacktestConfig,
) -> tuple[str | None, str, str]:
    if effective_agent_mode(config) != "live":
        return None, config.gemini_model, config.llm_provider

    api_key, model, provider = resolve_llm_credentials(
        llm_provider=config.llm_provider,
        gemini_api_key=config.gemini_api_key,
        gemini_model=config.gemini_model,
        xai_api_key=config.xai_api_key,
        xai_model=config.xai_model,
    )
    return api_key, model, provider


def live_llm_key_for_config(config: BacktestConfig) -> str:
    return live_llm_api_key(
        llm_provider=config.llm_provider,
        gemini_api_key=config.gemini_api_key,
        xai_api_key=config.xai_api_key,
    )


def run_backtest_pipeline(event, config: BacktestConfig) -> PipelineResult:
    api_key, model, llm_provider = llm_credentials_for_config(config)
    return run_signal_pipeline(
        event.technical_input,
        finnhub_api_key=config.finnhub_api_key,
        news_lookback_days=config.news_lookback_days,
        macro_lookahead_days=config.macro_lookahead_days,
        earnings_risk_hours=config.earnings_risk_hours,
        api_key=api_key,
        model=model,
        llm_provider=llm_provider,
        fusion_weights=config.fusion_weights,
    )
