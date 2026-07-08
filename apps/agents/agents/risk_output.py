from pydantic import Field

from agents.base import AgentOutput


class RiskAgentOutput(AgentOutput):
    risk_penalty: int = Field(default=0, ge=0, le=100)
    confidence_cap: float | None = None
    no_trade_flag: bool = Field(default=False)
    risk_factors: list[str] = Field(default_factory=list)
    risk_note: str = ""
