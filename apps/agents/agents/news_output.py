from typing import Literal

from pydantic import Field

from agents.base import AgentOutput

CatalystType = Literal[
    "earnings",
    "product_launch",
    "regulatory",
    "lawsuit",
    "management_change",
    "analyst_rating",
    "macro_sensitive",
    "merger_acquisition",
    "none",
]


class NewsAgentOutput(AgentOutput):
    catalyst: CatalystType = Field(default="none")
