import json

from agents.base import AgentOutput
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
) -> RiskAgentOutput:
    if not api_key:
        return fallback_risk_agent(
            technical_input, technical, news, macro, fundamentals
        )

    try:
        from agents.llm_runner import run_structured_agent

        payload = json.dumps(
            {
                "technical_input": technical_input.model_dump(mode="json"),
                "technical_agent": technical.model_dump(),
                "news_agent": news.model_dump(),
                "macro_agent": macro.model_dump(),
                "fundamentals_agent": fundamentals.model_dump(),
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
    except Exception:
        return fallback_risk_agent(
            technical_input, technical, news, macro, fundamentals
        )
