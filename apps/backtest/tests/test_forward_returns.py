from backtest.forward_returns import directional_return, direction_from_signal_label


def test_direction_from_signal_label():
    assert direction_from_signal_label("strong_bearish") == "short"
    assert direction_from_signal_label("cautious_bullish") == "long"


def test_directional_return_long_and_short():
    assert directional_return("long", 100, 110) == 0.1
    assert directional_return("short", 100, 90) == 0.1
    assert directional_return("long", 100, 90) == -0.1
