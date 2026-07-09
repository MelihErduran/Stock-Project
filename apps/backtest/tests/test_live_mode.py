from backtest.config import BacktestConfig
from backtest.pipeline import effective_agent_mode, llm_credentials_for_config


def test_effective_agent_mode_auto_live_with_grok_key():
    config = BacktestConfig(
        llm_provider="grok",
        xai_api_key="test-key",
        gemini_api_key="",
    )
    assert effective_agent_mode(config) == "live"


def test_effective_agent_mode_auto_fallback_without_provider_key():
    config = BacktestConfig(
        llm_provider="grok",
        xai_api_key="",
        gemini_api_key="test-gemini",
    )
    assert effective_agent_mode(config) == "fallback"


def test_llm_credentials_for_grok_live_config():
    config = BacktestConfig(
        agent_mode="auto",
        llm_provider="grok",
        xai_api_key="test-key",
        xai_model="grok-3-mini",
    )
    api_key, model, provider = llm_credentials_for_config(config)
    assert api_key == "test-key"
    assert model == "grok-3-mini"
    assert provider == "grok"


def test_llm_credentials_for_gemini_live_config():
    config = BacktestConfig(
        agent_mode="auto",
        llm_provider="gemini",
        gemini_api_key="test-key",
        gemini_model="gemini-3.5-flash",
    )
    api_key, model, provider = llm_credentials_for_config(config)
    assert api_key == "test-key"
    assert model == "gemini-3.5-flash"
    assert provider == "gemini"


def test_llm_credentials_for_fallback_config():
    config = BacktestConfig(agent_mode="fallback", xai_api_key="test-key")
    api_key, model, provider = llm_credentials_for_config(config)
    assert api_key is None
    assert provider == "gemini"
