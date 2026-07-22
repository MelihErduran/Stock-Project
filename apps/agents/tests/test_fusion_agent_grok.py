from agents.base import AgentOutput
from agents.fusion_agent import run_fusion_v4
from agents.fusion_weights import FusionWeights
from agents.fundamentals_output import FundamentalsAgentOutput
from agents.macro_output import MacroAgentOutput
from agents.risk_output import RiskAgentOutput


def _agent_output(**kwargs) -> AgentOutput:
    defaults = {
        "agent_name": "technical_agent",
        "symbol": "NVDA",
        "score": 50,
        "confidence": 0.7,
        "summary": "Test summary",
    }
    defaults.update(kwargs)
    return AgentOutput(**defaults)


def test_run_fusion_v4_grok_uses_provider_and_weights(monkeypatch):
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
                                '{"final_score":10,"signal_label":"neutral",'
                                '"confidence":0.5,"explanation":"Test",'
                                '"risk_level":"low","invalidation_condition":"N/A",'
                                '"recommended_mode":"paper_trade_only"}'
                            )
                        }
                    }
                ]
            }

    def fake_post(url, *, headers, json, timeout):
        captured["url"] = url
        captured["headers"] = headers
        captured["json"] = json
        captured["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr("agents.llm_runner.httpx.post", fake_post)

    weights = FusionWeights(
        technical=0.40,
        news=0.10,
        macro=0.20,
        fundamentals=0.20,
        risk_penalty=0.10,
    )
    result = run_fusion_v4(
        _agent_output(agent_name="technical_agent"),
        _agent_output(agent_name="news_agent"),
        MacroAgentOutput(
            agent_name="macro_agent",
            symbol="NVDA",
            score=0,
            confidence=0.5,
            summary="Macro ok",
            regime_label="neutral",
        ),
        FundamentalsAgentOutput(
            agent_name="fundamentals_agent",
            symbol="NVDA",
            score=0,
            confidence=0.5,
            summary="Fundamentals ok",
            quality_label="strong",
        ),
        RiskAgentOutput(
            agent_name="risk_agent",
            symbol="NVDA",
            score=-5,
            confidence=0.5,
            summary="Risk ok",
            risk_penalty=5,
            risk_note="Low risk",
        ),
        api_key="xai-test-key",
        model="grok-3-mini",
        llm_provider="grok",
        fusion_weights=weights,
        horizon="1d",
    )

    assert result.final_score == 10
    assert captured["url"] == "https://api.x.ai/v1/chat/completions"
    assert captured["json"]["model"] == "grok-3-mini"
    user_payload = captured["json"]["messages"][1]["content"]
    assert '"fusion_weights"' in user_payload
    assert '"horizon": "1d"' in user_payload or '"horizon":"1d"' in user_payload
    assert "1-day read" in user_payload
    assert '"technical": 0.4' in user_payload or '"technical":0.4' in user_payload
