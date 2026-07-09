from pathlib import Path

import pytest

from backtest.env import (
    _normalize_provider,
    _parse_env_file,
    load_backtest_env,
    live_llm_api_key,
    resolve_agent_mode,
)


def test_parse_env_file_strips_quotes(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        'GEMINI_API_KEY="test-gemini"\n'
        "FINNHUB_API_KEY='test-finnhub'\n"
        "# comment\n"
        "NEWS_LOOKBACK_DAYS=10\n",
        encoding="utf-8",
    )

    values = _parse_env_file(env_file)

    assert values["GEMINI_API_KEY"] == "test-gemini"
    assert values["FINNHUB_API_KEY"] == "test-finnhub"
    assert values["NEWS_LOOKBACK_DAYS"] == "10"


def test_load_backtest_env_merges_file_and_shell(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "LLM_PROVIDER=grok\n"
        "GEMINI_API_KEY=file-gemini\n"
        "XAI_API_KEY=file-xai\n"
        "FINNHUB_API_KEY=file-finnhub\n"
        "GEMINI_MODEL=gemini-test\n"
        "XAI_MODEL=grok-test\n"
        "NEWS_LOOKBACK_DAYS=9\n"
        "MACRO_LOOKAHEAD_DAYS=11\n"
        "EARNINGS_RISK_HOURS=72\n",
        encoding="utf-8",
    )
    monkeypatch.setattr("backtest.env._find_api_env_file", lambda: env_file)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("XAI_API_KEY", "shell-xai")

    env = load_backtest_env()

    assert env.llm_provider == "grok"
    assert env.gemini_api_key == "file-gemini"
    assert env.xai_api_key == "shell-xai"
    assert env.finnhub_api_key == "file-finnhub"
    assert env.gemini_model == "gemini-test"
    assert env.xai_model == "grok-test"
    assert env.news_lookback_days == 9
    assert env.macro_lookahead_days == 11
    assert env.earnings_risk_hours == 72


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("gemini", "gemini"),
        ("grok", "grok"),
        ("xai", "grok"),
        ("GROK", "grok"),
    ],
)
def test_normalize_provider(raw, expected):
    assert _normalize_provider(raw) == expected


def test_live_llm_api_key_selects_provider_key():
    assert (
        live_llm_api_key(
            llm_provider="grok",
            gemini_api_key="gemini",
            xai_api_key="xai",
        )
        == "xai"
    )
    assert (
        live_llm_api_key(
            llm_provider="gemini",
            gemini_api_key="gemini",
            xai_api_key="xai",
        )
        == "gemini"
    )


@pytest.mark.parametrize(
    ("agent_mode", "llm_provider", "gemini_key", "xai_key", "expected"),
    [
        ("auto", "gemini", "key", "", "live"),
        ("auto", "grok", "", "key", "live"),
        ("auto", "grok", "gemini", "", "fallback"),
        ("live", "grok", "", "key", "live"),
        ("fallback", "grok", "", "key", "fallback"),
    ],
)
def test_resolve_agent_mode(
    agent_mode, llm_provider, gemini_key, xai_key, expected
):
    assert (
        resolve_agent_mode(
            agent_mode=agent_mode,
            llm_provider=llm_provider,
            gemini_api_key=gemini_key,
            xai_api_key=xai_key,
        )
        == expected
    )


def test_resolve_agent_mode_live_requires_provider_key(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("sys.argv", ["backtest"])
    with pytest.raises(SystemExit) as exc:
        resolve_agent_mode(
            agent_mode="live",
            llm_provider="grok",
            gemini_api_key="",
            xai_api_key="",
        )
    assert exc.value.code == 1
