from datetime import date
from decimal import Decimal

from app.services.portfolio_metrics import (
    PositionMetricInput,
    compute_portfolio_metrics,
)
from app.services.sector_metadata import load_sector_seed


def _pos(
    symbol: str,
    *,
    shares: str,
    cost: str,
    price: str,
    day_change_pct: str | None = "0",
    sector: str = "Technology",
    macro_tag: str = "fed_sensitive",
    earnings_date: date | None = None,
    event_risk_high: bool = False,
) -> PositionMetricInput:
    return PositionMetricInput(
        symbol=symbol,
        shares=Decimal(shares),
        cost_basis_per_share=Decimal(cost),
        current_price=Decimal(price),
        day_change_pct=Decimal(day_change_pct) if day_change_pct is not None else None,
        sector=sector,
        industry=None,
        macro_tag=macro_tag,
        earnings_date=earnings_date,
        event_risk_high=event_risk_high,
    )


def test_sector_seed_covers_common_symbols():
    seed = load_sector_seed()
    assert "AAPL" in seed
    assert seed["AAPL"]["sector"] == "Technology"
    assert seed["XOM"]["macro_tag"] == "commodity"
    assert seed["SPY"]["sector"] == "ETF"


def test_total_value_weights_and_pnl():
    metrics = compute_portfolio_metrics(
        [
            _pos("AAPL", shares="10", cost="100", price="110", day_change_pct="10"),
            _pos("MSFT", shares="5", cost="200", price="200", day_change_pct="0"),
        ],
        snapshot_date=date(2026, 7, 16),
    )
    assert metrics["total_value"] == 2100.0  # 1100 + 1000
    assert metrics["day_pnl"] == 100.0  # 10 shares * ($110 - $100 prev)
    assert metrics["total_unrealized_pnl"] == 100.0  # AAPL only
    assert metrics["positions"][0]["symbol"] == "AAPL"
    assert abs(metrics["positions"][0]["weight_pct"] - (1100 / 2100 * 100)) < 0.01


def test_concentration_top1_and_top3_thresholds():
    # Equal weights: top1=25% exactly → no flag; bump one over 25%
    equal = compute_portfolio_metrics(
        [
            _pos("A", shares="1", cost="100", price="100", sector="Financials", macro_tag="cyclical"),
            _pos("B", shares="1", cost="100", price="100", sector="Financials", macro_tag="cyclical"),
            _pos("C", shares="1", cost="100", price="100", sector="Financials", macro_tag="cyclical"),
            _pos("D", shares="1", cost="100", price="100", sector="Financials", macro_tag="cyclical"),
        ],
        snapshot_date=date(2026, 7, 16),
    )
    assert equal["concentration"]["top1_pct"] == 25.0
    assert "concentration_top1" not in equal["flags"]

    over_top1 = compute_portfolio_metrics(
        [
            _pos("A", shares="26", cost="100", price="100", sector="Financials", macro_tag="cyclical"),
            _pos("B", shares="25", cost="100", price="100", sector="Financials", macro_tag="cyclical"),
            _pos("C", shares="25", cost="100", price="100", sector="Financials", macro_tag="cyclical"),
            _pos("D", shares="24", cost="100", price="100", sector="Financials", macro_tag="cyclical"),
        ],
        snapshot_date=date(2026, 7, 16),
    )
    assert over_top1["concentration"]["top1_pct"] == 26.0
    assert "concentration_top1" in over_top1["flags"]

    # top3 > 60%: 50+10+10 = 70
    over_top3 = compute_portfolio_metrics(
        [
            _pos("A", shares="50", cost="1", price="1", sector="Financials", macro_tag="cyclical"),
            _pos("B", shares="10", cost="1", price="1", sector="Financials", macro_tag="cyclical"),
            _pos("C", shares="10", cost="1", price="1", sector="Financials", macro_tag="cyclical"),
            _pos("D", shares="30", cost="1", price="1", sector="Utilities", macro_tag="defensive"),
        ],
        snapshot_date=date(2026, 7, 16),
    )
    assert over_top3["concentration"]["top3_pct"] == 90.0
    assert "concentration_top3" in over_top3["flags"]


def test_sector_unknown_excluded_from_percentages():
    metrics = compute_portfolio_metrics(
        [
            _pos("AAPL", shares="60", cost="1", price="1", sector="Technology"),
            _pos("ZZZZ", shares="40", cost="1", price="1", sector="Unknown", macro_tag="other"),
        ],
        snapshot_date=date(2026, 7, 16),
    )
    assert metrics["sector_exposure"]["Technology"] == 100.0
    assert "Unknown" not in metrics["sector_exposure"]
    assert metrics["sector_unknown_weight_pct"] == 40.0
    assert metrics["sector_footnote"] is not None
    assert "40.0%" in metrics["sector_footnote"]


def test_sector_overweight_flag_boundary():
    under = compute_portfolio_metrics(
        [
            _pos("AAPL", shares="40", cost="1", price="1", sector="Technology"),
            _pos("JNJ", shares="60", cost="1", price="1", sector="Health Care", macro_tag="defensive"),
        ],
        snapshot_date=date(2026, 7, 16),
    )
    assert under["sector_exposure"]["Technology"] == 40.0
    assert "sector_Technology" not in under["flags"]

    over = compute_portfolio_metrics(
        [
            _pos("AAPL", shares="41", cost="1", price="1", sector="Technology"),
            _pos("JNJ", shares="59", cost="1", price="1", sector="Health Care", macro_tag="defensive"),
        ],
        snapshot_date=date(2026, 7, 16),
    )
    assert over["sector_exposure"]["Technology"] == 41.0
    assert "sector_Technology" in over["flags"]


def test_macro_fed_sensitive_event_risk_flag():
    no_flag = compute_portfolio_metrics(
        [
            _pos("AAPL", shares="51", cost="1", price="1", event_risk_high=False),
            _pos("JNJ", shares="49", cost="1", price="1", sector="Health Care", macro_tag="defensive"),
        ],
        snapshot_date=date(2026, 7, 16),
    )
    assert "macro_fed_sensitive_event_risk" not in no_flag["flags"]

    flagged = compute_portfolio_metrics(
        [
            _pos("AAPL", shares="51", cost="1", price="1", event_risk_high=True),
            _pos("JNJ", shares="49", cost="1", price="1", sector="Health Care", macro_tag="defensive"),
        ],
        snapshot_date=date(2026, 7, 16),
    )
    assert flagged["macro_exposure"]["fed_sensitive"] == 51.0
    assert "macro_fed_sensitive_event_risk" in flagged["flags"]


def test_earnings_cluster_count_and_weight():
    snap = date(2026, 7, 16)
    by_count = compute_portfolio_metrics(
        [
            _pos("A", shares="10", cost="1", price="1", earnings_date=date(2026, 7, 17)),
            _pos("B", shares="10", cost="1", price="1", earnings_date=date(2026, 7, 18)),
            _pos("C", shares="10", cost="1", price="1", earnings_date=date(2026, 7, 20)),
            _pos("D", shares="70", cost="1", price="1", earnings_date=None),
        ],
        snapshot_date=snap,
    )
    assert by_count["earnings_cluster"]["count"] == 3
    assert "earnings_cluster" in by_count["flags"]

    by_weight = compute_portfolio_metrics(
        [
            _pos("A", shares="31", cost="1", price="1", earnings_date=date(2026, 7, 17)),
            _pos("B", shares="69", cost="1", price="1", earnings_date=None),
        ],
        snapshot_date=snap,
    )
    assert by_weight["earnings_cluster"]["weight_pct"] == 31.0
    assert "earnings_cluster" in by_weight["flags"]

    outside_window = compute_portfolio_metrics(
        [
            _pos("A", shares="50", cost="1", price="1", earnings_date=date(2026, 7, 30)),
            _pos("B", shares="50", cost="1", price="1", earnings_date=None),
        ],
        snapshot_date=snap,
    )
    assert outside_window["earnings_cluster"]["count"] == 0
    assert "earnings_cluster" not in outside_window["flags"]


def test_correlation_mega_cap_tech_and_energy():
    mega = compute_portfolio_metrics(
        [
            _pos("NVDA", shares="41", cost="1", price="1"),
            _pos("JNJ", shares="59", cost="1", price="1", sector="Health Care", macro_tag="defensive"),
        ],
        snapshot_date=date(2026, 7, 16),
    )
    assert "correlation_mega_cap_tech" in mega["flags"]

    energy = compute_portfolio_metrics(
        [
            _pos("XOM", shares="41", cost="1", price="1", sector="Energy", macro_tag="commodity"),
            _pos("JNJ", shares="59", cost="1", price="1", sector="Health Care", macro_tag="defensive"),
        ],
        snapshot_date=date(2026, 7, 16),
    )
    assert "sector_Energy" in energy["flags"]
    assert "correlation_energy" in energy["flags"]


def test_herfindahl_single_position():
    metrics = compute_portfolio_metrics(
        [_pos("AAPL", shares="1", cost="100", price="100")],
        snapshot_date=date(2026, 7, 16),
    )
    assert metrics["concentration"]["herfindahl"] == 1.0
    assert metrics["concentration"]["top1_pct"] == 100.0
    assert "concentration_top1" in metrics["flags"]
