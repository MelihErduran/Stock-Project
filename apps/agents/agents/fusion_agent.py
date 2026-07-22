import json
from dataclasses import asdict

from agents.base import AgentOutput
from agents.errors import refuse_or_fallback
from agents.fallback import (
    fallback_fusion_v1,
    fallback_fusion_v2,
    fallback_fusion_v3,
    fallback_fusion_v4,
)
from agents.fusion_result import FusionResult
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
    allow_fallback: bool = True,
) -> FusionResult:
    from agents.fallback import fallback_fusion_v0

    if not api_key:
        return refuse_or_fallback(
            allow_fallback=allow_fallback,
            agent_name="fusion_agent",
            reason="LLM API key not configured",
            fallback=lambda: fallback_fusion_v0(technical),
        )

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
    except Exception as exc:
        return refuse_or_fallback(
            allow_fallback=allow_fallback,
            agent_name="fusion_agent",
            reason=f"LLM call failed: {exc}",
            fallback=lambda: fallback_fusion_v0(technical),
        )


def run_fusion_v1(
    technical: AgentOutput,
    news: AgentOutput,
    *,
    api_key: str | None = None,
    model: str = "gemini-3.5-flash",
    llm_provider: str = "gemini",
    allow_fallback: bool = True,
) -> FusionResult:
    if not api_key:
        return refuse_or_fallback(
            allow_fallback=allow_fallback,
            agent_name="fusion_agent",
            reason="LLM API key not configured",
            fallback=lambda: fallback_fusion_v1(technical, news),
        )

    try:
        from agents.llm_runner import run_structured_agent

        payload = json.dumps(
            {"technical_agent": technical.model_dump(mode="json"), "news_agent": news.model_dump(mode="json")}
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
    except Exception as exc:
        return refuse_or_fallback(
            allow_fallback=allow_fallback,
            agent_name="fusion_agent",
            reason=f"LLM call failed: {exc}",
            fallback=lambda: fallback_fusion_v1(technical, news),
        )


def run_fusion_v2(
    technical: AgentOutput,
    news: AgentOutput,
    macro: MacroAgentOutput,
    *,
    api_key: str | None = None,
    model: str = "gemini-3.5-flash",
    llm_provider: str = "gemini",
    allow_fallback: bool = True,
) -> FusionResult:
    if not api_key:
        return refuse_or_fallback(
            allow_fallback=allow_fallback,
            agent_name="fusion_agent",
            reason="LLM API key not configured",
            fallback=lambda: fallback_fusion_v2(technical, news, macro),
        )

    try:
        from agents.llm_runner import run_structured_agent

        payload = json.dumps(
            {
                "technical_agent": technical.model_dump(mode="json"),
                "news_agent": news.model_dump(mode="json"),
                "macro_agent": macro.model_dump(mode="json"),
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
    except Exception as exc:
        return refuse_or_fallback(
            allow_fallback=allow_fallback,
            agent_name="fusion_agent",
            reason=f"LLM call failed: {exc}",
            fallback=lambda: fallback_fusion_v2(technical, news, macro),
        )


def run_fusion_v3(
    technical: AgentOutput,
    news: AgentOutput,
    macro: MacroAgentOutput,
    fundamentals: FundamentalsAgentOutput,
    *,
    api_key: str | None = None,
    model: str = "gemini-3.5-flash",
    llm_provider: str = "gemini",
    allow_fallback: bool = True,
) -> FusionResult:
    if not api_key:
        return refuse_or_fallback(
            allow_fallback=allow_fallback,
            agent_name="fusion_agent",
            reason="LLM API key not configured",
            fallback=lambda: fallback_fusion_v3(
                technical, news, macro, fundamentals
            ),
        )

    try:
        from agents.llm_runner import run_structured_agent

        payload = json.dumps(
            {
                "technical_agent": technical.model_dump(mode="json"),
                "news_agent": news.model_dump(mode="json"),
                "macro_agent": macro.model_dump(mode="json"),
                "fundamentals_agent": fundamentals.model_dump(mode="json"),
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
    except Exception as exc:
        return refuse_or_fallback(
            allow_fallback=allow_fallback,
            agent_name="fusion_agent",
            reason=f"LLM call failed: {exc}",
            fallback=lambda: fallback_fusion_v3(
                technical, news, macro, fundamentals
            ),
        )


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
    horizon: str | None = None,
    allow_fallback: bool = True,
) -> FusionResult:
    from agents.horizon_explanation import HORIZON_LEADS

    weights = fusion_weights or FusionWeights()
    resolved_horizon = horizon if horizon in HORIZON_LEADS else None

    if not api_key:
        return refuse_or_fallback(
            allow_fallback=allow_fallback,
            agent_name="fusion_agent",
            reason="LLM API key not configured",
            fallback=lambda: fallback_fusion_v4(
                technical,
                news,
                macro,
                fundamentals,
                risk,
                weights=weights,
                horizon=resolved_horizon,
            ),
        )

    try:
        from agents.llm_runner import run_structured_agent

        payload_obj: dict = {
            "technical_agent": technical.model_dump(mode="json"),
            "news_agent": news.model_dump(mode="json"),
            "macro_agent": macro.model_dump(mode="json"),
            "fundamentals_agent": fundamentals.model_dump(mode="json"),
            "risk_agent": risk.model_dump(mode="json"),
            "fusion_weights": asdict(weights),
        }
        if resolved_horizon is not None:
            payload_obj["horizon"] = resolved_horizon
            payload_obj["horizon_focus"] = HORIZON_LEADS[resolved_horizon]

        return run_structured_agent(
            name="fusion_agent",
            instruction_path="fusion_agent_v4.md",
            user_message=json.dumps(payload_obj),
            output_schema=FusionResult,
            output_key="fusion_output",
            api_key=api_key,
            model=model,
            llm_provider=llm_provider,
        )
    except Exception as exc:
        return refuse_or_fallback(
            allow_fallback=allow_fallback,
            agent_name="fusion_agent",
            reason=f"LLM call failed: {exc}",
            fallback=lambda: fallback_fusion_v4(
                technical,
                news,
                macro,
                fundamentals,
                risk,
                weights=weights,
                horizon=resolved_horizon,
            ),
        )
