"""Unit tests for Stripe plan mapping helpers (no network)."""

from app.services.stripe_billing import plan_from_amount_cents


def test_plan_from_amount_cents():
    assert plan_from_amount_cents(1900) == "personal"
    assert plan_from_amount_cents(3900) == "investor"
    assert plan_from_amount_cents(500) is None
    assert plan_from_amount_cents(None) is None
