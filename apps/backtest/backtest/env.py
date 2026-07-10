from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from agents.llm_config import (
    LlmProvider,
    live_api_key_name,
    normalize_provider,
    resolve_llm_credentials,
)

AgentMode = Literal["auto", "live", "fallback"]


@dataclass
class BacktestEnv:
    llm_provider: LlmProvider = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash"
    xai_api_key: str = ""
    xai_model: str = "grok-3-mini"
    finnhub_api_key: str = ""
    news_lookback_days: int = 7
    macro_lookahead_days: int = 14
    earnings_risk_hours: int = 48


def _find_api_env_file() -> Path | None:
    candidates = [
        Path.cwd() / "apps" / "api" / ".env",
        Path(__file__).resolve().parents[3] / "api" / ".env",
    ]
    for path in candidates:
        if path.is_file():
            return path
    return None


def _parse_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, _, raw = stripped.partition("=")
        values[key.strip()] = raw.strip().strip("\"'")
    return values


def _normalize_provider(value: str) -> LlmProvider:
    return normalize_provider(value)


def live_llm_api_key(
    *,
    llm_provider: LlmProvider,
    gemini_api_key: str,
    xai_api_key: str,
) -> str:
    key, _, _ = resolve_llm_credentials(
        llm_provider=llm_provider,
        gemini_api_key=gemini_api_key,
        xai_api_key=xai_api_key,
    )
    return key or ""


def live_llm_api_key_name(llm_provider: LlmProvider) -> str:
    return live_api_key_name(llm_provider)


def load_backtest_env() -> BacktestEnv:
    file_values = _parse_env_file(_find_api_env_file() or Path("/dev/null"))

    def get_str(key: str, default: str = "") -> str:
        return os.environ.get(key, file_values.get(key, default)).strip()

    def get_int(key: str, default: int) -> int:
        raw = get_str(key, str(default))
        try:
            return int(raw)
        except ValueError:
            return default

    return BacktestEnv(
        llm_provider=_normalize_provider(get_str("LLM_PROVIDER", "gemini")),
        gemini_api_key=get_str("GEMINI_API_KEY"),
        gemini_model=get_str("GEMINI_MODEL", "gemini-3.5-flash"),
        xai_api_key=get_str("XAI_API_KEY"),
        xai_model=get_str("XAI_MODEL", "grok-3-mini"),
        finnhub_api_key=get_str("FINNHUB_API_KEY"),
        news_lookback_days=get_int("NEWS_LOOKBACK_DAYS", 7),
        macro_lookahead_days=get_int("MACRO_LOOKAHEAD_DAYS", 14),
        earnings_risk_hours=get_int("EARNINGS_RISK_HOURS", 48),
    )


def resolve_agent_mode(
    *,
    agent_mode: AgentMode,
    llm_provider: LlmProvider,
    gemini_api_key: str,
    xai_api_key: str,
) -> Literal["live", "fallback"]:
    live_key = live_llm_api_key(
        llm_provider=llm_provider,
        gemini_api_key=gemini_api_key,
        xai_api_key=xai_api_key,
    )
    if agent_mode == "fallback":
        return "fallback"
    if agent_mode == "live":
        if not live_key:
            print(
                f"ERROR: Live backtest requires {live_llm_api_key_name(llm_provider)} "
                "in apps/api/.env",
                file=sys.stderr,
            )
            sys.exit(1)
        return "live"
    return "live" if live_key else "fallback"


def validate_live_preflight(
    *,
    effective_mode: Literal["live", "fallback"],
    finnhub_api_key: str,
) -> None:
    if effective_mode != "live":
        return
    if not finnhub_api_key:
        print(
            "WARN: FINNHUB_API_KEY missing — news/macro/fundamentals will use "
            "seeds/fallbacks where Finnhub data is unavailable.",
            file=sys.stderr,
        )
