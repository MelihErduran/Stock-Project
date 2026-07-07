from typing import Literal

from pydantic import Field

from agents.base import AgentOutput

RegimeLabel = Literal["risk_on", "neutral", "risk_off", "event_risk_high"]


class MacroAgentOutput(AgentOutput):
    regime_label: RegimeLabel = Field(default="neutral")
    upcoming_events: list[dict] = Field(default_factory=list)
