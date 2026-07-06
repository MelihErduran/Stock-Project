from pydantic import BaseModel, Field


class AgentSource(BaseModel):
    title: str
    url: str | None = None
    published_at: str | None = None


class AgentOutput(BaseModel):
    agent_name: str
    symbol: str
    score: int = Field(ge=-100, le=100)
    confidence: float = Field(ge=0.0, le=1.0)
    summary: str = ""
    positive_factors: list[str] = Field(default_factory=list)
    negative_factors: list[str] = Field(default_factory=list)
    risk_flags: list[str] = Field(default_factory=list)
    sources: list[AgentSource] = Field(default_factory=list)
    needs_human_review: bool = False
