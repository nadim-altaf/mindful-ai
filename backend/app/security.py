"""Password hashing and JWT helpers."""

from datetime import datetime, timedelta, timezone
import hashlib
import secrets

from jose import JWTError, jwt
from passlib.context import CryptContext

from .config import get_settings

pwd_context = CryptContext(schemes=["bcrypt_sha256", "bcrypt"], deprecated=["bcrypt"])
_DUMMY_PASSWORD_HASH = pwd_context.hash(secrets.token_urlsafe(32))


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return pwd_context.verify(password, password_hash)


def password_hash_needs_upgrade(password_hash: str) -> bool:
    return pwd_context.needs_update(password_hash)


def create_access_token(subject: str, role: str, session_id: str) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=settings.access_token_expire_minutes)
    claims = {"sub": subject, "role": role, "iat": now, "exp": expires, "jti": secrets.token_urlsafe(16)}
    claims["sid"] = session_id
    return jwt.encode(claims, settings.secret_key, algorithm="HS256")


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, get_settings().secret_key, algorithms=["HS256"])
    except JWTError as exc:
        raise ValueError("Invalid or expired access token.") from exc


def new_opaque_token() -> str:
    return secrets.token_urlsafe(48)


def hash_opaque_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def verify_unknown_user_password(password: str) -> None:
    """Perform a password hash check to reduce login email timing leaks."""
    pwd_context.verify(password, _DUMMY_PASSWORD_HASH)
