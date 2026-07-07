from datetime import date
from typing import Literal

from pydantic import Field

from agents.base import AgentOutput

QualityLabel = Literal["strong", "neutral", "weak", "earnings_risk_high"]


class FundamentalsAgentOutput(AgentOutput):
    quality_label: QualityLabel = Field(default="neutral")
    earnings_risk_flag: bool = Field(default=False)
    earnings_date: date | None = None
    metrics: dict = Field(default_factory=dict)
