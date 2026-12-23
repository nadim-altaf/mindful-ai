import pytest
from pydantic import ValidationError

from backend.app.config import Settings


def production_settings(**overrides: str) -> Settings:
    values = {
        "environment": "production",
        "database_url": "postgresql+psycopg://app:Db-7f4e9d2c-8b6a1w3x@db:5432/mindful_campus",
        "secret_key": "Production-Secret-7f4e9d2c8b6a1w3x5z9q",
        "pseudonym_salt": "Pseudonym-Salt-9q8w7e6r5t4y3u2i1o",
        "cors_origins": "https://app.mindfulai.edu",
        "_env_file": None,
    }
    values.update(overrides)
    return Settings(**values)


def test_production_rejects_missing_secret() -> None:
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        production_settings(secret_key="")


def test_production_rejects_omitted_secrets() -> None:
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(
            _env_file=None,
            environment="production",
            database_url="postgresql+psycopg://app:Db-7f4e9d2c-8b6a1w3x@db:5432/mindful_campus",
        )


def test_production_validation_errors_do_not_echo_secret_values() -> None:
    candidate = "Production-Secret-7f4e9d2c8b6a1w3x5z9q"
    with pytest.raises(ValidationError) as error:
        production_settings(secret_key=candidate, pseudonym_salt=candidate)
    assert candidate not in str(error.value)


def test_production_rejects_placeholder_and_weak_secrets() -> None:
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        production_settings(secret_key="replace-with-a-long-random-secret")
    with pytest.raises(ValidationError, match="PSEUDONYM_SALT"):
        production_settings(pseudonym_salt="short")


@pytest.mark.parametrize("secret", [
    "CHANGE_ME" + "x" * 32,
    "replace_with_a_secure_random_secret",
    "Aa1!" * 12,
])
def test_production_rejects_padded_or_repetitive_placeholders(secret):
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        production_settings(secret_key=secret)


def test_production_rejects_shared_secrets_and_non_postgres_database() -> None:
    with pytest.raises(ValidationError, match="must be different"):
        production_settings(pseudonym_salt="Production-Secret-7f4e9d2c8b6a1w3x5z9q")
    with pytest.raises(ValidationError, match="PostgreSQL"):
        production_settings(database_url="sqlite:///./test.db")
    with pytest.raises(ValidationError, match="database password"):
        production_settings(
            database_url="postgresql+psycopg://app:replace-with-a-local-password@db:5432/mindful_campus"
        )


def test_production_accepts_explicit_strong_configuration() -> None:
    settings = production_settings()
    assert settings.environment == "production"
    assert settings.database_url.startswith("postgresql+")


@pytest.mark.parametrize("origins", ["*", "", "http://app.mindfulai.edu", "https://app.mindfulai.edu/path"])
def test_production_rejects_wildcard_or_non_origin_cors_values(origins: str) -> None:
    with pytest.raises(ValidationError, match="CORS_ORIGINS"):
        production_settings(cors_origins=origins)


def test_production_accepts_multiple_explicit_https_origins() -> None:
    settings = production_settings(cors_origins="https://app.mindfulai.edu,https://admin.mindfulai.edu")
    assert settings.allowed_origins == ["https://app.mindfulai.edu", "https://admin.mindfulai.edu"]


def test_development_keeps_local_defaults() -> None:
    settings = Settings(_env_file=None, environment="development")
    assert settings.secret_key
    assert settings.pseudonym_salt


@pytest.mark.parametrize("overrides", [
    {"environment": "prodution"},
    {"smtp_username": "user", "smtp_password": ""},
    {"smtp_host": "mail.invalid", "smtp_sender": ""},
    {"access_token_expire_minutes": 0},
    {"smtp_port": 65536},
])
def test_invalid_operational_configuration_is_rejected(overrides):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **overrides)


def test_production_requires_secure_reset_delivery_configuration():
    with pytest.raises(ValidationError, match="STARTTLS"):
        production_settings(smtp_host="mail.invalid", smtp_sender="service@example.edu", smtp_starttls=False)
    with pytest.raises(ValidationError, match="PASSWORD_RESET_URL"):
        production_settings(password_reset_url="http://app.mindfulai.edu/reset")
