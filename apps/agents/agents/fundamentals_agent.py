import json
from datetime import datetime

from agents.fallback import fallback_fundamentals_agent
from agents.fundamentals_fetcher import FundamentalsSnapshot
from agents.fundamentals_output import FundamentalsAgentOutput


def run_fundamentals_agent(
    symbol: str,
    snapshot: FundamentalsSnapshot | None,
    bar_time: datetime,
    *,
    api_key: str | None = None,
    model: str = "gemini-3.5-flash",
    earnings_risk_hours: int = 48,
    llm_provider: str = "gemini",
) -> FundamentalsAgentOutput:
    if not api_key or snapshot is None:
        return fallback_fundamentals_agent(
            symbol,
            snapshot,
            bar_time,
            earnings_risk_hours=earnings_risk_hours,
        )

    try:
        from agents.llm_runner import run_structured_agent

        payload = json.dumps(
            {
                "symbol": symbol,
                "bar_time": bar_time.isoformat(),
                "fundamentals": snapshot.model_dump(mode="json"),
            }
        )
        return run_structured_agent(
            name="fundamentals_agent",
            instruction_path="fundamentals_agent.md",
            user_message=payload,
            output_schema=FundamentalsAgentOutput,
            output_key="fundamentals_output",
            api_key=api_key,
            model=model,
            llm_provider=llm_provider,
        )
    except Exception:
        return fallback_fundamentals_agent(
            symbol,
            snapshot,
            bar_time,
            earnings_risk_hours=earnings_risk_hours,
        )
