from agents.fallback import fallback_technical_agent
from agents.technical_input import TechnicalSignalInput
from agents.base import AgentOutput


def run_technical_agent(
    input_data: TechnicalSignalInput,
    *,
    api_key: str | None = None,
    model: str = "gemini-2.5-flash",
) -> AgentOutput:
    if not api_key:
        return fallback_technical_agent(input_data)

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
        )
    except Exception:
        return fallback_technical_agent(input_data)
