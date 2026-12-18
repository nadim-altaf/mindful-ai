"""Pydantic request and response contracts."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field
from .models import ConsentPurpose

Role = Literal["student", "counselor", "admin"]
RiskLevel = Literal["Low", "Moderate", "High"]


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=160)
    # Public registration must never be able to request a privileged account.
    role: Literal["student"] = "student"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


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
    email: EmailStr


class MobileRefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=32, max_length=256)


class MobileTokenResponse(RefreshResponse):
    refresh_token: str


class MobileLogoutRequest(BaseModel):
    refresh_token: str = Field(min_length=32, max_length=256)


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: str = Field(max_length=256)
    new_password: str = Field(min_length=8, max_length=128)


class ConsentResponse(BaseModel):
    consent_given: bool


class ConsentPurposeUpdate(BaseModel):
    granted: bool


class ConsentChoicesRequest(BaseModel):
    purposes: dict[ConsentPurpose, bool]


class ConsentPurposeStatus(BaseModel):
    granted: bool
    explicitly_set: bool
    version: str | None = None
    updated_at: datetime | None = None


class ConsentStatusResponse(BaseModel):
    purposes: dict[ConsentPurpose, ConsentPurposeStatus]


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


class PredictionRunRequest(BaseModel):
    survey_id: int = Field(ge=1)
    lifestyle_id: int = Field(ge=1)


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


class CounselorAssignmentRequest(BaseModel):
    counselor_id: int = Field(ge=1)
    student_id: int = Field(ge=1)


class UserResponse(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    role: Role
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class GuardianSettingsRequest(BaseModel):
    social_limit_minutes: int = Field(ge=1, le=1440)
    warning_threshold_percent: int = Field(ge=1, le=99)
    limit_reminders_enabled: bool = True
    break_reminders_enabled: bool = True
    focus_goal_minutes: int = Field(ge=1, le=1440)
    screen_goal_minutes: int = Field(ge=1, le=1440)
    sleep_goal_hours: float = Field(ge=1, le=24)
    break_goal_minutes: int = Field(ge=1, le=1440)


class FocusSessionRequest(BaseModel):
    started_at: datetime
    ended_at: datetime
    planned_minutes: int = Field(ge=1, le=240)
    completed_minutes: int = Field(ge=0, le=240)
    status: Literal["completed", "stopped"] = "completed"
    break_reminders_enabled: bool = True
    task_id: int | None = Field(default=None, ge=1)


class JournalEntryRequest(BaseModel):
    content: str = Field(min_length=1, max_length=10000)


class GoalRequest(BaseModel):
    goal_type: Literal["focus_minutes", "focus_sessions", "sleep_hours", "break_minutes", "screen_time"]
    title: str = Field(min_length=1, max_length=160)
    target_value: float = Field(gt=0, le=100000)
    unit: str = Field(min_length=1, max_length=30)
    period_days: int = Field(ge=1, le=31)


class TaskRequest(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=5000)
    due_at: datetime | None = None
    estimated_minutes: int = Field(ge=5, le=1440)
    priority: Literal["low", "medium", "high"] = "medium"
    status: Literal["pending", "in_progress", "completed"] = "pending"


class PlannerPreferenceRequest(BaseModel):
    available_start: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    available_end: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    break_minutes: int = Field(ge=0, le=60)
    commitments: list[dict] = Field(default_factory=list, max_length=20)


class PlanRequest(BaseModel):
    plan_date: date
    available_start: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    available_end: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    break_minutes: int | None = Field(default=None, ge=0, le=60)
    commitments: list[dict] | None = Field(default=None, max_length=20)


class DistractionRequest(BaseModel):
    category: Literal["social_media", "notifications", "tiredness", "other"]
    note: str | None = Field(default=None, max_length=500)
    occurred_at: datetime | None = None
    focus_session_id: int | None = Field(default=None, ge=1)


class DeviceUsageSummaryRequest(BaseModel):
    captured_at: datetime
    total_minutes: int = Field(ge=0, le=1440)
    social_minutes: int = Field(ge=0, le=1440)
    app_breakdown: dict[str, int] = Field(default_factory=dict, max_length=100)
    source: Literal["android_usage_stats"] = "android_usage_stats"
    # Optional only for older clients; when present the canonical UUID is scoped to the user.
    idempotency_key: UUID | None = None


class AssistantRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
