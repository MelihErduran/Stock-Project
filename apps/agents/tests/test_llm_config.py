from agents.llm_config import (
    live_api_key_name,
    normalize_provider,
    resolve_llm_credentials,
)


def test_normalize_provider():
    assert normalize_provider("grok") == "grok"
    assert normalize_provider("xai") == "grok"
    assert normalize_provider("gemini") == "gemini"


def test_resolve_llm_credentials_grok():
    key, model, provider = resolve_llm_credentials(
        llm_provider="grok",
        gemini_api_key="gemini-key",
        xai_api_key="xai-key",
        xai_model="grok-3-mini",
    )
    assert key == "xai-key"
    assert model == "grok-3-mini"
    assert provider == "grok"


def test_resolve_llm_credentials_gemini():
    key, model, provider = resolve_llm_credentials(
        llm_provider="gemini",
        gemini_api_key="gemini-key",
        gemini_model="gemini-3.5-flash",
        xai_api_key="xai-key",
    )
    assert key == "gemini-key"
    assert model == "gemini-3.5-flash"
    assert provider == "gemini"


def test_live_api_key_name():
    assert live_api_key_name("grok") == "XAI_API_KEY"
    assert live_api_key_name("gemini") == "GEMINI_API_KEY"
