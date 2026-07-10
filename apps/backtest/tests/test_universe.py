from pathlib import Path

import pytest

from backtest.universe import load_symbols_file, load_universe, resolve_symbols


def test_load_symbols_file_skips_comments_and_blanks(tmp_path: Path) -> None:
    path = tmp_path / "symbols.txt"
    path.write_text("# header\nNVDA, AAPL\n\nMSFT\n")
    assert load_symbols_file(path) == ["NVDA", "AAPL", "MSFT"]


def test_load_universe_top100() -> None:
    symbols = load_universe("top100")
    assert len(symbols) == 100
    assert symbols[0] == "NVDA"
    assert "AAPL" in symbols


def test_resolve_symbols_prefers_universe() -> None:
    symbols = resolve_symbols(symbols="ZZZZ", symbols_file=None, universe="top100")
    assert len(symbols) == 100
    assert "ZZZZ" not in symbols


def test_resolve_symbols_rejects_both_file_and_universe() -> None:
    with pytest.raises(ValueError, match="only one"):
        resolve_symbols(
            symbols="NVDA",
            symbols_file="foo.txt",
            universe="top100",
        )
