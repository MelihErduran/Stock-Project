"""GBM-based price simulation for paper trades.

Equity prices are modeled with geometric Brownian motion — the same
random-process assumption that underlies the Black-Scholes framework.
Volatility is proxied from ATR; drift is biased by the signal score.
"""

from __future__ import annotations

import hashlib
import math
from datetime import datetime, timezone
from decimal import Decimal

from app.models.technical_signal import TechnicalSignal

# Demo reference prices aligned with seeded watchlist symbols (Jul 2026 ballpark).
REFERENCE_PRICES: dict[str, Decimal] = {
    "NVDA": Decimal("125.50"),
    "AAPL": Decimal("190.25"),
    "TSLA": Decimal("248.00"),
    "MSFT": Decimal("420.10"),
    "AMZN": Decimal("178.40"),
}

TRADING_DAYS_PER_YEAR = 252
SECONDS_PER_TRADING_YEAR = TRADING_DAYS_PER_YEAR * 24 * 60 * 60
DEFAULT_ANNUAL_VOL = Decimal("0.35")
MIN_ANNUAL_VOL = Decimal("0.12")
MAX_ANNUAL_VOL = Decimal("0.90")
MIN_HOLDING_FRACTION = Decimal("1") / Decimal(str(TRADING_DAYS_PER_YEAR))


def resolve_entry_price(
    symbol: str,
    technical_signal: TechnicalSignal | None,
) -> Decimal | None:
    if technical_signal is not None and technical_signal.price is not None:
        return technical_signal.price

    reference = REFERENCE_PRICES.get(symbol.upper())
    if reference is not None:
        return reference

    if technical_signal is not None and technical_signal.atr is not None:
        # Rough spot proxy when only ATR is available.
        return (technical_signal.atr * Decimal("10")).quantize(Decimal("0.0001"))

    return None


def annualized_volatility(price: Decimal, atr: Decimal | None) -> float:
    if price > 0 and atr is not None and atr > 0:
        daily_vol = float(atr / price)
        annual = daily_vol * math.sqrt(TRADING_DAYS_PER_YEAR)
        return float(
            max(MIN_ANNUAL_VOL, min(MAX_ANNUAL_VOL, Decimal(str(annual))))
        )
    return float(DEFAULT_ANNUAL_VOL)


def drift_from_final_score(final_score: int) -> float:
    # Map score (-100..100) to annualized drift in [-20%, +20%].
    return (final_score / 100.0) * 0.20


def _deterministic_standard_normal(seed: str) -> float:
    digest_a = hashlib.sha256(f"{seed}:a".encode()).digest()
    digest_b = hashlib.sha256(f"{seed}:b".encode()).digest()
    u1 = max(int.from_bytes(digest_a[:8], "big") / (2**64 - 1), 1e-12)
    u2 = int.from_bytes(digest_b[:8], "big") / (2**64 - 1)
    return math.sqrt(-2.0 * math.log(u1)) * math.cos(2.0 * math.pi * u2)


def holding_period_years(entry_time: datetime, exit_time: datetime) -> float:
    if exit_time.tzinfo is None:
        exit_time = exit_time.replace(tzinfo=timezone.utc)
    if entry_time.tzinfo is None:
        entry_time = entry_time.replace(tzinfo=timezone.utc)
    elapsed = max((exit_time - entry_time).total_seconds(), 0.0)
    fraction = elapsed / SECONDS_PER_TRADING_YEAR
    return max(fraction, float(MIN_HOLDING_FRACTION))


def simulate_exit_price_gbm(
    *,
    entry_price: Decimal,
    final_score: int,
    atr: Decimal | None,
    entry_time: datetime,
    exit_time: datetime,
    seed: str,
) -> Decimal:
    spot = float(entry_price)
    if spot <= 0:
        raise ValueError("entry_price must be positive")

    sigma = annualized_volatility(entry_price, atr)
    mu = drift_from_final_score(final_score)
    t_years = holding_period_years(entry_time, exit_time)
    z = _deterministic_standard_normal(seed)

    exponent = (mu - 0.5 * sigma**2) * t_years + sigma * math.sqrt(t_years) * z
    exit_spot = spot * math.exp(exponent)
    return Decimal(str(round(exit_spot, 4)))
