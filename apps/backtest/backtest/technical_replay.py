from __future__ import annotations

from dataclasses import dataclass
from datetime import timezone

import pandas as pd

from agents.technical_input import TechnicalSignalInput

from backtest.config import PineParams


@dataclass
class ReplayEvent:
    technical_input: TechnicalSignalInput
    entry_price: float


@dataclass
class LatestDailyBar:
    technical_input: TechnicalSignalInput
    current_price: float
    previous_close: float | None
    day_change_pct: float | None
    realized_vol_30d: float | None = None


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


def _indicator_frame(frame: pd.DataFrame, pine: PineParams) -> dict[str, pd.Series]:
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

    return {
        "close": close,
        "ema_fast": ema_fast,
        "ema_slow": ema_slow,
        "rsi_val": rsi_val,
        "macd_line": macd_line,
        "signal_line": signal_line,
        "rel_vol": rel_vol,
        "atr_val": atr_val,
        "is_up_bar": is_up_bar,
        "vol_spike": vol_spike,
        "trend_score": trend_score,
        "momentum_score": momentum_score,
        "volume_score": volume_score,
        "technical_score": technical_score,
        "signal_label": signal_label,
    }


def build_latest_daily_bar(
    symbol: str,
    frame: pd.DataFrame,
    *,
    pine: PineParams | None = None,
    timeframe: str = "1D",
    source: str = "yfinance",
) -> LatestDailyBar:
    """Build TechnicalSignalInput from the latest completed daily bar.

    Prototype-grade: callers typically feed yfinance OHLCV. Raises ValueError when
    price history is missing or indicators cannot be computed yet.
    """
    if frame.empty:
        raise ValueError("no price data")

    pine = pine or PineParams()
    indicators = _indicator_frame(frame, pine)
    ts = frame.index[-1]
    if pd.isna(indicators["technical_score"].loc[ts]):
        raise ValueError("insufficient history")

    bar_time = ts.to_pydatetime()
    if bar_time.tzinfo is None:
        bar_time = bar_time.replace(tzinfo=timezone.utc)

    atr = indicators["atr_val"].loc[ts]
    rel = indicators["rel_vol"].loc[ts]
    current_price = float(indicators["close"].loc[ts])
    previous_close: float | None = None
    day_change_pct: float | None = None
    if len(frame) >= 2:
        previous_close = float(indicators["close"].iloc[-2])
        if previous_close != 0:
            day_change_pct = ((current_price - previous_close) / previous_close) * 100.0

    realized_vol_30d: float | None = None
    returns = indicators["close"].pct_change().dropna()
    window = returns.tail(30)
    if len(window) >= 5:
        std = float(window.std())
        if pd.notna(std):
            realized_vol_30d = std

    return LatestDailyBar(
        technical_input=TechnicalSignalInput(
            symbol=symbol.upper(),
            timeframe=timeframe,
            signal=str(indicators["signal_label"].loc[ts]),
            technical_score=int(indicators["technical_score"].loc[ts]),
            trend_score=int(indicators["trend_score"].loc[ts]),
            momentum_score=int(indicators["momentum_score"].loc[ts]),
            volume_score=int(indicators["volume_score"].loc[ts]),
            relative_volume=float(rel) if pd.notna(rel) else 0.0,
            atr=float(atr) if pd.notna(atr) else None,
            bar_time=bar_time,
            source=source,
        ),
        current_price=current_price,
        previous_close=previous_close,
        day_change_pct=day_change_pct,
        realized_vol_30d=realized_vol_30d,
    )


def replay_technical_events(
    symbol: str,
    frame: pd.DataFrame,
    *,
    pine: PineParams,
    timeframe: str = "1D",
) -> list[ReplayEvent]:
    if frame.empty:
        return []

    indicators = _indicator_frame(frame, pine)
    close = indicators["close"]
    ema_fast = indicators["ema_fast"]
    ema_slow = indicators["ema_slow"]
    rsi_val = indicators["rsi_val"]
    macd_line = indicators["macd_line"]
    signal_line = indicators["signal_line"]
    rel_vol = indicators["rel_vol"]
    atr_val = indicators["atr_val"]
    is_up_bar = indicators["is_up_bar"]
    vol_spike = indicators["vol_spike"]
    trend_score = indicators["trend_score"]
    momentum_score = indicators["momentum_score"]
    volume_score = indicators["volume_score"]
    technical_score = indicators["technical_score"]
    signal_label = indicators["signal_label"]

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
