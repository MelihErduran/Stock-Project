from agents.fallback import fallback_fusion_v0
from agents.fusion_result import FusionResult
from agents.base import AgentOutput


def run_fusion_v0(
    technical: AgentOutput,
    *,
    api_key: str | None = None,
    model: str = "gemini-2.5-flash",
) -> FusionResult:
    if not api_key:
        return fallback_fusion_v0(technical)

    try:
        from agents.llm_runner import run_structured_agent

        return run_structured_agent(
            name="fusion_agent",
            instruction_path="fusion_agent.md",
            user_message=technical.model_dump_json(),
            output_schema=FusionResult,
            output_key="fusion_output",
            api_key=api_key,
            model=model,
        )
    except Exception:
        return fallback_fusion_v0(technical)
