from agents.fundamentals_output import FundamentalsAgentOutput, FundamentalsMetrics
from agents.macro_output import MacroAgentOutput


def _schema_has_additional_properties(node: object) -> bool:
    if isinstance(node, dict):
        if node.get("additionalProperties") is not None:
            return True
        return any(
            _schema_has_additional_properties(value) for value in node.values()
        )
    if isinstance(node, list):
        return any(_schema_has_additional_properties(item) for item in node)
    return False


def test_fundamentals_output_schema_is_gemini_compatible():
    schema = FundamentalsAgentOutput.model_json_schema()
    assert not _schema_has_additional_properties(schema)


def test_macro_output_schema_is_gemini_compatible():
    schema = MacroAgentOutput.model_json_schema()
    assert not _schema_has_additional_properties(schema)


def test_fundamentals_metrics_round_trip_from_snapshot():
    from agents.fundamentals_fetcher import FundamentalsSnapshot
    from datetime import date

    snapshot = FundamentalsSnapshot(
        symbol="NVDA",
        revenue_growth_pct=78.0,
        eps_growth_pct=82.0,
        operating_margin_pct=62.0,
        as_of_date=date(2026, 5, 1),
    )
    metrics = FundamentalsMetrics.from_snapshot(snapshot)
    restored = FundamentalsMetrics.model_validate(metrics.model_dump(mode="json"))
    assert restored.revenue_growth_pct == 78.0
    assert restored.as_of_date == date(2026, 5, 1)
