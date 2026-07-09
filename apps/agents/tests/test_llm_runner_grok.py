from agents.base import AgentOutput
from agents.llm_runner import run_structured_agent


def test_run_structured_agent_grok_parses_response(monkeypatch):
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
                                '{"agent_name":"technical_agent","symbol":"NVDA",'
                                '"score":70,"confidence":0.7,"summary":"Test"}'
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

    result = run_structured_agent(
        name="technical_agent",
        instruction_path="technical_agent.md",
        user_message='{"symbol":"NVDA"}',
        output_schema=AgentOutput,
        output_key="technical_output",
        api_key="xai-test-key",
        model="grok-3-mini",
        llm_provider="grok",
    )

    assert result.symbol == "NVDA"
    assert result.score == 70
    assert captured["url"] == "https://api.x.ai/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer xai-test-key"
    assert captured["json"]["model"] == "grok-3-mini"
    assert captured["json"]["response_format"]["type"] == "json_schema"
