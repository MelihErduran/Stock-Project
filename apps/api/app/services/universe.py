from __future__ import annotations

import time
from functools import lru_cache
from pathlib import Path

from app.services.auth import SYMBOL_COMPANY_NAMES, normalize_symbol, validate_symbol

_DATA_DIR = Path(__file__).resolve().parent.parent / "data"
_UNIVERSE_PATH = _DATA_DIR / "universe_symbols.txt"

# Process-level TTL cache for off-universe resolvability checks (symbol -> expires_at).
_RESOLVE_CACHE_TTL_SECONDS = 3600.0
_resolve_cache: dict[str, tuple[bool, float]] = {}


def _load_symbols_file(path: Path) -> list[str]:
    symbols: list[str] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        for part in line.replace(",", " ").split():
            token = part.strip().upper()
            if token:
                symbols.append(token)
    return list(dict.fromkeys(symbols))


@lru_cache(maxsize=1)
def load_universe_symbols() -> tuple[str, ...]:
    if not _UNIVERSE_PATH.is_file():
        raise FileNotFoundError(f"Universe seed missing: {_UNIVERSE_PATH}")
    symbols = _load_symbols_file(_UNIVERSE_PATH)
    if not symbols:
        raise ValueError(f"Universe seed is empty: {_UNIVERSE_PATH}")
    return tuple(symbols)


def universe_symbol_set() -> set[str]:
    return set(load_universe_symbols())


def is_known_symbol(symbol: str) -> bool:
    try:
        normalized = validate_symbol(symbol)
    except ValueError:
        return False
    return normalized in universe_symbol_set()


def require_known_symbol(symbol: str) -> str:
    normalized = validate_symbol(symbol)
    if normalized not in universe_symbol_set():
        raise ValueError(f"Unknown symbol: {normalized}")
    return normalized


def _cached_has_market_data(symbol: str) -> bool:
    now = time.monotonic()
    cached = _resolve_cache.get(symbol)
    if cached is not None:
        ok, expires_at = cached
        if now < expires_at:
            return ok

    from app.services.daily_bar import fetch_latest_daily_bar

    try:
        fetch_latest_daily_bar(symbol)
        ok = True
    except (ValueError, Exception):
        ok = False
    _resolve_cache[symbol] = (ok, now + _RESOLVE_CACHE_TTL_SECONDS)
    return ok


def resolve_symbol(symbol: str) -> str:
    """Accept curated-universe symbols or any US ticker with yfinance bars."""
    normalized = validate_symbol(symbol)
    if normalized in universe_symbol_set():
        return normalized
    if _cached_has_market_data(normalized):
        return normalized
    raise ValueError(f"no market data for {normalized}")


def clear_resolve_cache() -> None:
    """Test helper: reset the process-level resolve cache."""
    _resolve_cache.clear()


def company_name_for_universe_symbol(symbol: str) -> str:
    return SYMBOL_COMPANY_NAMES.get(symbol, symbol)


def search_symbols(query: str, *, limit: int = 20) -> list[dict[str, str]]:
    q = normalize_symbol(query)
    if limit < 1:
        return []
    matches: list[dict[str, str]] = []
    for symbol in load_universe_symbols():
        if not q or symbol.startswith(q):
            matches.append(
                {
                    "symbol": symbol,
                    "company_name": company_name_for_universe_symbol(symbol),
                }
            )
            if len(matches) >= limit:
                break
    return matches
