from __future__ import annotations

from datetime import date

import pandas as pd
import yfinance as yf


def fetch_ohlcv(
    symbols: list[str],
    start: date,
    end: date,
) -> dict[str, pd.DataFrame]:
    if not symbols:
        return {}

    start_str = start.isoformat()
    end_str = end.isoformat()
    frames: dict[str, pd.DataFrame] = {}

    for symbol in symbols:
        ticker = yf.Ticker(symbol)
        raw = ticker.history(start=start_str, end=end_str, auto_adjust=True)
        if raw.empty:
            continue
        frame = raw.rename(
            columns={
                "Open": "open",
                "High": "high",
                "Low": "low",
                "Close": "close",
                "Volume": "volume",
            }
        )
        frame.index = pd.to_datetime(frame.index).tz_localize(None)
        frames[symbol.upper()] = frame[["open", "high", "low", "close", "volume"]].copy()

    return frames
