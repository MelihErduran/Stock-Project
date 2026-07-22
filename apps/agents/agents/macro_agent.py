import json
from datetime import datetime

from agents.errors import refuse_or_fallback
from agents.fallback import fallback_macro_agent
from agents.macro_calendar import MacroEvent
from agents.macro_output import MacroAgentOutput


def run_macro_agent(
    symbol: str,
    events: list[MacroEvent],
    bar_time: datetime,
    *,
    api_key: str | None = None,
    model: str = "gemini-3.5-flash",
    llm_provider: str = "gemini",
    allow_fallback: bool = True,
) -> MacroAgentOutput:
    if not api_key:
        return refuse_or_fallback(
            allow_fallback=allow_fallback,
            agent_name="macro_agent",
            reason="LLM API key not configured",
            fallback=lambda: fallback_macro_agent(symbol, events, bar_time),
        )

    try:
        from agents.llm_runner import run_structured_agent

        payload = json.dumps(
            {
                "symbol": symbol,
                "bar_time": bar_time.isoformat(),
                "events": [e.model_dump(mode="json") for e in events],
            }
        )
        return run_structured_agent(
            name="macro_agent",
            instruction_path="macro_agent.md",
            user_message=payload,
            output_schema=MacroAgentOutput,
            output_key="macro_output",
            api_key=api_key,
            model=model,
            llm_provider=llm_provider,
        )
    except Exception as exc:
        return refuse_or_fallback(
            allow_fallback=allow_fallback,
            agent_name="macro_agent",
            reason=f"LLM call failed: {exc}",
            fallback=lambda: fallback_macro_agent(symbol, events, bar_time),
        )
