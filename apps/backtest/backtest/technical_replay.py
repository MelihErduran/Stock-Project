from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

import pandas as pd

from agents.technical_input import TechnicalSignalInput

from backtest.config import PineParams


@dataclass
class ReplayEvent:
    technical_input: TechnicalSignalInput
    entry_price: float


def warmup_calendar_days(pine: PineParams, *, buffer_bars: int = 5) -> int:
    """Calendar days to fetch before the backtest window for indicator warmup."""
    trading_bars = max(
        pine.ema_slow_len,
        pine.rsi_len,
        pine.macd_slow + pine.macd_signal,
        pine.rel_vol_len,
        pine.atr_len,
    ) + buffer_bars
    # Trading weeks → calendar days, plus cushion for weekends/holidays.
    return int(trading_bars * 7 / 5) + 14


def _ema(series: pd.Series, length: int) -> pd.Series:
    return series.ewm(span=length, adjust=False).mean()


def _rsi(close: pd.Series, length: int) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = (-delta).clip(lower=0)
    avg_gain = gain.ewm(alpha=1 / length, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / length, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, pd.NA)
    return 100 - (100 / (1 + rs))


def _atr(high: pd.Series, low: pd.Series, close: pd.Series, length: int) -> pd.Series:
    prev_close = close.shift(1)
    tr = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.rolling(length).mean()


def _crossover(a: pd.Series, b: pd.Series) -> pd.Series:
    return (a.shift(1) <= b.shift(1)) & (a > b)


def _crossunder(a: pd.Series, b: pd.Series) -> pd.Series:
    return (a.shift(1) >= b.shift(1)) & (a < b)


def replay_technical_events(
    symbol: str,
    frame: pd.DataFrame,
    *,
    pine: PineParams,
    timeframe: str = "1D",
) -> list[ReplayEvent]:
    if frame.empty:
        return []

    close = frame["close"]
    open_ = frame["open"]
    high = frame["high"]
    low = frame["low"]
    volume = frame["volume"]

    ema_fast = _ema(close, pine.ema_fast_len)
    ema_slow = _ema(close, pine.ema_slow_len)
    rsi_val = _rsi(close, pine.rsi_len)
    macd_line = _ema(close, pine.macd_fast) - _ema(close, pine.macd_slow)
    signal_line = _ema(macd_line, pine.macd_signal)
    vol_sma = volume.rolling(pine.rel_vol_len).mean()
    rel_vol = volume / vol_sma.replace(0, pd.NA)
    atr_val = _atr(high, low, close, pine.atr_len)
    is_up_bar = close >= open_

    trend_score = pd.Series(0, index=frame.index, dtype=int)
    trend_score.loc[ema_fast > ema_slow] = 1
    trend_score.loc[ema_fast < ema_slow] = -1

    momentum_bull = (rsi_val > 50) & (macd_line > signal_line)
    momentum_bear = (rsi_val < 50) & (macd_line < signal_line)
    momentum_score = pd.Series(0, index=frame.index, dtype=int)
    momentum_score.loc[momentum_bull] = 1
    momentum_score.loc[momentum_bear] = -1

    volume_score = pd.Series(0, index=frame.index, dtype=int)
    vol_spike = rel_vol > pine.rel_vol_threshold
    volume_score.loc[vol_spike & is_up_bar] = 1
    volume_score.loc[vol_spike & ~is_up_bar] = -1

    raw_score = trend_score * 35 + momentum_score * 35 + volume_score * 30
    technical_score = (50 + raw_score).clip(0, 100).astype(int)

    signal_label = pd.Series("neutral", index=frame.index)
    signal_label.loc[technical_score >= pine.bullish_cutoff] = "bullish"
    signal_label.loc[technical_score <= pine.bearish_cutoff] = "bearish"

    ema_buy = _crossover(ema_fast, ema_slow)
    ema_sell = _crossunder(ema_fast, ema_slow)
    rsi_buy = _crossover(rsi_val, pd.Series(30, index=frame.index))
    rsi_sell = _crossunder(rsi_val, pd.Series(70, index=frame.index))
    macd_buy = _crossover(macd_line, signal_line)
    macd_sell = _crossunder(macd_line, signal_line)
    rel_vol_buy = vol_spike & is_up_bar
    rel_vol_sell = vol_spike & ~is_up_bar

    any_signal = (
        ema_buy
        | ema_sell
        | rsi_buy
        | rsi_sell
        | macd_buy
        | macd_sell
        | rel_vol_buy
        | rel_vol_sell
    )

    events: list[ReplayEvent] = []
    for ts, fired in any_signal.items():
        if not fired or pd.isna(technical_score.loc[ts]):
            continue
        bar_time = ts.to_pydatetime().replace(tzinfo=timezone.utc)
        atr = atr_val.loc[ts]
        rel = rel_vol.loc[ts]
        events.append(
            ReplayEvent(
                technical_input=TechnicalSignalInput(
                    symbol=symbol,
                    timeframe=timeframe,
                    signal=str(signal_label.loc[ts]),
                    technical_score=int(technical_score.loc[ts]),
                    trend_score=int(trend_score.loc[ts]),
                    momentum_score=int(momentum_score.loc[ts]),
                    volume_score=int(volume_score.loc[ts]),
                    relative_volume=float(rel) if pd.notna(rel) else 0.0,
                    atr=float(atr) if pd.notna(atr) else None,
                    bar_time=bar_time,
                    source="backtest",
                ),
                entry_price=float(close.loc[ts]),
            )
        )

    return events
