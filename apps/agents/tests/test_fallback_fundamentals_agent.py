from datetime import date, datetime, timezone

from agents.fallback import fallback_fundamentals_agent
from agents.fundamentals_fetcher import FundamentalsSnapshot


def test_no_data_neutral():
    output = fallback_fundamentals_agent(
        "ZZZZ",
        None,
        datetime(2026, 7, 6, 12, 0, tzinfo=timezone.utc),
    )
    assert output.quality_label == "neutral"
    assert output.score == 0
    assert output.needs_human_review is True


def test_earnings_within_48h_risk_high():
    snapshot = FundamentalsSnapshot(
        symbol="NVDA",
        source="seed",
        earnings_date=date(2026, 7, 8),
        revenue_growth_pct=78.0,
        operating_margin_pct=62.0,
        as_of_date=date(2026, 5, 1),
    )
    output = fallback_fundamentals_agent(
        "NVDA",
        snapshot,
        datetime(2026, 7, 6, 12, 0, tzinfo=timezone.utc),
    )
    assert output.quality_label == "earnings_risk_high"
    assert output.earnings_risk_flag is True
    assert output.score == -50
    assert any("Earnings" in flag for flag in output.risk_flags)


def test_strong_fundamentals_positive_score():
    snapshot = FundamentalsSnapshot(
        symbol="NVDA",
        source="seed",
        earnings_date=date(2026, 12, 1),
        revenue_growth_pct=78.0,
        eps_growth_pct=82.0,
        operating_margin_pct=62.0,
        debt_to_equity=0.18,
        as_of_date=date(2026, 5, 1),
    )
    output = fallback_fundamentals_agent(
        "NVDA",
        snapshot,
        datetime(2026, 7, 6, 12, 0, tzinfo=timezone.utc),
    )
    assert output.quality_label == "strong"
    assert output.score > 0


def test_weak_fundamentals_negative_score():
    snapshot = FundamentalsSnapshot(
        symbol="TSLA",
        source="seed",
        earnings_date=date(2026, 12, 1),
        revenue_growth_pct=-2.0,
        eps_growth_pct=-15.0,
        operating_margin_pct=8.0,
        as_of_date=date(2026, 5, 1),
    )
    output = fallback_fundamentals_agent(
        "TSLA",
        snapshot,
        datetime(2026, 7, 6, 12, 0, tzinfo=timezone.utc),
    )
    assert output.quality_label == "weak"
    assert output.score < 0
