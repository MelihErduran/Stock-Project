from __future__ import annotations

from typing import Literal

LlmProvider = Literal["gemini", "grok"]


def normalize_provider(value: str) -> LlmProvider:
    normalized = value.strip().lower()
    if normalized in {"grok", "xai"}:
        return "grok"
    return "gemini"


def live_api_key_name(llm_provider: LlmProvider) -> str:
    return "XAI_API_KEY" if llm_provider == "grok" else "GEMINI_API_KEY"


def resolve_llm_credentials(
    *,
    llm_provider: str,
    gemini_api_key: str = "",
    gemini_model: str = "gemini-3.5-flash",
    xai_api_key: str = "",
    xai_model: str = "grok-3-mini",
) -> tuple[str | None, str, LlmProvider]:
    """Return (api_key, model, provider) for the configured LLM provider."""
    provider = normalize_provider(llm_provider)
    if provider == "grok":
        api_key = xai_api_key.strip() or None
        model = xai_model.strip() or "grok-3-mini"
    else:
        api_key = gemini_api_key.strip() or None
        model = gemini_model.strip() or "gemini-3.5-flash"
    return api_key, model, provider
