"""Environment-backed application settings."""

from functools import lru_cache
import re
from secrets import token_urlsafe
from urllib.parse import unquote, urlsplit

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_PLACEHOLDER_MARKERS = (
    "replace-with",
    "change-me",
    "change_me",
    "replace_with",
    "your_",
    "changeme",
    "your-",
    "example",
    "default",
    "password",
    "secret-key",
    "long-random-secret",
    "separate-random-salt",
)


def _is_strong_secret(value: str) -> bool:
    """Require a long, varied secret without exposing it in validation errors."""
    if len(value) < 32 or len(set(value)) < 12 or any(marker in value.lower() for marker in _PLACEHOLDER_MARKERS):
        return False
    character_classes = sum(
        bool(re.search(pattern, value))
        for pattern in (r"[a-z]", r"[A-Z]", r"\d", r"[^A-Za-z0-9]")
    )
    return character_classes >= 3


class Settings(BaseSettings):
    database_url: str = Field(default="sqlite:///./mindful_campus.db", repr=False)
    database_pool_size: int = Field(default=5, gt=0)
    database_max_overflow: int = Field(default=5, ge=0)
    database_pool_timeout_seconds: int = Field(default=10, gt=0)
    secret_key: str = Field(default="", repr=False)
    environment: str = "development"
    access_token_expire_minutes: int = Field(default=60, gt=0)
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8080,http://127.0.0.1:8080"
    pseudonym_salt: str = Field(default="", repr=False)
    model_dir: str = "ml/artifacts"
    model_governance_public_key_path: str = ""
    safety_helpline: str = "Contact your campus counselor or local emergency services."
    consent_version: str = "2026-01"
    refresh_token_days: int = Field(default=7, gt=0)
    password_reset_minutes: int = Field(default=30, gt=0)
    smtp_host: str = ""
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str = ""
    smtp_password: str = Field(default="", repr=False)
    smtp_sender: str = ""
    smtp_starttls: bool = True
    password_reset_url: str = ""
    login_max_failures: int = Field(default=5, gt=0)
    login_lockout_minutes: int = Field(default=15, gt=0)
    retention_months: int = Field(default=0, ge=0)

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        hide_input_in_errors=True,
    )

    @model_validator(mode="after")
    def validate_production_configuration(self) -> "Settings":
        if self.environment.lower() not in {"development", "test", "production"}:
            raise ValueError("ENVIRONMENT must be development, test or production.")
        if bool(self.smtp_username) != bool(self.smtp_password):
            raise ValueError("SMTP_USERNAME and SMTP_PASSWORD must be configured together.")
        if any((self.smtp_host, self.smtp_sender, self.smtp_username, self.smtp_password)) and not all(
            (self.smtp_host, self.smtp_sender)
        ):
            raise ValueError("SMTP_HOST and SMTP_SENDER must be configured together.")
        if self.environment.lower() != "production":
            if not self.secret_key:
                object.__setattr__(self, "secret_key", token_urlsafe(32))
            if not self.pseudonym_salt:
                object.__setattr__(self, "pseudonym_salt", token_urlsafe(32))
            return self
        if not _is_strong_secret(self.secret_key):
            raise ValueError("Production SECRET_KEY must be an explicit strong secret.")
        if not _is_strong_secret(self.pseudonym_salt):
            raise ValueError("Production PSEUDONYM_SALT must be an explicit strong secret.")
        if self.secret_key == self.pseudonym_salt:
            raise ValueError("Production SECRET_KEY and PSEUDONYM_SALT must be different.")
        if self.smtp_host and not self.smtp_starttls:
            raise ValueError("Production SMTP requires STARTTLS.")
        if self.password_reset_url and (
            urlsplit(self.password_reset_url).scheme != "https"
            or not urlsplit(self.password_reset_url).hostname
            or urlsplit(self.password_reset_url).username is not None
        ):
            raise ValueError("Production PASSWORD_RESET_URL must use HTTPS without credentials.")
        origins = self.allowed_origins
        if not origins or "*" in origins:
            raise ValueError("Production CORS_ORIGINS must list explicit trusted origins.")
        for origin in origins:
            parsed_origin = urlsplit(origin)
            if (
                parsed_origin.scheme != "https"
                or not parsed_origin.netloc
                or parsed_origin.username is not None
                or parsed_origin.password is not None
                or parsed_origin.path
                or parsed_origin.query
                or parsed_origin.fragment
            ):
                raise ValueError("Production CORS_ORIGINS must contain HTTPS origins only.")
        if not self.database_url.lower().startswith("postgresql+psycopg://"):
            raise ValueError("Production DATABASE_URL must use PostgreSQL with the psycopg driver.")
        database_password = unquote(urlsplit(self.database_url).password or "")
        if len(database_password) < 16 or any(
            marker in database_password.lower() for marker in _PLACEHOLDER_MARKERS
        ):
            raise ValueError("Production DATABASE_URL must contain an explicit database password.")
        return self

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
