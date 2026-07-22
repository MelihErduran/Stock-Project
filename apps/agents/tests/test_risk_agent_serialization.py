from datetime import date

from agents.base import AgentOutput
from agents.fundamentals_output import FundamentalsAgentOutput, FundamentalsMetrics
from agents.macro_output import MacroAgentOutput
from agents.risk_agent import run_risk_agent
from agents.technical_input import TechnicalSignalInput


def test_run_risk_agent_serializes_fundamentals_dates(monkeypatch):
    captured: dict = {}

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "choices": [
                    {
                        "message": {
                            "content": (
                                '{"agent_name":"risk_agent","symbol":"AAPL",'
                                '"score":-10,"confidence":0.5,"summary":"ok",'
                                '"risk_penalty":20,"risk_note":"caution",'
                                '"no_trade_flag":false,"risk_factors":[],'
                                '"confidence_cap":null}'
                            )
                        }
                    }
                ]
            }

    def fake_post(url, *, headers, json, timeout):
        captured["json"] = json
        return FakeResponse()

    monkeypatch.setattr("agents.llm_runner.httpx.post", fake_post)

    technical_input = TechnicalSignalInput(
        symbol="AAPL",
        timeframe="1D",
        signal="bullish",
        technical_score=40,
        trend_score=1,
        momentum_score=0,
        volume_score=0,
        relative_volume=1.0,
        atr=1.5,
        bar_time="2026-07-20T16:00:00+00:00",
        source="test",
    )
    technical = AgentOutput(
        agent_name="technical_agent",
        symbol="AAPL",
        score=40,
        confidence=0.6,
        summary="ok",
    )
    news = AgentOutput(
        agent_name="news_agent",
        symbol="AAPL",
        score=10,
        confidence=0.5,
        summary="ok",
    )
    macro = MacroAgentOutput(
        agent_name="macro_agent",
        symbol="AAPL",
        score=0,
        confidence=0.5,
        summary="ok",
        regime_label="neutral",
    )
    fundamentals = FundamentalsAgentOutput(
        agent_name="fundamentals_agent",
        symbol="AAPL",
        score=5,
        confidence=0.5,
        summary="ok",
        quality_label="neutral",
        earnings_date=date(2026, 8, 1),
        metrics=FundamentalsMetrics(as_of_date=date(2026, 7, 20)),
    )

    result = run_risk_agent(
        technical_input,
        technical,
        news,
        macro,
        fundamentals,
        api_key="xai-test-key",
        model="grok-3-mini",
        llm_provider="grok",
    )

    assert result.symbol == "AAPL"
    user_payload = captured["json"]["messages"][1]["content"]
    assert "2026-08-01" in user_payload
    assert "2026-07-20" in user_payload
