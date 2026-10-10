"""Environment-backed application settings."""

from functools import lru_cache
from secrets import token_urlsafe

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./mindful_campus.db"
    secret_key: str = token_urlsafe(32)
    access_token_expire_minutes: int = 60
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8080,http://127.0.0.1:8080"
    pseudonym_salt: str = token_urlsafe(32)
    model_dir: str = "ml/artifacts"
    safety_helpline: str = "Contact your campus counselor or local emergency services."
    consent_version: str = "2026-01"
    refresh_token_days: int = 7
    password_reset_minutes: int = 30
    login_max_failures: int = 5
    login_lockout_minutes: int = 15
    retention_months: int = 0

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
