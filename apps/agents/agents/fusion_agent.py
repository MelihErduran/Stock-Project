import json
from dataclasses import asdict

from agents.base import AgentOutput
from agents.fusion_result import FusionResult
from agents.fallback import fallback_fusion_v1, fallback_fusion_v2, fallback_fusion_v3, fallback_fusion_v4
from agents.fusion_weights import FusionWeights
from agents.fundamentals_output import FundamentalsAgentOutput
from agents.macro_output import MacroAgentOutput
from agents.risk_output import RiskAgentOutput


def run_fusion_v0(
    technical: AgentOutput,
    *,
    api_key: str | None = None,
    model: str = "gemini-3.5-flash",
    llm_provider: str = "gemini",
) -> FusionResult:
    if not api_key:
        from agents.fallback import fallback_fusion_v0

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
            llm_provider=llm_provider,
        )
    except Exception:
        from agents.fallback import fallback_fusion_v0

        return fallback_fusion_v0(technical)


def run_fusion_v1(
    technical: AgentOutput,
    news: AgentOutput,
    *,
    api_key: str | None = None,
    model: str = "gemini-3.5-flash",
    llm_provider: str = "gemini",
) -> FusionResult:
    if not api_key:
        return fallback_fusion_v1(technical, news)

    try:
        from agents.llm_runner import run_structured_agent

        payload = json.dumps(
            {"technical_agent": technical.model_dump(), "news_agent": news.model_dump()}
        )
        return run_structured_agent(
            name="fusion_agent",
            instruction_path="fusion_agent_v1.md",
            user_message=payload,
            output_schema=FusionResult,
            output_key="fusion_output",
            api_key=api_key,
            model=model,
            llm_provider=llm_provider,
        )
    except Exception:
        return fallback_fusion_v1(technical, news)


def run_fusion_v2(
    technical: AgentOutput,
    news: AgentOutput,
    macro: MacroAgentOutput,
    *,
    api_key: str | None = None,
    model: str = "gemini-3.5-flash",
    llm_provider: str = "gemini",
) -> FusionResult:
    if not api_key:
        return fallback_fusion_v2(technical, news, macro)

    try:
        from agents.llm_runner import run_structured_agent

        payload = json.dumps(
            {
                "technical_agent": technical.model_dump(),
                "news_agent": news.model_dump(),
                "macro_agent": macro.model_dump(),
            }
        )
        return run_structured_agent(
            name="fusion_agent",
            instruction_path="fusion_agent_v2.md",
            user_message=payload,
            output_schema=FusionResult,
            output_key="fusion_output",
            api_key=api_key,
            model=model,
            llm_provider=llm_provider,
        )
    except Exception:
        return fallback_fusion_v2(technical, news, macro)


def run_fusion_v3(
    technical: AgentOutput,
    news: AgentOutput,
    macro: MacroAgentOutput,
    fundamentals: FundamentalsAgentOutput,
    *,
    api_key: str | None = None,
    model: str = "gemini-3.5-flash",
    llm_provider: str = "gemini",
) -> FusionResult:
    if not api_key:
        return fallback_fusion_v3(technical, news, macro, fundamentals)

    try:
        from agents.llm_runner import run_structured_agent

        payload = json.dumps(
            {
                "technical_agent": technical.model_dump(),
                "news_agent": news.model_dump(),
                "macro_agent": macro.model_dump(),
                "fundamentals_agent": fundamentals.model_dump(),
            }
        )
        return run_structured_agent(
            name="fusion_agent",
            instruction_path="fusion_agent_v3.md",
            user_message=payload,
            output_schema=FusionResult,
            output_key="fusion_output",
            api_key=api_key,
            model=model,
            llm_provider=llm_provider,
        )
    except Exception:
        return fallback_fusion_v3(technical, news, macro, fundamentals)


def run_fusion_v4(
    technical: AgentOutput,
    news: AgentOutput,
    macro: MacroAgentOutput,
    fundamentals: FundamentalsAgentOutput,
    risk: RiskAgentOutput,
    *,
    api_key: str | None = None,
    model: str = "gemini-3.5-flash",
    llm_provider: str = "gemini",
    fusion_weights: FusionWeights | None = None,
) -> FusionResult:
    if not api_key:
        return fallback_fusion_v4(
            technical, news, macro, fundamentals, risk, weights=fusion_weights
        )

    try:
        from agents.llm_runner import run_structured_agent

        payload = json.dumps(
            {
                "technical_agent": technical.model_dump(),
                "news_agent": news.model_dump(),
                "macro_agent": macro.model_dump(),
                "fundamentals_agent": fundamentals.model_dump(),
                "risk_agent": risk.model_dump(),
                "fusion_weights": asdict(fusion_weights or FusionWeights()),
            }
        )
        return run_structured_agent(
            name="fusion_agent",
            instruction_path="fusion_agent_v4.md",
            user_message=payload,
            output_schema=FusionResult,
            output_key="fusion_output",
            api_key=api_key,
            model=model,
            llm_provider=llm_provider,
        )
    except Exception:
        return fallback_fusion_v4(
            technical, news, macro, fundamentals, risk, weights=fusion_weights
        )
