from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
from backtest.config import PineParams
from backtest.price_fetcher import fetch_ohlcv
from backtest.technical_replay import LatestDailyBar, build_latest_daily_bar, warmup_calendar_days


def fetch_latest_daily_bar(
    symbol: str,
    *,
    as_of: date | None = None,
    pine: PineParams | None = None,
) -> LatestDailyBar:
    """Fetch yfinance daily bars and build the latest completed-bar technical input.

    MVP note: yfinance is a prototype-grade market data source.
    """
    pine = pine or PineParams()
    end = as_of or date.today()
    # yfinance end is exclusive; add one day so today's completed bar can appear.
    fetch_end = end + timedelta(days=1)
    start = fetch_end - timedelta(days=warmup_calendar_days(pine) + 30)
    frames = fetch_ohlcv([symbol], start=start, end=fetch_end)
    frame = frames.get(symbol.upper())
    if frame is None or frame.empty:
        raise ValueError("no price data")
    cutoff = pd.Timestamp(end)
    index = pd.DatetimeIndex(frame.index).tz_localize(None)
    frame = frame.loc[index <= cutoff]
    if frame.empty:
        raise ValueError("no price data")
    return build_latest_daily_bar(symbol, frame, pine=pine)
