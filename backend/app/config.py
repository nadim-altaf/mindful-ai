"""Environment-backed application settings."""

from functools import lru_cache
import re
from secrets import token_urlsafe
from urllib.parse import unquote, urlsplit

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_PLACEHOLDER_MARKERS = (
    "replace-with",
    "change-me",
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
    if len(value) < 32 or any(marker in value.lower() for marker in _PLACEHOLDER_MARKERS):
        return False
    character_classes = sum(
        bool(re.search(pattern, value))
        for pattern in (r"[a-z]", r"[A-Z]", r"\d", r"[^A-Za-z0-9]")
    )
    return character_classes >= 3


class Settings(BaseSettings):
    database_url: str = "sqlite:///./mindful_campus.db"
    secret_key: str = ""
    environment: str = "development"
    access_token_expire_minutes: int = 60
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8080,http://127.0.0.1:8080"
    pseudonym_salt: str = ""
    model_dir: str = "ml/artifacts"
    model_governance_public_key_path: str = ""
    safety_helpline: str = "Contact your campus counselor or local emergency services."
    consent_version: str = "2026-01"
    refresh_token_days: int = 7
    password_reset_minutes: int = 30
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_sender: str = ""
    smtp_starttls: bool = True
    password_reset_url: str = ""
    login_max_failures: int = 5
    login_lockout_minutes: int = 15
    retention_months: int = 0

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        hide_input_in_errors=True,
    )

    @model_validator(mode="after")
    def validate_production_configuration(self) -> "Settings":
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
        if not self.database_url.lower().startswith(("postgresql://", "postgresql+")):
            raise ValueError("Production DATABASE_URL must use PostgreSQL.")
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
