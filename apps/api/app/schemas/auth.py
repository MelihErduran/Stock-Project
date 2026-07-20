from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    name: str
    role: str
    plan: str
    onboarding_completed: bool
    created_at: datetime


class SignupRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class OnboardingRequest(BaseModel):
    role: str = Field(pattern=r"^(retail_trader|educator)$")
    plan: str = Field(default="free", pattern=r"^(free|beta|creator)$")
    tickers: list[str] = Field(min_length=1, max_length=10)


class V3OnboardingRequest(BaseModel):
    """Portfolio-first onboarding — no watchlist tickers required."""

    role: str = Field(
        pattern=r"^(retail_trader|long_term_holder|investment_club)$"
    )
    plan: str = Field(
        default="free",
        pattern=r"^(free|personal|investor|beta|creator)$",
    )
