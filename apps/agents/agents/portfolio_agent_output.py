from typing import Literal

from pydantic import BaseModel, Field

from agents.base import AgentSource

PortfolioVerdict = Literal["steady", "mixed", "attention_needed"]


class PortfolioAgentSections(BaseModel):
    concentration_note: str = ""
    sector_note: str = ""
    macro_note: str = ""
    earnings_cluster_note: str = ""
    cross_position_themes: list[str] = Field(default_factory=list)


class PortfolioAgentOutput(BaseModel):
    agent_name: str = "portfolio_agent"
    headline: str = ""
    verdict: PortfolioVerdict = "steady"
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    sections: PortfolioAgentSections = Field(default_factory=PortfolioAgentSections)
    risk_flags: list[str] = Field(default_factory=list)
    sources: list[AgentSource] = Field(default_factory=list)
    compliance_note: str = (
        "Research context only. Not investment advice. No buy, sell, or hold recommendations."
    )
