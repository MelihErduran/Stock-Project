import json

from agents.base import AgentOutput
from agents.errors import refuse_or_fallback
from agents.fallback import fallback_risk_agent
from agents.fundamentals_output import FundamentalsAgentOutput
from agents.macro_output import MacroAgentOutput
from agents.risk_output import RiskAgentOutput
from agents.technical_input import TechnicalSignalInput


def run_risk_agent(
    technical_input: TechnicalSignalInput,
    technical: AgentOutput,
    news: AgentOutput,
    macro: MacroAgentOutput,
    fundamentals: FundamentalsAgentOutput,
    *,
    api_key: str | None = None,
    model: str = "gemini-3.5-flash",
    llm_provider: str = "gemini",
    allow_fallback: bool = True,
) -> RiskAgentOutput:
    if not api_key:
        return refuse_or_fallback(
            allow_fallback=allow_fallback,
            agent_name="risk_agent",
            reason="LLM API key not configured",
            fallback=lambda: fallback_risk_agent(
                technical_input, technical, news, macro, fundamentals
            ),
        )

    try:
        from agents.llm_runner import run_structured_agent

        payload = json.dumps(
            {
                "technical_input": technical_input.model_dump(mode="json"),
                "technical_agent": technical.model_dump(mode="json"),
                "news_agent": news.model_dump(mode="json"),
                "macro_agent": macro.model_dump(mode="json"),
                "fundamentals_agent": fundamentals.model_dump(mode="json"),
            }
        )
        return run_structured_agent(
            name="risk_agent",
            instruction_path="risk_agent.md",
            user_message=payload,
            output_schema=RiskAgentOutput,
            output_key="risk_output",
            api_key=api_key,
            model=model,
            llm_provider=llm_provider,
        )
    except Exception as exc:
        return refuse_or_fallback(
            allow_fallback=allow_fallback,
            agent_name="risk_agent",
            reason=f"LLM call failed: {exc}",
            fallback=lambda: fallback_risk_agent(
                technical_input, technical, news, macro, fundamentals
            ),
        )
