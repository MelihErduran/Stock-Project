"""Live symbol resolution beyond the curated universe allowlist."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from app.services.universe import clear_resolve_cache, resolve_symbol, require_known_symbol


@pytest.fixture(autouse=True)
def _clear_cache():
    clear_resolve_cache()
    yield
    clear_resolve_cache()


def test_curated_universe_fast_path_skips_yfinance():
    with patch("app.services.daily_bar.fetch_latest_daily_bar") as fetch:
        assert resolve_symbol("AAPL") == "AAPL"
        fetch.assert_not_called()


def test_off_universe_ticker_with_bars_accepted():
    with (
        patch(
            "app.services.universe.universe_symbol_set",
            return_value={"AAPL"},
        ),
        patch(
            "app.services.daily_bar.fetch_latest_daily_bar",
            return_value=object(),
        ) as fetch,
    ):
        assert resolve_symbol("XYZABC") == "XYZABC"
        fetch.assert_called_once()


def test_ticker_with_no_bars_rejected():
    with (
        patch(
            "app.services.universe.universe_symbol_set",
            return_value={"AAPL"},
        ),
        patch(
            "app.services.daily_bar.fetch_latest_daily_bar",
            side_effect=ValueError("no price data"),
        ),
    ):
        with pytest.raises(ValueError, match="no market data for XYZABC"):
            resolve_symbol("XYZABC")


def test_require_known_symbol_still_curated_only():
    with pytest.raises(ValueError, match="Unknown symbol"):
        require_known_symbol("NOTINUNIVERSEZZ")
