from typing import Literal

from pydantic import Field

from agents.base import AgentOutput
from agents.macro_calendar import MacroEvent

RegimeLabel = Literal["risk_on", "neutral", "risk_off", "event_risk_high"]


class MacroAgentOutput(AgentOutput):
    regime_label: RegimeLabel = Field(default="neutral")
    upcoming_events: list[MacroEvent] = Field(default_factory=list)
