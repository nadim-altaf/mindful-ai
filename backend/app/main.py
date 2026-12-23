"""FastAPI application for the student wellbeing decision-support platform."""

import hashlib
import secrets
import smtplib
from email.message import EmailMessage
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Annotated

from fastapi import Body, Depends, FastAPI, HTTPException, Query, Request, Response, status
from alembic.util import CommandError
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import DisconnectionError, IntegrityError, OperationalError, SQLAlchemyError, TimeoutError as PoolTimeoutError
from sqlalchemy.orm import Session

from .config import get_settings
from .database import get_db
from .operations import database_is_current, operational_event
from .deps import current_user, require_roles
from .models import Alert, AuditLog, CaseNote, Consent, ConsentEvent, ConsentPurpose, CounselorStudentAssignment, DeviceUsageSummary, DistractionLog, FocusSession, GuardianSettings, JournalEntry, LifestyleLog, ModelRegistry, PasswordResetToken, PlannerPreference, RefreshToken, RiskPrediction, StudyTask, SurveyResponse, User, WellbeingGoal
from .schemas import (
    CaseNoteRequest,
    CounselorAssignmentRequest,
    ConsentResponse,
    ConsentChoicesRequest,
    ConsentPurposeStatus,
    ConsentPurposeUpdate,
    ConsentStatusResponse,
    LegacyCheckInRequest,
    LifestyleRequest,
    LoginRequest,
    MobileLogoutRequest,
    MobileRefreshRequest,
    MobileTokenResponse,
    PasswordResetConfirm,
    PasswordResetRequest,
    PredictionResponse,
    PredictionRunRequest,
    RefreshResponse,
    RegisterRequest,
    SurveyRequest,
    TokenResponse,
    UserResponse,
    FocusSessionRequest,
    GuardianSettingsRequest,
    JournalEntryRequest,
    GoalRequest,
    DistractionRequest,
    PlanRequest,
    PlannerPreferenceRequest,
    TaskRequest,
    DeviceUsageSummaryRequest,
    AssistantRequest,
)
from .security import (
    create_access_token,
    hash_opaque_token,
    hash_password,
    new_opaque_token,
    password_hash_needs_upgrade,
    verify_password,
    verify_unknown_user_password,
)
from ml.intelligence import analyze_wellbeing
from ml.provenance import ModelProvenanceError, model_safety_status as verify_model_safety_status
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, StreamingResponse

settings = get_settings()


def model_safety_status(model_dir: Path) -> dict:
    """Check model governance against the deployment-configured trust anchor."""
    key_path = settings.model_governance_public_key_path
    return verify_model_safety_status(model_dir, Path(key_path) if key_path else None)


app = FastAPI(title="Mindful Campus API", version="1.0.0", description="Decision-support only; not a clinical assessment service.")


class OperationalErrorMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        try:
            return await call_next(request)
        except (OperationalError, DisconnectionError, PoolTimeoutError):
            route = request.scope.get("route")
            operational_event("database_unavailable", route=getattr(route, "path", "unmatched"), status=503)
            return JSONResponse(status_code=503, content={"detail": "Service temporarily unavailable."}, headers={"Retry-After": "5"})
        except Exception:
            # Never log exception text, URLs, headers or submitted values.
            route = request.scope.get("route")
            operational_event("request_failed", route=getattr(route, "path", "unmatched"), status=500)
            return JSONResponse(status_code=500, content={"detail": "An internal error occurred."})


limiter = Limiter(key_func=get_remote_address, default_limits=["120/minute"])
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, lambda request, exc: Response("Rate limit exceeded.", status_code=429))
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(OperationalErrorMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Accept", "Authorization", "Content-Type"],
)

@app.exception_handler(RequestValidationError)
async def safe_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
    """Report invalid fields without echoing submitted values (which may be sensitive)."""
    return JSONResponse(status_code=422, content={"detail": "Invalid request payload."})


class RequestBodyLimitMiddleware:
    """Reject oversized request bodies before endpoint parsing or persistence."""

    max_body_bytes = 1024 * 1024

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") in {"GET", "HEAD", "OPTIONS"}:
            await self.app(scope, receive, send)
            return

        body = bytearray()
        more_body = True
        while more_body:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body.extend(message.get("body", b""))
            if len(body) > self.max_body_bytes:
                response_headers = {
                    "X-Content-Type-Options": "nosniff",
                    "X-Frame-Options": "DENY",
                    "Referrer-Policy": "no-referrer",
                    "Cache-Control": "no-store",
                }
                if settings.environment.lower() == "production":
                    response_headers["Strict-Transport-Security"] = "max-age=31536000"
                request_origin = next(
                    (value.decode("latin-1") for key, value in scope.get("headers", []) if key.lower() == b"origin"),
                    None,
                )
                if request_origin in settings.allowed_origins:
                    response_headers.update({
                        "Access-Control-Allow-Origin": request_origin,
                        "Access-Control-Allow-Credentials": "true",
                        "Vary": "Origin",
                    })
                response = JSONResponse(
                    status_code=413,
                    content={"detail": "Request body exceeds the 1 MiB limit."},
                    headers=response_headers,
                )
                await response(scope, receive, send)
                return
            more_body = message.get("more_body", False)

        replayed = False

        async def replay_body():
            nonlocal replayed
            if replayed:
                return {"type": "http.disconnect"}
            replayed = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay_body, send)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def is_expired(value: datetime) -> bool:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value <= utc_now()


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        if settings.environment.lower() == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        return response


app.add_middleware(RequestBodyLimitMiddleware)
app.add_middleware(SecurityHeadersMiddleware)

DbUser = Annotated[User, Depends(current_user)]
StudentUser = Annotated[User, Depends(require_roles("student"))]
CounselorUser = Annotated[User, Depends(require_roles("counselor"))]


def pseudonym(user_id: int) -> str:
    digest = hashlib.sha256(f"{settings.pseudonym_salt}:{user_id}".encode()).hexdigest()
    return f"STU-{digest[:12].upper()}"


def consent_events_by_purpose(db: Session, user_id: int) -> dict[ConsentPurpose, ConsentEvent]:
    # Read only the latest event per purpose, even for long consent histories.
    latest_ids = (
        select(func.max(ConsentEvent.id))
        .where(ConsentEvent.user_id == user_id)
        .group_by(ConsentEvent.purpose)
    )
    events = db.scalars(select(ConsentEvent).where(ConsentEvent.id.in_(latest_ids))).all()
    return {ConsentPurpose(event.purpose): event for event in events}


def has_consent(db: Session, user_id: int, purpose: ConsentPurpose) -> bool:
    event = consent_events_by_purpose(db, user_id).get(purpose)
    return bool(event and event.is_granted)


def prediction_is_currently_authorized(
    db: Session,
    prediction: RiskPrediction,
    model_status: dict | None = None,
) -> bool:
    """A prediction is visible only under the exact grants used to derive it.

    Re-consenting creates new event IDs, so old derived data does not silently
    regain access. Legacy predictions have unknown lineage and stay hidden.
    """
    model_status = model_status or model_safety_status(Path(settings.model_dir))
    if (
        not prediction.model_version
        or prediction.model_version != model_status.get("model_bundle")
        or not active_registered_model_matches(db, model_status, prediction.model_version)
    ):
        return False
    required = {ConsentPurpose.WELLBEING_ASSESSMENTS, ConsentPurpose.JOURNAL_LIFESTYLE}
    lock_consent_owner(db, prediction.user_id)
    captured = prediction.consent_event_ids or {}
    if not {purpose.value for purpose in required}.issubset(captured):
        return False
    latest = consent_events_by_purpose(db, prediction.user_id)
    return all(
        (event := latest.get(purpose)) is not None
        and event.is_granted
        and str(event.id) == str(captured[purpose.value])
        for purpose in required
    )


def active_registered_model_matches(
    db: Session,
    model_status: dict,
    expected_version: str | None = None,
) -> bool:
    """Require the approved on-disk bundle and active registry record to agree."""
    version = model_status.get("model_bundle")
    if (
        not model_status.get("individualized_predictions_allowed")
        or not version
        or (expected_version is not None and version != expected_version)
        or not model_status.get("manifest_sha256")
    ):
        return False
    registered = db.scalar(
        select(ModelRegistry)
        .where(ModelRegistry.version == version)
        .execution_options(populate_existing=True)
    )
    return bool(
        registered
        and registered.active
        and registered.provenance_sha256 == model_status["manifest_sha256"]
    )


def lock_consent_owner(db: Session, user_id: int) -> None:
    """Serialize protected work and consent changes on the same owner row.

    The no-op UPDATE obtains a row write lock on PostgreSQL and SQLite's
    reserved writer lock. Protected operations and withdrawal therefore have
    a database-defined order without relying on process-local locks.
    """
    if db.bind is not None and db.bind.dialect.name == "sqlite":
        if not db.info.get("consent_write_lock"):
            # Authentication has already performed reads in the same session.
            # Restart into IMMEDIATE mode so SQLite acquires its writer lock
            # before consent is checked, avoiding a deferred read-to-write race.
            db.rollback()
            db.execute(text("BEGIN IMMEDIATE"))
            db.info["consent_write_lock"] = True
        return
    db.execute(update(User).where(User.id == user_id).values(id=User.id))


def lock_consent_owners(db: Session, user_ids: list[int]) -> None:
    """Acquire multiple owner-row locks in a stable order to avoid lock cycles."""
    for user_id in sorted(set(user_ids)):
        lock_consent_owner(db, user_id)


def lock_auth_user(db: Session, user_id: int) -> None:
    """Serialize login, refresh, logout, and password reset for one account."""
    if db.bind is not None and db.bind.dialect.name == "sqlite":
        # Acquire SQLite's writer lock before re-reading auth state. This avoids
        # deferred read/write races and remains compatible with local SQLite.
        db.rollback()
        db.execute(text("BEGIN IMMEDIATE"))
        return
    db.execute(update(User).where(User.id == user_id).values(id=User.id))


def latest_consent_event_ids(purpose: ConsentPurpose):
    return (
        select(func.max(ConsentEvent.id).label("event_id"))
        .where(ConsentEvent.purpose == purpose.value)
        .group_by(ConsentEvent.user_id)
        .subquery()
    )


def require_consent(db: Session, user_id: int, *purposes: ConsentPurpose) -> None:
    lock_consent_owner(db, user_id)
    latest = consent_events_by_purpose(db, user_id)
    if not purposes or any(purpose not in latest or not latest[purpose].is_granted for purpose in purposes):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="The required purpose-specific consent is not active.")


def require_any_consent(db: Session, user_id: int, *purposes: ConsentPurpose) -> dict[ConsentPurpose, ConsentEvent]:
    lock_consent_owner(db, user_id)
    latest = consent_events_by_purpose(db, user_id)
    if not purposes or not any(purpose in latest and latest[purpose].is_granted for purpose in purposes):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="At least one relevant purpose-specific consent is required.")
    return latest


def consent_status(db: Session, user_id: int) -> ConsentStatusResponse:
    latest = consent_events_by_purpose(db, user_id)
    return ConsentStatusResponse(purposes={
        purpose: ConsentPurposeStatus(
            granted=bool(latest.get(purpose) and latest[purpose].is_granted),
            explicitly_set=purpose in latest,
            version=latest[purpose].version if purpose in latest else None,
            updated_at=latest[purpose].recorded_at if purpose in latest else None,
        )
        for purpose in ConsentPurpose
    })


def update_consent_choices(db: Session, user: User, choices: dict[ConsentPurpose, bool]) -> ConsentStatusResponse:
    lock_consent_owner(db, user.id)
    if set(choices) != set(ConsentPurpose):
        raise HTTPException(status_code=422, detail="A choice is required for each consent purpose.")
    latest = consent_events_by_purpose(db, user.id)
    now = utc_now()
    for purpose, granted in choices.items():
        previous = latest.get(purpose)
        if previous and previous.is_granted == granted and previous.version == settings.consent_version:
            continue
        db.add(ConsentEvent(
            user_id=user.id,
            purpose=purpose.value,
            is_granted=granted,
            version=settings.consent_version,
            recorded_at=now,
        ))
    db.commit()
    return consent_status(db, user.id)


def update_single_consent_purpose(
    db: Session, user: User, purpose: ConsentPurpose, granted: bool
) -> ConsentStatusResponse:
    lock_consent_owner(db, user.id)
    latest = consent_events_by_purpose(db, user.id).get(purpose)
    if not (latest and latest.is_granted == granted and latest.version == settings.consent_version):
        db.add(ConsentEvent(
            user_id=user.id,
            purpose=purpose.value,
            is_granted=granted,
            version=settings.consent_version,
            recorded_at=utc_now(),
        ))
        db.commit()
    return consent_status(db, user.id)


def require_active_student_consent(db: Session, user_id: int) -> None:
    """Keep counselor access within exact active source purposes for predictions."""
    lock_consent_owner(db, user_id)
    student = db.get(User, user_id)
    latest = consent_events_by_purpose(db, user_id) if student and student.role == "student" else {}
    if (
        student is None
        or student.role != "student"
        or any(purpose not in latest or not latest[purpose].is_granted for purpose in (
            ConsentPurpose.WELLBEING_ASSESSMENTS, ConsentPurpose.JOURNAL_LIFESTYLE
        ))
    ):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student record not found.")


def counselor_assignment_is_active(db: Session, counselor_id: int, student_id: int) -> bool:
    """Check a counselor's explicit grant while serializing against revocation."""
    lock_consent_owner(db, student_id)
    return db.scalar(
        select(CounselorStudentAssignment.id).where(
            CounselorStudentAssignment.counselor_id == counselor_id,
            CounselorStudentAssignment.student_id == student_id,
            CounselorStudentAssignment.revoked_at.is_(None),
        )
    ) is not None


def require_counselor_student_access(db: Session, counselor_id: int, student_id: int) -> User:
    """Return an explicitly assigned, consent-active student or a uniform 404."""
    lock_consent_owner(db, student_id)
    student = db.get(User, student_id)
    if (
        student is None
        or student.role != "student"
        or not student.is_active
        or db.scalar(
            select(CounselorStudentAssignment.id).where(
                CounselorStudentAssignment.counselor_id == counselor_id,
                CounselorStudentAssignment.student_id == student_id,
                CounselorStudentAssignment.revoked_at.is_(None),
            )
        ) is None
    ):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")
    require_active_student_consent(db, student_id)
    return student


def assigned_student_by_pseudonym(db: Session, counselor_id: int, student_pseudonym: str) -> User:
    """Resolve only within the caller's active assignment set; never accept raw IDs."""
    students = db.scalars(
        select(User)
        .join(CounselorStudentAssignment, CounselorStudentAssignment.student_id == User.id)
        .where(
            CounselorStudentAssignment.counselor_id == counselor_id,
            CounselorStudentAssignment.revoked_at.is_(None),
            User.role == "student",
            User.is_active.is_(True),
        )
    ).all()
    student = next((candidate for candidate in students if pseudonym(candidate.id) == student_pseudonym), None)
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")
    return require_counselor_student_access(db, counselor_id, student.id)


def audit(db: Session, actor: User, action: str, target_user_id: int | None = None, reason: str | None = None) -> None:
    db.add(AuditLog(actor_id=actor.id, action=action, target_user_id=target_user_id, reason=reason))
    db.commit()


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "mindful-campus-api"}


@app.get("/api/ready")
def ready(db: Session = Depends(get_db)) -> dict[str, str]:
    try:
        current = database_is_current(db)
        if not current:
            raise HTTPException(status_code=503, detail="Service is not ready.")
        model_status = model_safety_status(Path(settings.model_dir))
        predictions_enabled = active_registered_model_matches(db, model_status)
    except (SQLAlchemyError, OSError, ValueError, CommandError):
        operational_event("readiness_check_failed", reason="database_or_migrations")
        raise HTTPException(status_code=503, detail="Service is not ready.") from None
    return {
        "status": "ready",
        "individualized_predictions": "enabled" if predictions_enabled else "disabled",
    }


@app.post("/api/predict")
def legacy_prediction(
    payload: LegacyCheckInRequest,
    user: StudentUser,
    db: Session = Depends(get_db),
) -> dict:
    """Compatibility prediction endpoint protected by student consent.

    New integrations should use the authenticated survey and prediction
    endpoints, which store the approved survey workflow.
    """
    require_consent(db, user.id, ConsentPurpose.WELLBEING_ASSESSMENTS)
    raise HTTPException(
        status_code=503,
        detail="Individualized model indicators are disabled because this embedded model has no verifiable training provenance or governance approval.",
    )


def set_refresh_cookie(response: Response, refresh: str) -> None:
    response.set_cookie(
        "mindful_refresh",
        refresh,
        httponly=True,
        secure=settings.environment.lower() == "production",
        samesite="lax",
        max_age=settings.refresh_token_days * 86400,
    )


def clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        "mindful_refresh",
        httponly=True,
        secure=settings.environment.lower() == "production",
        samesite="lax",
    )


def issue_tokens(db: Session, user: User, response: Response) -> TokenResponse:
    refresh = new_opaque_token()
    family_id = new_opaque_token()
    db.add(RefreshToken(
        user_id=user.id,
        token_hash=hash_opaque_token(refresh),
        family_id=family_id,
        expires_at=utc_now().replace(microsecond=0) + timedelta(days=settings.refresh_token_days),
    ))
    db.commit()
    set_refresh_cookie(response, refresh)
    return TokenResponse(access_token=create_access_token(str(user.id), user.role, family_id), role=user.role)


def issue_mobile_tokens(db: Session, user: User) -> MobileTokenResponse:
    refresh = new_opaque_token()
    family_id = new_opaque_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_opaque_token(refresh),
            family_id=family_id,
            expires_at=datetime.now(timezone.utc).replace(microsecond=0)
            + timedelta(days=settings.refresh_token_days),
        )
    )
    db.commit()
    return MobileTokenResponse(
        access_token=create_access_token(str(user.id), user.role, family_id),
        role=user.role,
        refresh_token=refresh,
        email=user.email,
    )


def authenticate_user(db: Session, email: str, password: str) -> User:
    """Authenticate credentials for both JSON and OAuth2 form login flows."""
    user = db.scalar(select(User).where(User.email == email.lower()))
    if user is None:
        verify_unknown_user_password(password)
        raise HTTPException(status_code=401, detail="Incorrect email or password.")

    lock_auth_user(db, user.id)
    user = db.scalar(select(User).where(User.id == user.id))
    now = utc_now()
    if user is None or not user.is_active:
        verify_unknown_user_password(password)
        raise HTTPException(status_code=401, detail="Incorrect email or password.")
    if user.locked_until is not None and user.locked_until.replace(tzinfo=timezone.utc) > now:
        verify_unknown_user_password(password)
        raise HTTPException(status_code=401, detail="Incorrect email or password.")
    if not verify_password(password, user.password_hash):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= settings.login_max_failures:
            user.locked_until = now + timedelta(minutes=settings.login_lockout_minutes)
            user.failed_login_attempts = 0
        db.commit()
        raise HTTPException(status_code=401, detail="Incorrect email or password.")
    if password_hash_needs_upgrade(user.password_hash):
        user.password_hash = hash_password(password)
    user.failed_login_attempts = 0
    user.locked_until = None
    # Leave the auth row lock open until token issuance commits. A password
    # reset racing login then either runs first (old password fails) or after
    # issuance (and revokes the just-created session).
    return user


def create_student_account(db: Session, payload: RegisterRequest) -> User:
    if db.scalar(select(User.id).where(User.email == payload.email.lower())):
        raise HTTPException(status_code=409, detail="Email is already registered.")
    user = User(
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        role="student",
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email is already registered.") from exc
    db.refresh(user)
    return user


@app.post("/api/auth/register", response_model=TokenResponse, status_code=201)
@limiter.limit("10/minute")
def register(request: Request, payload: Annotated[RegisterRequest, Body()], response: Response, db: Session = Depends(get_db)) -> TokenResponse:
    return issue_tokens(db, create_student_account(db, payload), response)


@app.post("/api/auth/mobile/register", response_model=MobileTokenResponse, status_code=201)
@limiter.limit("10/minute")
def mobile_register(request: Request, payload: Annotated[RegisterRequest, Body()], db: Session = Depends(get_db)) -> MobileTokenResponse:
    """Create a native account without issuing an inaccessible browser cookie session."""
    return issue_mobile_tokens(db, create_student_account(db, payload))


@app.post("/api/auth/login", response_model=TokenResponse)
@limiter.limit("10/minute")
def login(request: Request, payload: Annotated[LoginRequest, Body()], response: Response, db: Session = Depends(get_db)) -> TokenResponse:
    user = authenticate_user(db, payload.email, payload.password)
    return issue_tokens(db, user, response)


@app.post("/api/auth/mobile/login", response_model=MobileTokenResponse)
@limiter.limit("10/minute")
def mobile_login(request: Request, payload: Annotated[LoginRequest, Body()], db: Session = Depends(get_db)) -> MobileTokenResponse:
    """Issue JSON access and refresh tokens for native clients."""
    user = authenticate_user(db, payload.email, payload.password)
    return issue_mobile_tokens(db, user)


@app.post("/api/auth/token", response_model=TokenResponse)
@limiter.limit("10/minute")
def oauth2_token(
    request: Request,
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    response: Response,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """OAuth2 password-form endpoint used by Swagger's Authorize dialog.

    Swagger sends the email in the OAuth2 ``username`` field. The JSON login
    endpoint remains available for the frontend and API clients.
    """
    if len(form_data.password) > 128:
        raise HTTPException(status_code=401, detail="Incorrect email or password.")
    user = authenticate_user(db, form_data.username, form_data.password)
    return issue_tokens(db, user, response)


@app.post("/api/auth/refresh", response_model=RefreshResponse)
@limiter.limit("10/minute")
def refresh(request: Request, response: Response, db: Session = Depends(get_db)) -> RefreshResponse:
    raw = request.cookies.get("mindful_refresh")
    if not raw:
        raise HTTPException(status_code=401, detail="Refresh token is required.")
    user, replacement, family_id = rotate_refresh_token(raw, db)
    set_refresh_cookie(response, replacement)
    return RefreshResponse(
        access_token=create_access_token(str(user.id), user.role, family_id),
        role=user.role,
        email=user.email,
    )


def rotate_refresh_token(raw: str, db: Session) -> tuple[User, str, str]:
    candidate = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_opaque_token(raw)))
    if candidate is None:
        raise HTTPException(status_code=401, detail="Refresh token is invalid or expired.")
    token_id = candidate.id
    user_id = candidate.user_id
    lock_auth_user(db, user_id)
    token = db.scalar(select(RefreshToken).where(RefreshToken.id == token_id).with_for_update())
    now = utc_now()
    if token is None or token.revoked_at is not None or is_expired(token.expires_at):
        db.rollback()
        raise HTTPException(status_code=401, detail="Refresh token is invalid or expired.")
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        db.rollback()
        raise HTTPException(status_code=401, detail="User is inactive or missing.")
    family_id = token.family_id or new_opaque_token()
    claimed = db.execute(
        update(RefreshToken)
        .where(RefreshToken.id == token_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now, family_id=family_id)
    )
    if claimed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=401, detail="Refresh token is invalid or expired.")
    replacement = new_opaque_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_opaque_token(replacement),
            family_id=family_id,
            expires_at=datetime.now(timezone.utc).replace(microsecond=0)
            + timedelta(days=settings.refresh_token_days),
        )
    )
    db.commit()
    return user, replacement, family_id


def revoke_refresh_session(db: Session, token: RefreshToken) -> None:
    now = utc_now()
    query = db.query(RefreshToken).filter(
        RefreshToken.user_id == token.user_id,
        RefreshToken.revoked_at.is_(None),
    )
    if token.family_id:
        query = query.filter(RefreshToken.family_id == token.family_id)
    else:
        # Legacy tokens have no family; revoke only the presented token.
        query = query.filter(RefreshToken.id == token.id)
    query.update({RefreshToken.revoked_at: now}, synchronize_session=False)
    db.commit()


@app.post("/api/auth/mobile/refresh", response_model=MobileTokenResponse)
@limiter.limit("10/minute")
def mobile_refresh(request: Request, payload: MobileRefreshRequest, db: Session = Depends(get_db)) -> MobileTokenResponse:
    """Rotate a refresh token for native clients without browser cookies."""
    user, refresh_token, family_id = rotate_refresh_token(payload.refresh_token, db)
    return MobileTokenResponse(
        access_token=create_access_token(str(user.id), user.role, family_id),
        role=user.role,
        refresh_token=refresh_token,
        email=user.email,
    )


@app.post("/api/auth/mobile/logout", status_code=204, response_model=None)
def mobile_logout(payload: MobileLogoutRequest, db: Session = Depends(get_db)) -> Response:
    token = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_opaque_token(payload.refresh_token)))
    if token is not None:
        user_id = token.user_id
        token_id = token.id
        lock_auth_user(db, user_id)
        token = db.scalar(select(RefreshToken).where(RefreshToken.id == token_id).with_for_update())
        if token is not None:
            revoke_refresh_session(db, token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post("/api/auth/logout", status_code=204, response_model=None)
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> Response:
    raw = request.cookies.get("mindful_refresh")
    if raw:
        token = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_opaque_token(raw)))
        if token:
            user_id = token.user_id
            token_id = token.id
            lock_auth_user(db, user_id)
            token = db.scalar(select(RefreshToken).where(RefreshToken.id == token_id).with_for_update())
            if token:
                revoke_refresh_session(db, token)
    clear_refresh_cookie(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@app.post("/api/auth/password-reset/request")
@limiter.limit("5/minute")
def request_password_reset(request: Request, payload: PasswordResetRequest, db: Session = Depends(get_db)) -> dict[str, str]:
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user:
        user_id = user.id
        lock_auth_user(db, user_id)
        user = db.get(User, user_id)
    if user:
        raw = new_opaque_token()
        db.query(PasswordResetToken).filter(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
        ).update(
            {PasswordResetToken.used_at: utc_now()},
            synchronize_session=False,
        )
        reset = PasswordResetToken(user_id=user.id, token_hash=hash_opaque_token(raw), expires_at=datetime.now(timezone.utc) + timedelta(minutes=settings.password_reset_minutes))
        db.add(reset)
        db.commit()
        try:
            send_password_reset_email(user.email, raw)
        except Exception:
            reset.used_at = datetime.now(timezone.utc)
            db.commit()
            operational_event("password_reset_delivery_failed")
    return {"message": "If the account exists, reset instructions were sent."}


@app.post("/api/auth/password-reset/confirm")
@limiter.limit("5/minute")
def confirm_password_reset(request: Request, payload: PasswordResetConfirm, db: Session = Depends(get_db)) -> dict[str, str]:
    candidate = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_opaque_token(payload.token)))
    if candidate is None:
        raise HTTPException(status_code=400, detail="Reset token is invalid or expired.")
    reset_id = candidate.id
    user_id = candidate.user_id
    lock_auth_user(db, user_id)
    reset = db.scalar(select(PasswordResetToken).where(PasswordResetToken.id == reset_id).with_for_update())
    now = utc_now()
    if reset is None or reset.used_at is not None or is_expired(reset.expires_at):
        db.rollback()
        raise HTTPException(status_code=400, detail="Reset token is invalid or expired.")
    claimed = db.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.id == reset_id,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.expires_at > now,
        )
        .values(used_at=now)
        .execution_options(synchronize_session=False)
    )
    if claimed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=400, detail="Reset token is invalid or expired.")
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        db.rollback()
        raise HTTPException(status_code=400, detail="Reset token is invalid or expired.")
    user.password_hash = hash_password(payload.new_password)
    user.failed_login_attempts = 0
    user.locked_until = None
    db.query(RefreshToken).filter(
        RefreshToken.user_id == user.id,
        RefreshToken.revoked_at.is_(None),
    ).update({RefreshToken.revoked_at: now}, synchronize_session=False)
    db.commit()
    return {"message": "Password updated."}


def send_password_reset_email(recipient: str, raw_token: str) -> None:
    """Deliver reset token over configured SMTP without logging or returning it."""
    if not settings.smtp_host or not settings.smtp_sender:
        raise RuntimeError("Password reset email is not configured.")
    message = EmailMessage()
    message["Subject"] = "MINDFUL AI password reset"
    message["From"] = settings.smtp_sender
    message["To"] = recipient
    link = f"{settings.password_reset_url.rstrip('/')}?token={raw_token}" if settings.password_reset_url else raw_token
    message.set_content(
        "A password reset was requested for your MINDFUL AI account. "
        f"Use this one-time token before it expires: {link}\n\n"
        "If you did not request this, you can ignore this email."
    )
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
        if settings.smtp_starttls:
            smtp.starttls()
        if settings.smtp_username:
            smtp.login(settings.smtp_username, settings.smtp_password)
        smtp.send_message(message)


@app.get("/api/consent", response_model=ConsentStatusResponse)
def get_consent(user: StudentUser, db: Session = Depends(get_db)) -> ConsentStatusResponse:
    return consent_status(db, user.id)


@app.put("/api/consent", response_model=ConsentStatusResponse)
def set_consent(payload: ConsentChoicesRequest, user: StudentUser, db: Session = Depends(get_db)) -> ConsentStatusResponse:
    return update_consent_choices(db, user, payload.purposes)


@app.patch("/api/consent/{purpose}", response_model=ConsentStatusResponse)
def update_consent_purpose(
    purpose: ConsentPurpose,
    payload: ConsentPurposeUpdate,
    user: StudentUser,
    db: Session = Depends(get_db),
) -> ConsentStatusResponse:
    return update_single_consent_purpose(db, user, purpose, payload.granted)


@app.delete("/api/consent/{purpose}", response_model=ConsentStatusResponse)
def withdraw_consent_purpose(
    purpose: ConsentPurpose,
    user: StudentUser,
    db: Session = Depends(get_db),
) -> ConsentStatusResponse:
    return update_consent_purpose(purpose, ConsentPurposeUpdate(granted=False), user, db)


@app.delete("/api/consent", response_model=ConsentStatusResponse)
def withdraw_all_consent(user: StudentUser, db: Session = Depends(get_db)) -> ConsentStatusResponse:
    return update_consent_choices(db, user, {purpose: False for purpose in ConsentPurpose})


@app.post("/api/surveys")
def submit_survey(payload: SurveyRequest, user: StudentUser, db: Session = Depends(get_db)) -> dict[str, int]:
    require_consent(db, user.id, ConsentPurpose.WELLBEING_ASSESSMENTS)
    survey = SurveyResponse(user_id=user.id, **payload.model_dump())
    db.add(survey)
    db.commit()
    return {"id": survey.id}


@app.post("/api/lifestyle")
def submit_lifestyle(payload: LifestyleRequest, user: StudentUser, db: Session = Depends(get_db)) -> dict[str, int]:
    require_consent(db, user.id, ConsentPurpose.JOURNAL_LIFESTYLE)
    lifestyle = LifestyleLog(user_id=user.id, **payload.model_dump())
    db.add(lifestyle)
    db.commit()
    return {"id": lifestyle.id}


def prediction_inputs(survey: SurveyResponse, lifestyle: LifestyleLog) -> dict:
    return {
        "phq9_total": survey.phq9_total, "gad7_total": survey.gad7_total,
        "sleep_hours": lifestyle.sleep_hours, "social_activity_per_week": lifestyle.social_activity_per_week,
        "attendance_percentage": lifestyle.attendance_percentage, "gpa_trend": lifestyle.gpa_trend,
        "stress_level": lifestyle.stress_level, "year_of_study": lifestyle.year_of_study,
        "phq9_item_9": survey.phq9_item_9,
    }


def run_ml(inputs: dict) -> dict:
    try:
        from ml.predict import predict_student
        return predict_student(
            inputs,
            model_dir=Path(settings.model_dir),
            public_key_path=Path(settings.model_governance_public_key_path)
            if settings.model_governance_public_key_path
            else None,
        )
    except ModelProvenanceError as exc:
        status = model_safety_status(Path(settings.model_dir))["status"]
        if status == "research_demo_only":
            detail = "Individualized model indicators are disabled because the current artifacts are research/demo-only."
        else:
            detail = "Individualized model indicators are disabled because model provenance and governance approval could not be verified."
        raise HTTPException(status_code=503, detail=detail) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail="Trained ML artifacts are unavailable.") from exc


def serialize_prediction(prediction: RiskPrediction | None) -> dict | None:
    if prediction is None:
        return None
    return {
        "id": prediction.id,
        "stress_risk": prediction.stress_risk,
        "anxiety_risk": prediction.anxiety_risk,
        "depression_risk": prediction.depression_risk,
        "confidence": prediction.confidence,
        "top_factors": prediction.top_factors,
        "reviewed_by_counselor": prediction.reviewed_by_counselor,
        "created_at": prediction.created_at,
    }


def numeric_change(name: str, current: float, previous: float) -> dict:
    delta = round(current - previous, 2)
    return {
        "name": name,
        "current": current,
        "previous": previous,
        "delta": delta,
        "direction": "increased" if delta > 0 else "decreased" if delta < 0 else "unchanged",
    }


@app.post("/api/predictions/run", response_model=PredictionResponse)
def run_prediction(
    payload: PredictionRunRequest,
    user: StudentUser,
    db: Session = Depends(get_db),
) -> dict:
    require_consent(db, user.id, ConsentPurpose.WELLBEING_ASSESSMENTS, ConsentPurpose.JOURNAL_LIFESTYLE)
    survey = db.scalar(select(SurveyResponse).where(
        SurveyResponse.id == payload.survey_id,
        SurveyResponse.user_id == user.id,
    ))
    lifestyle = db.scalar(select(LifestyleLog).where(
        LifestyleLog.id == payload.lifestyle_id,
        LifestyleLog.user_id == user.id,
    ))
    if survey is None or lifestyle is None:
        raise HTTPException(status_code=404, detail="Check-in records not found.")
    model_status = model_safety_status(Path(settings.model_dir))
    if not active_registered_model_matches(db, model_status):
        raise HTTPException(
            status_code=503,
            detail="No active registered model with verified provenance and governance approval is available.",
        )
    inputs = prediction_inputs(survey, lifestyle)
    result = run_ml(inputs)
    current_status = model_safety_status(Path(settings.model_dir))
    if (
        current_status.get("manifest_sha256") != model_status.get("manifest_sha256")
        or not active_registered_model_matches(db, current_status, model_status.get("model_bundle"))
    ):
        raise HTTPException(status_code=503, detail="Model governance state changed during prediction; no output was stored.")
    prediction = RiskPrediction(
        user_id=user.id,
        stress_risk=result["stress_risk"]["risk_level"],
        anxiety_risk=result["anxiety_risk"]["risk_level"],
        depression_risk=result["depression_risk"]["risk_level"],
        confidence={key: value["confidence"] for key, value in result.items()},
        top_factors={key: value["top_factors"] for key, value in result.items()},
        consent_event_ids={
            purpose.value: str(consent_events_by_purpose(db, user.id)[purpose].id)
            for purpose in (ConsentPurpose.WELLBEING_ASSESSMENTS, ConsentPurpose.JOURNAL_LIFESTYLE)
        },
        model_version=model_status["model_bundle"],
    )
    db.add(prediction)
    db.flush()
    safety = None
    if inputs["phq9_item_9"] > 0 or inputs["phq9_total"] >= 20:
        safety = settings.safety_helpline
        db.add(Alert(prediction_id=prediction.id, user_id=user.id, priority="urgent", reason="Immediate support message rule triggered."))
    db.commit()
    return {
        "stress_risk": result["stress_risk"]["risk_level"],
        "anxiety_risk": result["anxiety_risk"]["risk_level"],
        "depression_risk": result["depression_risk"]["risk_level"],
        "confidence": {key: value["confidence"] for key, value in result.items()},
        "top_factors": {key: value["top_factors"] for key, value in result.items()},
        "safety_message": safety,
    }


@app.get("/api/me/summary")
def my_summary(user: StudentUser, db: Session = Depends(get_db)) -> dict:
    latest = require_any_consent(db, user.id, ConsentPurpose.WELLBEING_ASSESSMENTS, ConsentPurpose.JOURNAL_LIFESTYLE)
    has_assessments = bool(latest.get(ConsentPurpose.WELLBEING_ASSESSMENTS) and latest[ConsentPurpose.WELLBEING_ASSESSMENTS].is_granted)
    has_lifestyle = bool(latest.get(ConsentPurpose.JOURNAL_LIFESTYLE) and latest[ConsentPurpose.JOURNAL_LIFESTYLE].is_granted)
    prediction_query = select(RiskPrediction).where(RiskPrediction.user_id == user.id) if has_assessments and has_lifestyle else select(RiskPrediction).where(False)
    survey_query = select(SurveyResponse).where(SurveyResponse.user_id == user.id) if has_assessments else select(SurveyResponse).where(False)
    lifestyle_query = select(LifestyleLog).where(LifestyleLog.user_id == user.id) if has_lifestyle else select(LifestyleLog).where(False)
    model_status = model_safety_status(Path(settings.model_dir))
    predictions = [
        prediction
        for prediction in (db.scalars(prediction_query.order_by(RiskPrediction.created_at.desc(), RiskPrediction.id.desc())).all()
                           if model_status.get("individualized_predictions_allowed") and has_assessments and has_lifestyle else [])
        if prediction_is_currently_authorized(db, prediction, model_status)
    ][:2]
    surveys = list(db.scalars(survey_query.order_by(SurveyResponse.submitted_at.desc(), SurveyResponse.id.desc()).limit(2)).all())
    lifestyle = list(db.scalars(lifestyle_query.order_by(LifestyleLog.submitted_at.desc(), LifestyleLog.id.desc()).limit(2)).all())
    changes: dict = {
        "available": bool(len(surveys) >= 2 and len(lifestyle) >= 2),
        "message": (
            "Changes are based on your two most recent check-ins."
            if len(surveys) >= 2 and len(lifestyle) >= 2
            else "Complete another check-in to see what changed since your last check-in."
        ),
        "reported_inputs": [],
        "risk_indicators": [],
    }
    if len(surveys) >= 2 and len(lifestyle) >= 2:
        changes["reported_inputs"] = [
            numeric_change("PHQ-9 symptom score", surveys[0].phq9_total, surveys[1].phq9_total),
            numeric_change("GAD-7 anxiety score", surveys[0].gad7_total, surveys[1].gad7_total),
            numeric_change("Sleep hours", lifestyle[0].sleep_hours, lifestyle[1].sleep_hours),
            numeric_change("Self-reported stress", lifestyle[0].stress_level, lifestyle[1].stress_level),
            numeric_change("Attendance percentage", lifestyle[0].attendance_percentage, lifestyle[1].attendance_percentage),
        ]
    if len(predictions) >= 2:
        for label in ("stress_risk", "anxiety_risk", "depression_risk"):
            changes["risk_indicators"].append(
                {
                    "name": label.replace("_", " ").title(),
                    "current": getattr(predictions[0], label),
                    "previous": getattr(predictions[1], label),
                    "changed": getattr(predictions[0], label) != getattr(predictions[1], label),
                }
            )
    return {
        "student_id": pseudonym(user.id),
        "prediction_availability": model_status,
        "latest_self_reported_screening": ({
            "phq9_total": surveys[0].phq9_total,
            "gad7_total": surveys[0].gad7_total,
            "submitted_at": surveys[0].submitted_at,
        } if has_assessments and surveys else None),
        "latest_prediction": serialize_prediction(predictions[0] if predictions else None),
        "previous_prediction": serialize_prediction(predictions[1] if len(predictions) >= 2 else None),
        "changes": changes,
    }


@app.get("/api/me/history", response_model=None)
def my_history(user: StudentUser, db: Session = Depends(get_db)) -> dict:
    latest = require_any_consent(db, user.id, ConsentPurpose.WELLBEING_ASSESSMENTS, ConsentPurpose.JOURNAL_LIFESTYLE)
    assessments = bool(latest.get(ConsentPurpose.WELLBEING_ASSESSMENTS) and latest[ConsentPurpose.WELLBEING_ASSESSMENTS].is_granted)
    lifestyle_allowed = bool(latest.get(ConsentPurpose.JOURNAL_LIFESTYLE) and latest[ConsentPurpose.JOURNAL_LIFESTYLE].is_granted)
    model_status = model_safety_status(Path(settings.model_dir))
    return {
        "predictions": [prediction for prediction in db.scalars(select(RiskPrediction).where(RiskPrediction.user_id == user.id).order_by(RiskPrediction.created_at.desc())).all() if prediction_is_currently_authorized(db, prediction, model_status)] if assessments and lifestyle_allowed else [],
        "surveys": list(db.scalars(select(SurveyResponse).where(SurveyResponse.user_id == user.id).order_by(SurveyResponse.submitted_at.desc())).all()) if assessments else [],
        "lifestyle": list(db.scalars(select(LifestyleLog).where(LifestyleLog.user_id == user.id).order_by(LifestyleLog.submitted_at.desc())).all()) if lifestyle_allowed else [],
    }


def guardian_settings(db: Session, user_id: int) -> GuardianSettings:
    settings_row = db.scalar(select(GuardianSettings).where(GuardianSettings.user_id == user_id))
    if settings_row is None:
        settings_row = GuardianSettings(user_id=user_id)
        db.add(settings_row)
        db.flush()
    return settings_row


def serialize_guardian_settings(row: GuardianSettings) -> dict:
    return {
        "social_limit_minutes": row.social_limit_minutes,
        "warning_threshold_percent": row.warning_threshold_percent,
        "limit_reminders_enabled": row.limit_reminders_enabled,
        "break_reminders_enabled": row.break_reminders_enabled,
        "focus_goal_minutes": row.focus_goal_minutes,
        "screen_goal_minutes": row.screen_goal_minutes,
        "sleep_goal_hours": row.sleep_goal_hours,
        "break_goal_minutes": row.break_goal_minutes,
        "usage_connected": False,
        "usage_message": "Device usage is not connected. No screen-time values are estimated or invented.",
    }


@app.get("/api/me/guardian/settings")
def get_guardian_settings(user: StudentUser, db: Session = Depends(get_db)) -> dict:
    require_consent(db, user.id, ConsentPurpose.DEVICE_USAGE)
    return serialize_guardian_settings(guardian_settings(db, user.id))


@app.put("/api/me/guardian/settings")
def update_guardian_settings(payload: GuardianSettingsRequest, user: StudentUser, db: Session = Depends(get_db)) -> dict:
    require_consent(db, user.id, ConsentPurpose.DEVICE_USAGE)
    row = guardian_settings(db, user.id)
    for key, value in payload.model_dump().items():
        setattr(row, key, value)
    db.commit()
    return serialize_guardian_settings(row)


@app.get("/api/me/privacy")
def privacy_dashboard(user: StudentUser, db: Session = Depends(get_db)) -> dict:
    status_snapshot = consent_status(db, user.id)
    purposes = {purpose.value: value.model_dump(mode="json") for purpose, value in status_snapshot.purposes.items()}
    return {
        "purposes": purposes,
        "consent_active": any(item["granted"] for item in purposes.values()),
        "consent_version": settings.consent_version,
        "device_usage_connected": False,
        "device_usage_message": "No Android or device usage permission is connected to this web app.",
        "stored_data": ["wellbeing check-ins", "prediction explanations", "focus sessions", "personal goals", "private journal entries"],
        "controls": ["Withdraw consent", "Delete my stored data"],
    }


@app.post("/api/me/device-usage", status_code=201)
def save_device_usage(
    payload: DeviceUsageSummaryRequest,
    user: StudentUser,
    db: Session = Depends(get_db),
) -> dict[str, int]:
    """Store only an explicitly consented aggregate from the Android companion."""
    require_consent(db, user.id, ConsentPurpose.DEVICE_USAGE)
    if payload.social_minutes > payload.total_minutes:
        raise HTTPException(status_code=422, detail="Social usage cannot exceed total usage.")
    if sum(payload.app_breakdown.values()) > payload.total_minutes:
        raise HTTPException(status_code=422, detail="App usage cannot exceed total usage.")
    values = payload.model_dump(exclude={"idempotency_key"})
    key = str(payload.idempotency_key) if payload.idempotency_key is not None else None
    if key is not None:
        dialect = db.get_bind().dialect.name
        if dialect == "sqlite":
            from sqlalchemy.dialects.sqlite import insert as dialect_insert
        elif dialect == "postgresql":
            from sqlalchemy.dialects.postgresql import insert as dialect_insert
        else:
            dialect_insert = None
        if dialect_insert is not None:
            # Atomic insert-or-observe: the unique index arbitrates races without
            # a query-before-insert window. SQLite and PostgreSQL both support
            # this conflict target; other engines use the IntegrityError path.
            statement = dialect_insert(DeviceUsageSummary).values(
                user_id=user.id,
                idempotency_key=key,
                **values,
            ).on_conflict_do_nothing(index_elements=["user_id", "idempotency_key"])
            db.execute(statement)
            db.commit()
            existing = db.scalar(select(DeviceUsageSummary).where(
                DeviceUsageSummary.user_id == user.id,
                DeviceUsageSummary.idempotency_key == key,
            ))
            if existing is None:
                raise HTTPException(status_code=500, detail="Usage record could not be confirmed.")
            if not _usage_payload_matches(existing, values):
                raise HTTPException(status_code=409, detail="Idempotency key was already used with a different payload.")
            return {"id": existing.id}

        existing = db.scalar(select(DeviceUsageSummary).where(
            DeviceUsageSummary.user_id == user.id,
            DeviceUsageSummary.idempotency_key == key,
        ))
        if existing is not None:
            if _usage_payload_matches(existing, values):
                return {"id": existing.id}
            raise HTTPException(status_code=409, detail="Idempotency key was already used with a different payload.")
    row = DeviceUsageSummary(user_id=user.id, idempotency_key=key, **values)
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        # The uniqueness constraint is the concurrency boundary. A concurrent
        # request may win after the lookup above; reload its row after rollback.
        db.rollback()
        if key is None:
            raise
        existing = db.scalar(select(DeviceUsageSummary).where(
            DeviceUsageSummary.user_id == user.id,
            DeviceUsageSummary.idempotency_key == key,
        ))
        if existing is None:
            raise
        if not _usage_payload_matches(existing, values):
            raise HTTPException(status_code=409, detail="Idempotency key was already used with a different payload.")
        return {"id": existing.id}
    db.refresh(row)
    return {"id": row.id}


def _usage_payload_matches(row: DeviceUsageSummary, values: dict) -> bool:
    """Compare only the persisted, non-sensitive aggregate fields for idempotent replay."""
    row_captured = row.captured_at
    incoming_captured = values["captured_at"]
    if row_captured.tzinfo is None:
        row_captured = row_captured.replace(tzinfo=timezone.utc)
    if incoming_captured.tzinfo is None:
        incoming_captured = incoming_captured.replace(tzinfo=timezone.utc)
    return (
        row_captured.astimezone(timezone.utc) == incoming_captured.astimezone(timezone.utc)
        and row.total_minutes == values["total_minutes"]
        and row.social_minutes == values["social_minutes"]
        and row.app_breakdown == values["app_breakdown"]
        and row.source == values["source"]
    )


@app.get("/api/me/recommendations")
def wellbeing_recommendations(user: StudentUser, db: Session = Depends(get_db)) -> dict:
    """Return supportive, non-clinical suggestions from voluntary records."""
    require_any_consent(db, user.id, ConsentPurpose.WELLBEING_ASSESSMENTS, ConsentPurpose.DEVICE_USAGE)
    has_assessments = has_consent(db, user.id, ConsentPurpose.WELLBEING_ASSESSMENTS)
    has_usage = has_consent(db, user.id, ConsentPurpose.DEVICE_USAGE)
    settings_row = guardian_settings(db, user.id) if has_usage else None
    prediction = db.scalar(
        select(RiskPrediction)
        .where(RiskPrediction.user_id == user.id)
        .order_by(RiskPrediction.created_at.desc())
    ) if has_assessments and has_consent(db, user.id, ConsentPurpose.JOURNAL_LIFESTYLE) else None
    model_status = model_safety_status(Path(settings.model_dir))
    if prediction is not None and not prediction_is_currently_authorized(db, prediction, model_status):
        prediction = None
    usage = db.scalar(
        select(DeviceUsageSummary)
        .where(DeviceUsageSummary.user_id == user.id)
        .order_by(DeviceUsageSummary.captured_at.desc())
    ) if has_usage else None
    recommendations: list[dict[str, str]] = []
    if usage and settings_row and usage.total_minutes > settings_row.screen_goal_minutes:
        recommendations.append({
            "type": "digital_wellbeing",
            "title": "Try a short phone-free block",
            "message": "Your recorded screen time is above your personal goal. A reversible focus block may help protect study or rest time.",
        })
    if usage and settings_row and usage.social_minutes > settings_row.social_limit_minutes:
        recommendations.append({
            "type": "social_media",
            "title": "Review your social-app limit",
            "message": "Social-app time is above your chosen limit. Consider adjusting a voluntary limit or planning a brief offline activity.",
        })
    if prediction and any(
        prediction.__dict__.get(field) in {"Moderate", "High"}
        for field in ("stress_risk", "anxiety_risk", "depression_risk")
    ):
        recommendations.append({
            "type": "support",
            "title": "Consider speaking with someone",
            "message": "Your wellbeing indicators may benefit from support. A campus counsellor can help you choose an appropriate next step.",
        })
    if not recommendations:
        recommendations.append({
            "type": "maintenance",
            "title": "Keep noticing your patterns",
            "message": "Your current records do not trigger a specific suggestion. Continue using the tools voluntarily and review changes over time.",
        })
    return {"recommendations": recommendations, "usage_connected": usage is not None}


@app.get("/api/me/intelligence")
def wellbeing_intelligence(user: StudentUser, db: Session = Depends(get_db)) -> dict:
    """Explain observed wellbeing and digital-behaviour changes from owned data."""
    require_any_consent(db, user.id, ConsentPurpose.WELLBEING_ASSESSMENTS, ConsentPurpose.DEVICE_USAGE, ConsentPurpose.JOURNAL_LIFESTYLE)
    assessments = has_consent(db, user.id, ConsentPurpose.WELLBEING_ASSESSMENTS)
    device_usage = has_consent(db, user.id, ConsentPurpose.DEVICE_USAGE)
    personal_wellbeing = has_consent(db, user.id, ConsentPurpose.JOURNAL_LIFESTYLE)
    surveys = list(db.scalars(select(SurveyResponse).where(SurveyResponse.user_id == user.id).order_by(SurveyResponse.submitted_at.desc(), SurveyResponse.id.desc()).limit(2)).all()) if assessments else []
    lifestyles = list(db.scalars(select(LifestyleLog).where(LifestyleLog.user_id == user.id).order_by(LifestyleLog.submitted_at.desc(), LifestyleLog.id.desc()).limit(2)).all()) if personal_wellbeing else []
    usage = list(db.scalars(select(DeviceUsageSummary).where(DeviceUsageSummary.user_id == user.id).order_by(DeviceUsageSummary.captured_at.desc(), DeviceUsageSummary.id.desc()).limit(2)).all()) if device_usage else []
    now = utc_now()
    current_start = now - timedelta(days=7)
    previous_start = now - timedelta(days=14)
    current_focus = db.scalars(select(FocusSession).where(FocusSession.user_id == user.id, FocusSession.started_at >= current_start)).all() if personal_wellbeing else []
    previous_focus = db.scalars(select(FocusSession).where(FocusSession.user_id == user.id, FocusSession.started_at >= previous_start, FocusSession.started_at < current_start)).all() if personal_wellbeing else []
    current_distractions = db.scalars(select(DistractionLog).where(DistractionLog.user_id == user.id, DistractionLog.occurred_at >= current_start)).all() if personal_wellbeing else []
    previous_distractions = db.scalars(select(DistractionLog).where(DistractionLog.user_id == user.id, DistractionLog.occurred_at >= previous_start, DistractionLog.occurred_at < current_start)).all() if personal_wellbeing else []
    result = analyze_wellbeing(
        current_survey=surveys[0].__dict__ if surveys else None,
        previous_survey=surveys[1].__dict__ if len(surveys) > 1 else None,
        current_lifestyle=lifestyles[0].__dict__ if lifestyles else None,
        previous_lifestyle=lifestyles[1].__dict__ if len(lifestyles) > 1 else None,
        current_usage=usage[0].__dict__ if usage else None,
        previous_usage=usage[1].__dict__ if len(usage) > 1 else None,
        focus_minutes_current=sum(row.completed_minutes for row in current_focus),
        focus_minutes_previous=sum(row.completed_minutes for row in previous_focus),
        distractions_current=len(current_distractions),
        distractions_previous=len(previous_distractions),
    )
    return result


@app.post("/api/me/assistant")
def wellbeing_assistant(
    payload: AssistantRequest,
    user: StudentUser,
    db: Session = Depends(get_db),
) -> dict:
    """Return bounded supportive guidance from consented wellbeing patterns.

    This endpoint intentionally uses deterministic rules. It is not a clinical
    service, does not infer a condition, and does not contact anyone.
    """
    require_consent(db, user.id, ConsentPurpose.CLOUD_COMPANION)
    message = payload.message.lower()
    urgent_terms = (
        "kill myself",
        "end my life",
        "hurt myself",
        "self harm",
        "suicide",
        "suicidal",
        "want to die",
        "don't want to live",
        "dont want to live",
        "overdose",
        "can't stay safe",
        "cannot stay safe",
    )
    if any(term in message for term in urgent_terms):
        return {
            "response": (
                "I am sorry you are facing this. If you may be in immediate danger, "
                "contact local emergency services now or go to the nearest emergency "
                "department. You can also contact your campus counselor or the configured "
                "support line: " + settings.safety_helpline
            ),
            "safety_escalation": True,
            "automated_outreach": False,
            "suggested_actions": ["Contact a trusted person now.", "Use the campus support contact.", "Move to a safer shared space."],
        }

    usage = db.scalar(
        select(DeviceUsageSummary)
        .where(DeviceUsageSummary.user_id == user.id)
        .order_by(DeviceUsageSummary.captured_at.desc())
    ) if has_consent(db, user.id, ConsentPurpose.DEVICE_USAGE) else None
    settings_row = guardian_settings(db, user.id) if usage else None
    suggestions: list[str] = []
    if usage and usage.social_minutes > settings_row.social_limit_minutes:
        suggestions.append("Try a short phone-free block and review your voluntary social-app limit.")
    if usage and usage.total_minutes > settings_row.screen_goal_minutes:
        suggestions.append("Consider a 25-minute focus block with notifications muted.")
    if any(term in message for term in ("sleep", "tired", "rest")):
        suggestions.append("Choose a consistent wind-down time and reduce stimulating screen use before bed.")
    if any(term in message for term in ("focus", "study", "procrastinat")):
        suggestions.append("Choose one small task, set a timer for 25 minutes, and take a planned break.")
    if any(term in message for term in ("stress", "overwhelmed", "worry", "anxious")):
        suggestions.append("Try slow breathing for two minutes and consider speaking with someone you trust.")
    if not suggestions:
        suggestions.append("Pick one small, reversible wellbeing action for the next 15 minutes and notice how it feels.")
    return {
        "response": " ".join(suggestions),
        "safety_escalation": False,
        "automated_outreach": False,
        "suggested_actions": suggestions,
    }


def serialize_focus_session(session: FocusSession) -> dict:
    return {
        "id": session.id,
        "started_at": session.started_at,
        "ended_at": session.ended_at,
        "planned_minutes": session.planned_minutes,
        "completed_minutes": session.completed_minutes,
        "status": session.status,
        "break_reminders_enabled": session.break_reminders_enabled,
        "task_id": session.task_id,
    }


def rolling_window_start(
    db: Session,
    model: type,
    user_id: int,
    timestamp_column: object,
    days: int = 7,
) -> datetime:
    """Use a recent window, or anchor the window to the latest available record.

    The fallback keeps historical/demo records useful without changing the
    ownership and consent checks applied by the calling endpoint.
    """
    now = utc_now()
    recent_start = now - timedelta(days=days)
    latest = db.scalar(
        select(func.max(timestamp_column)).where(
            model.user_id == user_id,
        )
    )
    if latest is not None and latest.tzinfo is None:
        latest = latest.replace(tzinfo=timezone.utc)
    if latest is not None and latest < recent_start:
        return latest - timedelta(days=days)
    return recent_start


@app.post("/api/me/guardian/focus-sessions", status_code=201)
def save_focus_session(payload: FocusSessionRequest, user: StudentUser, db: Session = Depends(get_db)) -> dict:
    require_consent(db, user.id, ConsentPurpose.JOURNAL_LIFESTYLE)
    if payload.ended_at < payload.started_at:
        raise HTTPException(status_code=422, detail="Focus session end must not be before its start.")
    if payload.task_id is not None and db.scalar(select(StudyTask).where(StudyTask.id == payload.task_id, StudyTask.user_id == user.id)) is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    session = FocusSession(user_id=user.id, **payload.model_dump())
    db.add(session)
    db.commit()
    db.refresh(session)
    return serialize_focus_session(session)


@app.get("/api/me/guardian/focus-sessions")
def list_focus_sessions(user: StudentUser, db: Session = Depends(get_db), limit: int = Query(default=50, ge=1, le=200)) -> list[dict]:
    require_consent(db, user.id, ConsentPurpose.JOURNAL_LIFESTYLE)
    rows = db.scalars(
        select(FocusSession).where(FocusSession.user_id == user.id)
        .order_by(FocusSession.started_at.desc(), FocusSession.id.desc()).limit(limit)
    ).all()
    return [serialize_focus_session(row) for row in rows]


def serialize_task(task: StudyTask, now: datetime | None = None) -> dict:
    now = now or utc_now()
    due = task.due_at
    if due and due.tzinfo is None:
        due = due.replace(tzinfo=timezone.utc)
    return {
        "id": task.id, "title": task.title, "description": task.description,
        "due_at": task.due_at, "estimated_minutes": task.estimated_minutes,
        "priority": task.priority, "status": task.status,
        "overdue": bool(due and due < now and task.status != "completed"),
        "created_at": task.created_at, "updated_at": task.updated_at,
    }


@app.get("/api/me/planner/tasks")
def list_tasks(
    user: StudentUser,
    db: Session = Depends(get_db),
    status_filter: str | None = Query(default=None, alias="status"),
    priority: str | None = Query(default=None),
) -> list[dict]:
    require_consent(db, user.id, ConsentPurpose.JOURNAL_LIFESTYLE)
    statement = select(StudyTask).where(StudyTask.user_id == user.id)
    if status_filter:
        if status_filter not in {"pending", "in_progress", "completed"}:
            raise HTTPException(status_code=422, detail="Invalid task status.")
        statement = statement.where(StudyTask.status == status_filter)
    if priority:
        if priority not in {"low", "medium", "high"}:
            raise HTTPException(status_code=422, detail="Invalid task priority.")
        statement = statement.where(StudyTask.priority == priority)
    tasks = db.scalars(statement.order_by(StudyTask.status.asc(), StudyTask.due_at.asc(), StudyTask.id.asc())).all()
    return [serialize_task(task) for task in tasks]


@app.post("/api/me/planner/tasks", status_code=201)
def create_task(payload: TaskRequest, user: StudentUser, db: Session = Depends(get_db)) -> dict:
    require_consent(db, user.id, ConsentPurpose.JOURNAL_LIFESTYLE)
    if payload.due_at and payload.due_at < utc_now():
        raise HTTPException(status_code=422, detail="Due date must be in the future.")
    task = StudyTask(user_id=user.id, **payload.model_dump())
    db.add(task)
    db.commit()
    db.refresh(task)
    return serialize_task(task)


def owned_task(task_id: int, user_id: int, db: Session) -> StudyTask:
    task = db.scalar(select(StudyTask).where(StudyTask.id == task_id, StudyTask.user_id == user_id))
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    return task


@app.patch("/api/me/planner/tasks/{task_id}")
def update_task(task_id: int, payload: TaskRequest, user: StudentUser, db: Session = Depends(get_db)) -> dict:
    require_consent(db, user.id, ConsentPurpose.JOURNAL_LIFESTYLE)
    if payload.due_at and payload.due_at < utc_now() and payload.status != "completed":
        raise HTTPException(status_code=422, detail="Due date must be in the future.")
    task = owned_task(task_id, user.id, db)
    for key, value in payload.model_dump().items():
        setattr(task, key, value)
    db.commit()
    return serialize_task(task)


@app.delete("/api/me/planner/tasks/{task_id}", status_code=204, response_model=None)
def delete_task(task_id: int, user: StudentUser, db: Session = Depends(get_db)) -> Response:
    lock_consent_owner(db, user.id)
    task = owned_task(task_id, user.id, db)
    db.delete(task)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get("/api/me/planner/deletion-index")
def planner_deletion_index(user: StudentUser, db: Session = Depends(get_db)) -> dict:
    """Return only opaque IDs and dates so owners can delete after withdrawal."""
    lock_consent_owner(db, user.id)
    tasks = db.scalars(select(StudyTask).where(StudyTask.user_id == user.id).order_by(StudyTask.updated_at.desc())).all()
    distractions = db.scalars(select(DistractionLog).where(DistractionLog.user_id == user.id).order_by(DistractionLog.occurred_at.desc())).all()
    sessions = db.scalars(select(FocusSession).where(FocusSession.user_id == user.id).order_by(FocusSession.started_at.desc())).all()
    goals = db.scalars(select(WellbeingGoal).where(WellbeingGoal.user_id == user.id).order_by(WellbeingGoal.created_at.desc())).all()
    return {
        "tasks": [{"id": row.id, "updated_at": row.updated_at} for row in tasks],
        "distractions": [{"id": row.id, "occurred_at": row.occurred_at} for row in distractions],
        "focus_sessions": [{"id": row.id, "started_at": row.started_at} for row in sessions],
        "goals": [{"id": row.id, "created_at": row.created_at} for row in goals],
    }


@app.delete("/api/me/planner/distractions/{distraction_id}", status_code=204, response_model=None)
def delete_distraction(distraction_id: int, user: StudentUser, db: Session = Depends(get_db)) -> Response:
    lock_consent_owner(db, user.id)
    row = db.scalar(select(DistractionLog).where(DistractionLog.id == distraction_id, DistractionLog.user_id == user.id))
    if row is None:
        raise HTTPException(status_code=404, detail="Distraction record not found.")
    db.delete(row)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.delete("/api/me/guardian/focus-sessions/{session_id}", status_code=204, response_model=None)
def delete_focus_session(session_id: int, user: StudentUser, db: Session = Depends(get_db)) -> Response:
    lock_consent_owner(db, user.id)
    row = db.scalar(select(FocusSession).where(FocusSession.id == session_id, FocusSession.user_id == user.id))
    if row is None:
        raise HTTPException(status_code=404, detail="Focus session not found.")
    db.delete(row)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def planner_preference(db: Session, user_id: int) -> PlannerPreference:
    preference = db.scalar(select(PlannerPreference).where(PlannerPreference.user_id == user_id))
    if preference is None:
        preference = PlannerPreference(user_id=user_id, commitments=[])
        db.add(preference)
        db.flush()
    return preference


@app.get("/api/me/planner/preferences")
def get_planner_preferences(user: StudentUser, db: Session = Depends(get_db)) -> dict:
    require_consent(db, user.id, ConsentPurpose.JOURNAL_LIFESTYLE)
    preference = planner_preference(db, user.id)
    return {"available_start": preference.available_start, "available_end": preference.available_end, "break_minutes": preference.break_minutes, "commitments": preference.commitments}


@app.put("/api/me/planner/preferences")
def update_planner_preferences(payload: PlannerPreferenceRequest, user: StudentUser, db: Session = Depends(get_db)) -> dict:
    require_consent(db, user.id, ConsentPurpose.JOURNAL_LIFESTYLE)
    if payload.available_start >= payload.available_end:
        raise HTTPException(status_code=422, detail="Available start must be before available end.")
    preference = planner_preference(db, user.id)
    for key, value in payload.model_dump().items():
        setattr(preference, key, value)
    db.commit()
    return {"available_start": preference.available_start, "available_end": preference.available_end, "break_minutes": preference.break_minutes, "commitments": preference.commitments}


def parse_clock(value: str) -> time:
    try:
        return time.fromisoformat(value)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Commitment times must use HH:MM format.") from exc


@app.post("/api/me/planner/plan")
def generate_plan(payload: PlanRequest, user: StudentUser, db: Session = Depends(get_db)) -> dict:
    require_consent(db, user.id, ConsentPurpose.JOURNAL_LIFESTYLE)
    preference = planner_preference(db, user.id)
    start_value = payload.available_start or preference.available_start
    end_value = payload.available_end or preference.available_end
    break_minutes = preference.break_minutes if payload.break_minutes is None else payload.break_minutes
    commitments = preference.commitments if payload.commitments is None else payload.commitments
    start = datetime.combine(payload.plan_date, parse_clock(start_value))
    end = datetime.combine(payload.plan_date, parse_clock(end_value))
    if start >= end:
        raise HTTPException(status_code=422, detail="Available start must be before available end.")
    windows = [(start, end)]
    for commitment in commitments:
        if not isinstance(commitment, dict) or "start" not in commitment or "end" not in commitment:
            raise HTTPException(status_code=422, detail="Each commitment needs start and end times.")
        blocked_start = datetime.combine(payload.plan_date, parse_clock(commitment["start"]))
        blocked_end = datetime.combine(payload.plan_date, parse_clock(commitment["end"]))
        if blocked_start < blocked_end:
            next_windows = []
            for window_start, window_end in windows:
                if blocked_end <= window_start or blocked_start >= window_end:
                    next_windows.append((window_start, window_end))
                else:
                    if window_start < blocked_start:
                        next_windows.append((window_start, blocked_start))
                    if blocked_end < window_end:
                        next_windows.append((blocked_end, window_end))
            windows = next_windows
    tasks = db.scalars(select(StudyTask).where(StudyTask.user_id == user.id, StudyTask.status != "completed").order_by(StudyTask.priority.desc(), StudyTask.due_at.asc(), StudyTask.id.asc())).all()
    blocks = []
    unscheduled = []
    cursor_windows = list(windows)
    for task in tasks:
        placed = False
        for index, (window_start, window_end) in enumerate(cursor_windows):
            duration = timedelta(minutes=task.estimated_minutes)
            if window_start + duration <= window_end:
                block_end = window_start + duration
                blocks.append({"task_id": task.id, "title": task.title, "start": window_start, "end": block_end, "reason": "Scheduled by priority, then earliest deadline, within available time and commitments."})
                next_start = block_end + timedelta(minutes=break_minutes)
                cursor_windows[index] = (next_start, window_end)
                placed = True
                break
        if not placed:
            unscheduled.append({"task_id": task.id, "title": task.title, "estimated_minutes": task.estimated_minutes, "reason": "No remaining uninterrupted available window fits the estimated duration."})
    return {"plan_date": payload.plan_date, "blocks": blocks, "unscheduled": unscheduled, "available_minutes": sum(int((end - start).total_seconds() // 60) for start, end in windows), "break_minutes": break_minutes, "deterministic": True}


@app.get("/api/me/planner/distractions")
def list_distractions(user: StudentUser, db: Session = Depends(get_db)) -> list[dict]:
    require_consent(db, user.id, ConsentPurpose.JOURNAL_LIFESTYLE)
    rows = db.scalars(select(DistractionLog).where(DistractionLog.user_id == user.id).order_by(DistractionLog.occurred_at.desc()).limit(100)).all()
    return [{"id": row.id, "category": row.category, "note": row.note, "occurred_at": row.occurred_at, "focus_session_id": row.focus_session_id} for row in rows]


@app.post("/api/me/planner/distractions", status_code=201)
def create_distraction(payload: DistractionRequest, user: StudentUser, db: Session = Depends(get_db)) -> dict:
    require_consent(db, user.id, ConsentPurpose.JOURNAL_LIFESTYLE)
    if payload.focus_session_id is not None and db.scalar(select(FocusSession).where(FocusSession.id == payload.focus_session_id, FocusSession.user_id == user.id)) is None:
        raise HTTPException(status_code=404, detail="Focus session not found.")
    row = DistractionLog(user_id=user.id, occurred_at=payload.occurred_at or utc_now(), **payload.model_dump(exclude={"occurred_at"}))
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "category": row.category, "note": row.note, "occurred_at": row.occurred_at, "focus_session_id": row.focus_session_id}


@app.get("/api/me/guardian/report")
def guardian_report(user: StudentUser, db: Session = Depends(get_db)) -> dict:
    require_consent(db, user.id, ConsentPurpose.WELLBEING_ASSESSMENTS, ConsentPurpose.JOURNAL_LIFESTYLE)
    now = utc_now()
    current_start = min(
        rolling_window_start(db, FocusSession, user.id, FocusSession.started_at),
        rolling_window_start(db, SurveyResponse, user.id, SurveyResponse.submitted_at),
    )
    previous_start = now - timedelta(days=14)
    if current_start < now - timedelta(days=7):
        previous_start = current_start - timedelta(days=7)
    current_sessions = db.scalars(select(FocusSession).where(FocusSession.user_id == user.id, FocusSession.started_at >= current_start)).all()
    previous_sessions = db.scalars(select(FocusSession).where(FocusSession.user_id == user.id, FocusSession.started_at >= previous_start, FocusSession.started_at < current_start)).all()
    current_surveys = db.scalars(select(SurveyResponse).where(SurveyResponse.user_id == user.id, SurveyResponse.submitted_at >= current_start)).all()
    previous_surveys = db.scalars(select(SurveyResponse).where(SurveyResponse.user_id == user.id, SurveyResponse.submitted_at >= previous_start, SurveyResponse.submitted_at < current_start)).all()
    # Guardian settings are governed by DEVICE_USAGE, separate from this
    # assessment + journal report. Do not include them when that purpose is off.
    goals = guardian_settings(db, user.id) if has_consent(db, user.id, ConsentPurpose.DEVICE_USAGE) else None
    report = {
        "period_days": 7,
        "focus_minutes": sum(row.completed_minutes for row in current_sessions),
        "focus_sessions": len(current_sessions),
        "previous_focus_minutes": sum(row.completed_minutes for row in previous_sessions),
        "check_ins": len(current_surveys),
        "previous_check_ins": len(previous_surveys),
        "goals": serialize_guardian_settings(goals) if goals is not None else None,
        "usage": {"connected": False, "message": "Screen-time reporting will appear after a native client and explicit Usage Access permission are available."},
        "changes_available": bool(current_surveys and previous_surveys),
        "message": "Trends compare real records from the two seven-day periods." if current_surveys and previous_surveys else "Complete check-ins in both periods before a wellbeing trend is shown.",
    }
    if current_surveys and previous_surveys:
        report["phq9_change"] = round(sum(row.phq9_total for row in current_surveys) / len(current_surveys) - sum(row.phq9_total for row in previous_surveys) / len(previous_surveys), 2)
        report["gad7_change"] = round(sum(row.gad7_total for row in current_surveys) / len(current_surveys) - sum(row.gad7_total for row in previous_surveys) / len(previous_surveys), 2)
    return report


@app.get("/api/me/journal")
def list_journal_entries(user: StudentUser, db: Session = Depends(get_db)) -> list[dict]:
    require_consent(db, user.id, ConsentPurpose.JOURNAL_LIFESTYLE)
    rows = db.scalars(select(JournalEntry).where(JournalEntry.user_id == user.id).order_by(JournalEntry.updated_at.desc(), JournalEntry.id.desc())).all()
    return [{"id": row.id, "content": row.content, "created_at": row.created_at, "updated_at": row.updated_at} for row in rows]


@app.post("/api/me/journal", status_code=201)
def create_journal_entry(payload: JournalEntryRequest, user: StudentUser, db: Session = Depends(get_db)) -> dict:
    require_consent(db, user.id, ConsentPurpose.JOURNAL_LIFESTYLE)
    row = JournalEntry(user_id=user.id, content=payload.content)
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "content": row.content, "created_at": row.created_at, "updated_at": row.updated_at}


@app.patch("/api/me/journal/{entry_id}")
def update_journal_entry(entry_id: int, payload: JournalEntryRequest, user: StudentUser, db: Session = Depends(get_db)) -> dict:
    require_consent(db, user.id, ConsentPurpose.JOURNAL_LIFESTYLE)
    row = db.scalar(select(JournalEntry).where(JournalEntry.id == entry_id, JournalEntry.user_id == user.id))
    if row is None:
        raise HTTPException(status_code=404, detail="Journal entry not found.")
    row.content = payload.content
    db.commit()
    return {"id": row.id, "content": row.content, "created_at": row.created_at, "updated_at": row.updated_at}


@app.delete("/api/me/journal/{entry_id}", status_code=204, response_model=None)
def delete_journal_entry(entry_id: int, user: StudentUser, db: Session = Depends(get_db)) -> Response:
    lock_consent_owner(db, user.id)
    row = db.scalar(select(JournalEntry).where(JournalEntry.id == entry_id, JournalEntry.user_id == user.id))
    if row is None:
        raise HTTPException(status_code=404, detail="Journal entry not found.")
    db.delete(row)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get("/api/me/journal/deletion-index")
def journal_deletion_index(user: StudentUser, db: Session = Depends(get_db)) -> list[dict]:
    """Expose only IDs/timestamps required to delete owned entries."""
    lock_consent_owner(db, user.id)
    rows = db.scalars(select(JournalEntry).where(JournalEntry.user_id == user.id).order_by(JournalEntry.updated_at.desc())).all()
    return [{"id": row.id, "updated_at": row.updated_at} for row in rows]


def goal_progress(goal: WellbeingGoal, db: Session) -> float:
    since = rolling_window_start(
        db,
        FocusSession if goal.goal_type in {"focus_minutes", "focus_sessions"} else LifestyleLog,
        goal.user_id,
        FocusSession.started_at if goal.goal_type in {"focus_minutes", "focus_sessions"} else LifestyleLog.submitted_at,
        goal.period_days,
    )
    if goal.goal_type == "focus_minutes":
        return float(db.scalar(select(func.coalesce(func.sum(FocusSession.completed_minutes), 0)).where(FocusSession.user_id == goal.user_id, FocusSession.started_at >= since)) or 0)
    if goal.goal_type == "focus_sessions":
        return float(db.scalar(select(func.count(FocusSession.id)).where(FocusSession.user_id == goal.user_id, FocusSession.started_at >= since, FocusSession.completed_minutes > 0)) or 0)
    if goal.goal_type == "sleep_hours":
        values = db.scalars(select(LifestyleLog.sleep_hours).where(LifestyleLog.user_id == goal.user_id, LifestyleLog.submitted_at >= since)).all()
        return round(sum(values) / len(values), 2) if values else 0
    return 0


def serialize_goal(goal: WellbeingGoal, db: Session) -> dict:
    progress = goal_progress(goal, db)
    return {
        "id": goal.id,
        "goal_type": goal.goal_type,
        "title": goal.title,
        "target_value": goal.target_value,
        "unit": goal.unit,
        "period_days": goal.period_days,
        "is_active": goal.is_active,
        "progress_value": progress,
        "progress_percent": min(100, round((progress / goal.target_value) * 100)) if goal.target_value else 0,
        "completed": progress >= goal.target_value,
        "created_at": goal.created_at,
    }


@app.get("/api/me/goals")
def list_goals(user: StudentUser, db: Session = Depends(get_db)) -> list[dict]:
    require_consent(db, user.id, ConsentPurpose.JOURNAL_LIFESTYLE)
    goals = db.scalars(select(WellbeingGoal).where(WellbeingGoal.user_id == user.id, WellbeingGoal.is_active.is_(True)).order_by(WellbeingGoal.created_at.desc())).all()
    return [serialize_goal(goal, db) for goal in goals]


@app.post("/api/me/goals", status_code=201)
def create_goal(payload: GoalRequest, user: StudentUser, db: Session = Depends(get_db)) -> dict:
    require_consent(db, user.id, ConsentPurpose.JOURNAL_LIFESTYLE)
    goal = WellbeingGoal(user_id=user.id, **payload.model_dump())
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return serialize_goal(goal, db)


@app.patch("/api/me/goals/{goal_id}")
def update_goal(goal_id: int, payload: GoalRequest, user: StudentUser, db: Session = Depends(get_db)) -> dict:
    require_consent(db, user.id, ConsentPurpose.JOURNAL_LIFESTYLE)
    goal = db.scalar(select(WellbeingGoal).where(WellbeingGoal.id == goal_id, WellbeingGoal.user_id == user.id, WellbeingGoal.is_active.is_(True)))
    if goal is None:
        raise HTTPException(status_code=404, detail="Goal not found.")
    for key, value in payload.model_dump().items():
        setattr(goal, key, value)
    db.commit()
    return serialize_goal(goal, db)


@app.delete("/api/me/goals/{goal_id}", status_code=204, response_model=None)
def delete_goal(goal_id: int, user: StudentUser, db: Session = Depends(get_db)) -> Response:
    lock_consent_owner(db, user.id)
    goal = db.scalar(select(WellbeingGoal).where(WellbeingGoal.id == goal_id, WellbeingGoal.user_id == user.id))
    if goal is None:
        raise HTTPException(status_code=404, detail="Goal not found.")
    db.delete(goal)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get("/api/me/resources")
def support_resources(user: StudentUser) -> list[dict[str, str]]:
    return [
        {"title": "Campus counselling service", "description": "Contact the campus counselling team for confidential support."},
        {"title": "Immediate support", "description": settings.safety_helpline},
    ]


@app.get("/api/counselor/students")
def counselor_students(
    user: CounselorUser,
    db: Session = Depends(get_db),
    risk: str | None = Query(default=None),
) -> list[dict]:
    owner_ids = db.scalars(
        select(RiskPrediction.user_id)
        .join(CounselorStudentAssignment, CounselorStudentAssignment.student_id == RiskPrediction.user_id)
        .where(
            CounselorStudentAssignment.counselor_id == user.id,
            CounselorStudentAssignment.revoked_at.is_(None),
        )
        .distinct()
    ).all()
    lock_consent_owners(db, owner_ids)
    stmt = (
        select(RiskPrediction, User)
        .join(User, User.id == RiskPrediction.user_id)
        .join(CounselorStudentAssignment, CounselorStudentAssignment.student_id == User.id)
        .where(
            CounselorStudentAssignment.counselor_id == user.id,
            CounselorStudentAssignment.revoked_at.is_(None),
            User.is_active.is_(True),
        )
    )
    rows = db.execute(stmt.order_by(RiskPrediction.created_at.desc())).all()
    result = []
    model_status = model_safety_status(Path(settings.model_dir))
    for prediction, student in rows:
        if not counselor_assignment_is_active(db, user.id, student.id):
            continue
        if not prediction_is_currently_authorized(db, prediction, model_status):
            continue
        if risk and risk not in {prediction.stress_risk, prediction.anxiety_risk, prediction.depression_risk}:
            continue
        result.append({"student_id": pseudonym(student.id), "prediction_id": prediction.id, "stress_risk": prediction.stress_risk, "anxiety_risk": prediction.anxiety_risk, "depression_risk": prediction.depression_risk, "reviewed": prediction.reviewed_by_counselor, "created_at": prediction.created_at})
    return result


@app.get("/api/counselor/alerts")
def counselor_alerts(user: CounselorUser, db: Session = Depends(get_db)) -> list[dict]:
    owner_ids = db.scalars(
        select(Alert.user_id)
        .join(CounselorStudentAssignment, CounselorStudentAssignment.student_id == Alert.user_id)
        .where(
            Alert.resolved.is_(False),
            CounselorStudentAssignment.counselor_id == user.id,
            CounselorStudentAssignment.revoked_at.is_(None),
        )
        .distinct()
    ).all()
    lock_consent_owners(db, owner_ids)
    rows = db.scalars(
        select(Alert)
        .where(Alert.resolved.is_(False))
        .order_by(Alert.created_at.desc())
    ).all()
    result = []
    model_status = model_safety_status(Path(settings.model_dir))
    for alert in rows:
        if not counselor_assignment_is_active(db, user.id, alert.user_id):
            continue
        prediction = db.get(RiskPrediction, alert.prediction_id)
        if prediction is not None and prediction_is_currently_authorized(db, prediction, model_status):
            result.append({"id": alert.id, "student_id": pseudonym(alert.user_id), "priority": alert.priority, "reason": alert.reason, "created_at": alert.created_at})
    return result


@app.get("/api/counselor/students/{student_id}")
def counselor_student_detail(student_id: str, user: CounselorUser, db: Session = Depends(get_db)) -> dict:
    student = assigned_student_by_pseudonym(db, user.id, student_id)
    model_status = model_safety_status(Path(settings.model_dir))
    predictions = [row for row in db.scalars(select(RiskPrediction).where(RiskPrediction.user_id == student.id).order_by(RiskPrediction.created_at.desc())).all() if prediction_is_currently_authorized(db, row, model_status)]
    response = {"student_id": pseudonym(student.id), "predictions": [serialize_prediction(row) for row in predictions]}
    db.add(AuditLog(actor_id=user.id, action="view_individual_record", target_user_id=student.id))
    db.commit()
    return response


@app.post("/api/counselor/students/{student_id}/reveal")
def reveal_identity(student_id: str, user: CounselorUser, reason: str = Query(min_length=10, max_length=500), db: Session = Depends(get_db)) -> dict[str, str]:
    student = assigned_student_by_pseudonym(db, user.id, student_id)
    response = {"student_id": pseudonym(student.id), "full_name": student.full_name, "email": student.email}
    db.add(AuditLog(actor_id=user.id, action="reveal_identity", target_user_id=student.id, reason=reason))
    db.commit()
    return response


@app.post("/api/counselor/students/{student_id}/notes", status_code=201)
def add_case_note(student_id: str, payload: CaseNoteRequest, user: CounselorUser, db: Session = Depends(get_db)) -> dict[str, int]:
    student = assigned_student_by_pseudonym(db, user.id, student_id)
    note = CaseNote(student_id=student.id, counselor_id=user.id, note=payload.note)
    db.add(note)
    db.flush()
    note_id = note.id
    db.add(AuditLog(actor_id=user.id, action="add_case_note", target_user_id=student.id))
    db.commit()
    return {"id": note_id}


@app.post("/api/counselor/predictions/{prediction_id}/review")
def mark_reviewed(prediction_id: int, user: CounselorUser, db: Session = Depends(get_db)) -> dict[str, bool]:
    prediction = db.scalar(
        select(RiskPrediction)
        .join(CounselorStudentAssignment, CounselorStudentAssignment.student_id == RiskPrediction.user_id)
        .where(
            RiskPrediction.id == prediction_id,
            CounselorStudentAssignment.counselor_id == user.id,
            CounselorStudentAssignment.revoked_at.is_(None),
        )
    )
    if prediction is None:
        raise HTTPException(status_code=404, detail="Prediction not found.")
    require_counselor_student_access(db, user.id, prediction.user_id)
    model_status = model_safety_status(Path(settings.model_dir))
    if not prediction_is_currently_authorized(db, prediction, model_status):
        raise HTTPException(status_code=404, detail="Prediction not found.")
    prediction.reviewed_by_counselor = True
    db.add(AuditLog(actor_id=user.id, action="mark_prediction_reviewed", target_user_id=prediction.user_id))
    db.commit()
    return {"reviewed": True}


@app.get("/api/counselor/students/{student_id}/export")
def export_student_data(student_id: str, user: CounselorUser, db: Session = Depends(get_db)) -> StreamingResponse:
    student = assigned_student_by_pseudonym(db, user.id, student_id)
    rows = ["pseudonymous_student_id,stress_risk,anxiety_risk,depression_risk,reviewed"]
    model_status = model_safety_status(Path(settings.model_dir))
    for prediction in db.scalars(select(RiskPrediction).where(RiskPrediction.user_id == student.id).order_by(RiskPrediction.created_at)).all():
        if not prediction_is_currently_authorized(db, prediction, model_status):
            continue
        rows.append(",".join([pseudonym(student.id), prediction.stress_risk, prediction.anxiety_risk, prediction.depression_risk, str(prediction.reviewed_by_counselor)]))
    export_content = "\n".join(rows)
    db.add(AuditLog(actor_id=user.id, action="export_individual_record", target_user_id=student.id))
    db.commit()
    return StreamingResponse(iter([export_content]), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=student-risk-export.csv"})


@app.put("/api/admin/counselor-assignments")
def grant_counselor_student_access(
    payload: CounselorAssignmentRequest,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    """Grant one explicit counselor-to-student relationship; admins do not gain record access."""
    lock_consent_owner(db, payload.student_id)
    counselor = db.get(User, payload.counselor_id)
    student = db.get(User, payload.student_id)
    if counselor is None or counselor.role != "counselor" or not counselor.is_active:
        raise HTTPException(status_code=404, detail="Counselor not found.")
    if student is None or student.role != "student" or not student.is_active:
        raise HTTPException(status_code=404, detail="Student not found.")

    assignment = db.scalar(
        select(CounselorStudentAssignment).where(
            CounselorStudentAssignment.counselor_id == counselor.id,
            CounselorStudentAssignment.student_id == student.id,
        )
    )
    if assignment is not None and assignment.revoked_at is None:
        return {"assigned": True}

    now = utc_now()
    if assignment is None:
        assignment = CounselorStudentAssignment(
            counselor_id=counselor.id,
            student_id=student.id,
            assigned_by=user.id,
            assigned_at=now,
        )
        db.add(assignment)
    else:
        assignment.assigned_by = user.id
        assignment.assigned_at = now
        assignment.revoked_at = None
    db.add(AuditLog(
        actor_id=user.id,
        action="grant_counselor_student_access",
        target_user_id=student.id,
        reason=f"counselor_id={counselor.id}",
    ))
    db.commit()
    return {"assigned": True}


@app.delete("/api/admin/counselor-assignments/{counselor_id}/{student_id}")
def revoke_counselor_student_access(
    counselor_id: int,
    student_id: int,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    """Revoke one explicit grant without deleting its audit history."""
    lock_consent_owner(db, student_id)
    assignment = db.scalar(
        select(CounselorStudentAssignment).where(
            CounselorStudentAssignment.counselor_id == counselor_id,
            CounselorStudentAssignment.student_id == student_id,
        )
    )
    if assignment is None:
        raise HTTPException(status_code=404, detail="Assignment not found.")
    if assignment.revoked_at is None:
        assignment.revoked_at = utc_now()
        db.add(AuditLog(
            actor_id=user.id,
            action="revoke_counselor_student_access",
            target_user_id=student_id,
            reason=f"counselor_id={counselor_id}",
        ))
        db.commit()
    return {"assigned": False}


@app.get("/api/admin/users", response_model=list[UserResponse])
def admin_users(user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)) -> list[User]:
    return list(db.scalars(select(User).order_by(User.created_at)).all())


@app.patch("/api/admin/users/{user_id}/role")
def admin_set_role(user_id: int, role: str, user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)) -> dict[str, str]:
    if role not in {"student", "counselor", "admin"}:
        raise HTTPException(status_code=422, detail="Invalid role.")
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="User not found.")
    target.role = role
    db.commit()
    return {"role": role}


@app.patch("/api/admin/users/{user_id}/status")
def admin_set_status(user_id: int, is_active: bool, user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)) -> dict[str, bool]:
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="User not found.")
    target.is_active = is_active
    db.commit()
    return {"is_active": is_active}


@app.get("/api/admin/audit", response_model=None)
def admin_audit(user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)) -> list[AuditLog]:
    return list(db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc())).all())


@app.get("/api/admin/stats")
def admin_stats(user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)) -> dict:
    counts: dict[str, int] = {}
    authorized_users: set[int] = set()
    model_status = model_safety_status(Path(settings.model_dir))
    for prediction in db.scalars(select(RiskPrediction)).all():
        if prediction_is_currently_authorized(db, prediction, model_status):
            authorized_users.add(prediction.user_id)
            counts[prediction.stress_risk] = counts.get(prediction.stress_risk, 0) + 1
    return {"students_with_consent": len(authorized_users), "stress_risk_counts": counts}


@app.get("/api/admin/models", response_model=None)
def admin_models(user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)) -> list[ModelRegistry]:
    return list(db.scalars(select(ModelRegistry).order_by(ModelRegistry.version)).all())


@app.post("/api/admin/models/register", status_code=201)
def register_model(
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> dict[str, str | bool]:
    """Register only the configured, hash-verified, governance-approved bundle."""
    model_status = model_safety_status(Path(settings.model_dir))
    version = model_status.get("model_bundle")
    manifest_digest = model_status.get("manifest_sha256")
    if not model_status["individualized_predictions_allowed"] or not version or not manifest_digest:
        raise HTTPException(
            status_code=409,
            detail="Model registration is disabled until artifact provenance and independent governance approval are verified.",
        )
    model = db.get(ModelRegistry, version)
    if model is None:
        model = ModelRegistry(version=version, metrics={}, provenance_sha256=manifest_digest)
        db.add(model)
    else:
        model.provenance_sha256 = manifest_digest
        model.active = False
        model.activated_at = None
    audit(db, user, "register_model")
    return {"version": version, "registered": True, "active": False}


@app.post("/api/admin/models/{version}/activate")
def activate_model(version: str, user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)) -> dict[str, str]:
    model = db.get(ModelRegistry, version)
    if model is None:
        raise HTTPException(status_code=404, detail="Model version not found.")
    model_status = model_safety_status(Path(settings.model_dir))
    if (
        not model_status["individualized_predictions_allowed"]
        or model_status.get("model_bundle") != version
        or model.provenance_sha256 != model_status.get("manifest_sha256")
    ):
        raise HTTPException(
            status_code=409,
            detail="Model activation is disabled until artifact provenance and independent governance approval are verified.",
        )
    for candidate in db.scalars(select(ModelRegistry)).all():
        candidate.active = candidate.version == version
    model.activated_at = datetime.now(timezone.utc)
    db.commit()
    audit(db, user, "activate_model", None)
    return {"version": version}


@app.post("/api/admin/retention/run")
def run_retention(user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)) -> dict[str, int]:
    if settings.retention_months <= 0:
        audit(db, user, "retention_run", None)
        return {"deleted_records": 0}
    cutoff = datetime.now(timezone.utc) - timedelta(days=settings.retention_months * 30)
    deleted = 0
    for model in (RiskPrediction, SurveyResponse, LifestyleLog):
        deleted += db.query(model).filter(model.created_at < cutoff if model is RiskPrediction else model.submitted_at < cutoff).delete(synchronize_session=False)
    db.commit()
    audit(db, user, "retention_run", None)
    return {"deleted_records": deleted}


@app.delete("/api/me/data")
def delete_my_data(user: StudentUser, db: Session = Depends(get_db)) -> dict[str, bool]:
    lock_consent_owner(db, user.id)
    db.add(AuditLog(actor_id=user.id, action="delete_my_data", target_user_id=user.id))
    db.query(Alert).filter_by(user_id=user.id).delete()
    db.query(RefreshToken).filter_by(user_id=user.id).delete()
    db.query(PasswordResetToken).filter_by(user_id=user.id).delete()
    db.query(RiskPrediction).filter_by(user_id=user.id).delete()
    db.query(SurveyResponse).filter_by(user_id=user.id).delete()
    db.query(LifestyleLog).filter_by(user_id=user.id).delete()
    db.query(CaseNote).filter_by(student_id=user.id).delete()
    db.query(FocusSession).filter_by(user_id=user.id).delete()
    db.query(GuardianSettings).filter_by(user_id=user.id).delete()
    db.query(JournalEntry).filter_by(user_id=user.id).delete()
    db.query(WellbeingGoal).filter_by(user_id=user.id).delete()
    db.query(DistractionLog).filter_by(user_id=user.id).delete()
    db.query(DeviceUsageSummary).filter_by(user_id=user.id).delete()
    db.query(PlannerPreference).filter_by(user_id=user.id).delete()
    db.query(StudyTask).filter_by(user_id=user.id).delete()
    db.query(Consent).filter_by(user_id=user.id).delete()
    db.query(ConsentEvent).filter_by(user_id=user.id).delete()
    db.query(CounselorStudentAssignment).filter(
        CounselorStudentAssignment.student_id == user.id,
        CounselorStudentAssignment.revoked_at.is_(None),
    ).update({CounselorStudentAssignment.revoked_at: utc_now()}, synchronize_session=False)
    db.commit()
    return {"deleted": True}


project_path = Path(__file__).resolve().parents[2]
frontend_path = next((path for path in [project_path / "frontend-dist", project_path / "frontend" / "dist"] if path.is_dir()), None)
if frontend_path is not None:
    app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")
