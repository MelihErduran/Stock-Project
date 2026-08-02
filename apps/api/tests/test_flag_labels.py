from app.services.flag_labels import flag_label, humanize_flag_text


def test_flag_label_known_ids():
    assert flag_label("concentration_top1") == "Top-1 concentration"
    assert flag_label("concentration_top3") == "Top-3 concentration"
    assert flag_label("sector_Technology") == "Technology sector"
    assert flag_label("macro_fed_sensitive_event_risk") == "Fed-sensitive event risk"
    assert flag_label("earnings_cluster") == "Earnings cluster"


def test_humanize_flag_text_in_prose():
    raw = (
        "Portfolio shows concentration_top1 at 28% (AAPL) with "
        "sector_Technology and macro_fed_sensitive elevated."
    )
    out = humanize_flag_text(raw)
    assert "concentration_top1" not in out
    assert "Top-1 concentration" in out
    assert "Technology sector" in out
    assert "Fed-sensitive exposure" in out
