from __future__ import annotations

from pathlib import Path

_DATA_DIR = Path(__file__).resolve().parent.parent / "data"
_UNIVERSES: dict[str, Path] = {
    "top100": _DATA_DIR / "top100.txt",
}


def load_symbols_file(path: str | Path) -> list[str]:
    symbols: list[str] = []
    for raw_line in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        for part in line.replace(",", " ").split():
            token = part.strip().upper()
            if token:
                symbols.append(token)
    return list(dict.fromkeys(symbols))


def load_universe(name: str) -> list[str]:
    key = name.strip().lower()
    path = _UNIVERSES.get(key)
    if path is None:
        known = ", ".join(sorted(_UNIVERSES))
        raise ValueError(f"Unknown universe {name!r} (known: {known})")
    if not path.is_file():
        raise FileNotFoundError(f"Universe file missing for {name!r}: {path}")
    symbols = load_symbols_file(path)
    if not symbols:
        raise ValueError(f"Universe {name!r} is empty: {path}")
    return symbols


def resolve_symbols(
    *,
    symbols: str,
    symbols_file: str | None,
    universe: str | None,
) -> list[str]:
    if symbols_file and universe:
        raise ValueError("Use only one of --symbols-file or --universe")

    if universe:
        return load_universe(universe)

    if symbols_file:
        return load_symbols_file(symbols_file)

    parsed = [s.strip().upper() for s in symbols.split(",") if s.strip()]
    if not parsed:
        raise ValueError("No symbols provided")
    return list(dict.fromkeys(parsed))
