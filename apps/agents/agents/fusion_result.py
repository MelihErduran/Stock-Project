from pydantic import BaseModel, Field


class FusionResult(BaseModel):
    final_score: int = Field(ge=-100, le=100)
    signal_label: str
    confidence: float = Field(ge=0.0, le=1.0)
    explanation: str
    risk_level: str
    invalidation_condition: str
    recommended_mode: str = "paper_trade_only"
