from dataclasses import dataclass


@dataclass(frozen=True)
class FusionWeights:
    technical: float = 0.30
    news: float = 0.20
    macro: float = 0.15
    fundamentals: float = 0.15
    risk_penalty: float = 0.20
