"""Pydantic request and response contracts."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

Role = Literal["student", "counselor", "admin"]
RiskLevel = Literal["Low", "Moderate", "High"]


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=160)
    role: Role = "student"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class LegacyCheckInRequest(BaseModel):
    mood: int = Field(ge=1, le=5)
    stress: int = Field(ge=0, le=3)
    sleep: int = Field(ge=0, le=3)
    connection: int = Field(ge=0, le=3)
    habits: int = Field(ge=0, le=4)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: Role


class RefreshResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: Role


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class ConsentResponse(BaseModel):
    consent_given: bool


class SurveyRequest(BaseModel):
    phq9_total: int = Field(ge=0, le=27)
    gad7_total: int = Field(ge=0, le=21)
    phq9_item_9: int = Field(ge=0, le=3)


class LifestyleRequest(BaseModel):
    sleep_hours: float = Field(ge=0, le=24)
    social_activity_per_week: int = Field(ge=0, le=50)
    attendance_percentage: float = Field(ge=0, le=100)
    gpa_trend: Literal["improving", "stable", "declining"]
    stress_level: int = Field(ge=1, le=5)
    year_of_study: int = Field(ge=1, le=10)


class PredictionResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    stress_risk: RiskLevel
    anxiety_risk: RiskLevel
    depression_risk: RiskLevel
    confidence: dict[str, float]
    top_factors: dict[str, list[dict]]
    safety_message: str | None = None


class CaseNoteRequest(BaseModel):
    note: str = Field(min_length=1, max_length=5000)


class UserResponse(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    role: Role
    is_active: bool

    model_config = ConfigDict(from_attributes=True)
