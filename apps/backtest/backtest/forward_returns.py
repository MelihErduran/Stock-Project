from __future__ import annotations

BEARISH_LABELS = {"cautious_bearish", "strong_bearish"}


def direction_from_signal_label(signal_label: str) -> str:
    if signal_label in BEARISH_LABELS:
        return "short"
    return "long"


def directional_return(direction: str, entry: float, exit_price: float) -> float:
    if entry == 0:
        return 0.0
    if direction == "short":
        return (entry - exit_price) / entry
    return (exit_price - entry) / entry


def forward_close(
    prices: list[float],
    entry_index: int,
    horizon: int,
) -> float | None:
    exit_index = entry_index + horizon
    if exit_index >= len(prices):
        return None
    return prices[exit_index]


def index_for_date(dates: list, target) -> int | None:
    for idx, dt in enumerate(dates):
        if dt.date() == target.date():
            return idx
    return None
