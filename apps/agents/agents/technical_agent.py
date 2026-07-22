from agents.errors import refuse_or_fallback
from agents.fallback import fallback_technical_agent
from agents.technical_input import TechnicalSignalInput
from agents.base import AgentOutput


def run_technical_agent(
    input_data: TechnicalSignalInput,
    *,
    api_key: str | None = None,
    model: str = "gemini-3.5-flash",
    llm_provider: str = "gemini",
    allow_fallback: bool = True,
) -> AgentOutput:
    if not api_key:
        return refuse_or_fallback(
            allow_fallback=allow_fallback,
            agent_name="technical_agent",
            reason="LLM API key not configured",
            fallback=lambda: fallback_technical_agent(input_data),
        )

    try:
        from agents.llm_runner import run_structured_agent

        return run_structured_agent(
            name="technical_agent",
            instruction_path="technical_agent.md",
            user_message=input_data.to_prompt_json(),
            output_schema=AgentOutput,
            output_key="technical_output",
            api_key=api_key,
            model=model,
            llm_provider=llm_provider,
        )
    except Exception as exc:
        return refuse_or_fallback(
            allow_fallback=allow_fallback,
            agent_name="technical_agent",
            reason=f"LLM call failed: {exc}",
            fallback=lambda: fallback_technical_agent(input_data),
        )
