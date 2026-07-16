from app.services.attention import (
    compute_attention_score,
    compute_day_over_day,
    format_bias_change,
    has_polarity_flip,
    is_large_price_move,
    new_risk_flags,
    top_drivers_from_agent_json,
)


def test_format_bias_change_and_polarity_flip():
    assert format_bias_change("bullish", "neutral") == "bullish → neutral"
    assert format_bias_change("bullish", "bullish") is None
    assert has_polarity_flip("bullish", "bearish") is True
    assert has_polarity_flip("strong_bullish", "strong_bearish") is True
    assert has_polarity_flip("bullish", "neutral") is False
    assert has_polarity_flip("neutral", "bearish") is False


def test_attention_score_components():
    score = compute_attention_score(
        bias_changes={"1d": "bullish → neutral", "5d": None, "20d": "neutral → bearish"},
        new_flags=["earnings_risk", "event_risk"],
        large_price_move=True,
        polarity_flip=True,
        high_risk_watch_new=True,
    )
    # 3+3 bias moves, 2+2 flags, +1 large move, +5 flip, +5 high_risk
    assert score == 3 + 3 + 2 + 2 + 1 + 5 + 5


def test_large_price_move_threshold():
    assert is_large_price_move(3.0, 0.01) is True  # 0.03 > 0.015
    assert is_large_price_move(1.0, 0.01) is False  # 0.01 <= 0.015
    assert is_large_price_move(None, 0.01) is False


def test_new_risk_flags_and_drivers():
    assert new_risk_flags(["a"], ["a", "b"]) == ["b"]
    pos, neg = top_drivers_from_agent_json(
        technical_json={"score": 80},
        news_json={"score": 10},
        macro_json={"score": -5},
        fundamentals_json={"score": -40},
        risk_json={"score": 0},
    )
    assert pos == "technical"
    assert neg == "fundamentals"


def test_first_day_has_zero_attention_and_initial_summary():
    result = compute_day_over_day(
        current_biases={"1d": "bullish", "5d": "bullish", "20d": "neutral"},
        previous_biases=None,
        current_risk_flags=["macro"],
        previous_risk_flags=None,
        current_drivers=("technical", "fundamentals"),
        previous_drivers=None,
        day_change_pct=2.0,
        realized_vol_30d=0.01,
    )
    assert result.attention_score == 0
    assert result.bias_change_5d is None
    assert result.card_summary == "Initial evaluation; no prior day to compare."


def test_second_day_deltas_and_attention_ordering():
    quiet = compute_day_over_day(
        current_biases={"1d": "bullish", "5d": "bullish", "20d": "bullish"},
        previous_biases={"1d": "bullish", "5d": "bullish", "20d": "bullish"},
        current_risk_flags=[],
        previous_risk_flags=[],
        current_drivers=("technical", None),
        previous_drivers=("technical", None),
        day_change_pct=0.2,
        realized_vol_30d=0.01,
    )
    assert quiet.attention_score == 0
    assert quiet.card_summary == "No significant change since yesterday."

    mover = compute_day_over_day(
        current_biases={"1d": "bearish", "5d": "bearish", "20d": "neutral"},
        previous_biases={"1d": "bullish", "5d": "bullish", "20d": "neutral"},
        current_risk_flags=["high_risk_watch", "liquidity"],
        previous_risk_flags=[],
        current_drivers=("news", "technical"),
        previous_drivers=("technical", "fundamentals"),
        day_change_pct=5.0,
        realized_vol_30d=0.01,
        fusion_5d_json={"invalidation_condition": "Close below support."},
    )
    # 1d+5d moved (+6), polarity flips on both (+5 once), 2 new flags (+4),
    # large move (+1), high_risk newly active (+5)
    assert mover.bias_change_1d == "bullish → bearish"
    assert mover.bias_change_5d == "bullish → bearish"
    assert mover.polarity_flip is True
    assert mover.high_risk_watch_new is True
    assert "high_risk_watch" in mover.new_risk_flags
    assert mover.attention_score >= 5
    assert mover.attention_score > quiet.attention_score
    assert "1d bias bullish → bearish" in mover.card_summary.lower() or "1d bias" in mover.card_summary
    assert mover.what_to_watch
