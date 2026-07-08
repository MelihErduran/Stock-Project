from datetime import datetime, timezone
from decimal import Decimal

from app.services.price_model import (
    REFERENCE_PRICES,
    resolve_entry_price,
    simulate_exit_price_gbm,
)


def test_resolve_entry_price_uses_webhook_price():
    class FakeTechnical:
        price = Decimal("130.25")
        atr = Decimal("5.0")

    assert resolve_entry_price("NVDA", FakeTechnical()) == Decimal("130.25")


def test_resolve_entry_price_falls_back_to_reference():
    assert resolve_entry_price("NVDA", None) == REFERENCE_PRICES["NVDA"]


def test_simulate_exit_price_gbm_is_deterministic():
    entry_time = datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc)
    exit_time = datetime(2026, 7, 13, 12, 0, tzinfo=timezone.utc)
    kwargs = dict(
        entry_price=Decimal("100"),
        final_score=55,
        atr=Decimal("3"),
        entry_time=entry_time,
        exit_time=exit_time,
        seed="trade-123",
    )
    first = simulate_exit_price_gbm(**kwargs)
    second = simulate_exit_price_gbm(**kwargs)
    assert first == second
    assert first > 0


def test_simulate_exit_price_gbm_bullish_tends_higher_than_bearish():
    entry_time = datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc)
    exit_time = datetime(2026, 7, 20, 12, 0, tzinfo=timezone.utc)
    base = dict(
        entry_price=Decimal("100"),
        atr=Decimal("2"),
        entry_time=entry_time,
        exit_time=exit_time,
        seed="same-seed",
    )
    bullish = simulate_exit_price_gbm(**base, final_score=80)
    bearish = simulate_exit_price_gbm(**base, final_score=-80)
    assert bullish > bearish
