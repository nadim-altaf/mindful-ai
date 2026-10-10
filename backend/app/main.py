"""FastAPI application for the student wellbeing decision-support platform."""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated

from fastapi import Body, Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import get_settings
from .database import Base, engine, get_db
from .deps import current_user, require_roles
from .models import Alert, AuditLog, CaseNote, Consent, LifestyleLog, ModelRegistry, PasswordResetToken, RefreshToken, RiskPrediction, SurveyResponse, User
from .schemas import (
    CaseNoteRequest,
    ConsentResponse,
    LegacyCheckInRequest,
    LifestyleRequest,
    LoginRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    PredictionResponse,
    RefreshResponse,
    RegisterRequest,
    SurveyRequest,
    TokenResponse,
    UserResponse,
)
from .security import create_access_token, hash_opaque_token, hash_password, new_opaque_token, verify_password
from .model import predict as legacy_predict
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import StreamingResponse
import structlog

settings = get_settings()
Base.metadata.create_all(bind=engine)
app = FastAPI(title="Mindful Campus API", version="1.0.0", description="Decision-support only; not a clinical assessment service.")
limiter = Limiter(key_func=get_remote_address, default_limits=["120/minute"])
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, lambda request, exc: Response("Rate limit exceeded.", status_code=429))
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
logger = structlog.get_logger()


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
        return response


app.add_middleware(SecurityHeadersMiddleware)

DbUser = Annotated[User, Depends(current_user)]


def pseudonym(user_id: int) -> str:
    digest = hashlib.sha256(f"{settings.pseudonym_salt}:{user_id}".encode()).hexdigest()
    return f"STU-{digest[:12].upper()}"


def active_consent(db: Session, user_id: int) -> Consent | None:
    return db.scalar(select(Consent).where(Consent.user_id == user_id, Consent.is_active.is_(True)))


def require_consent(db: Session, user_id: int) -> None:
    if active_consent(db, user_id) is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Active consent is required before storing data.")


def audit(db: Session, actor: User, action: str, target_user_id: int | None = None, reason: str | None = None) -> None:
    db.add(AuditLog(actor_id=actor.id, action=action, target_user_id=target_user_id, reason=reason))
    db.commit()


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "mindful-campus-api"}


@app.get("/api/ready")
def ready(db: Session = Depends(get_db)) -> dict[str, str]:
    db.execute(select(1))
    if not Path(settings.model_dir).exists():
        raise HTTPException(status_code=503, detail="ML artifacts are unavailable.")
    return {"status": "ready"}


@app.post("/api/predict")
def legacy_prediction(payload: LegacyCheckInRequest) -> dict:
    """Backward-compatible demo endpoint for the existing unauthenticated UI.

    New integrations must use the authenticated survey/lifestyle/prediction
    endpoints, which enforce consent and persist only approved records.
    """
    required = ("mood", "stress", "sleep", "connection", "habits")
    result = legacy_predict([getattr(payload, key) for key in required])
    return {
        "wellbeing_score": result.wellbeing_score,
        "risk_probability": result.risk_probability,
        "confidence": result.confidence,
        "contributions": result.contributions,
        "model": "scikit-learn logistic regression",
        "disclaimer": "Screening estimate only; not a clinical assessment.",
        "persisted": False,
    }


def issue_tokens(db: Session, user: User, response: Response) -> TokenResponse:
    refresh = new_opaque_token()
    db.add(RefreshToken(user_id=user.id, token_hash=hash_opaque_token(refresh), expires_at=datetime.now(timezone.utc).replace(microsecond=0) + timedelta(days=settings.refresh_token_days)))
    db.commit()
    response.set_cookie("mindful_refresh", refresh, httponly=True, secure=settings.database_url.startswith("postgresql"), samesite="lax", max_age=settings.refresh_token_days * 86400)
    return TokenResponse(access_token=create_access_token(str(user.id), user.role), role=user.role)


def authenticate_user(db: Session, email: str, password: str) -> User:
    """Authenticate credentials for both JSON and OAuth2 form login flows."""
    user = db.scalar(select(User).where(User.email == email.lower()))
    now = utc_now()
    if user is not None and user.locked_until is not None and user.locked_until.replace(tzinfo=timezone.utc) > now:
        raise HTTPException(status_code=429, detail="Account temporarily locked. Try again later.")
    if user is None or not verify_password(password, user.password_hash):
        if user is not None:
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= settings.login_max_failures:
                user.locked_until = now + timedelta(minutes=settings.login_lockout_minutes)
                user.failed_login_attempts = 0
            db.commit()
        raise HTTPException(status_code=401, detail="Incorrect email or password.")
    user.failed_login_attempts = 0
    user.locked_until = None
    db.commit()
    return user


@app.post("/api/auth/register", response_model=TokenResponse, status_code=201)
@limiter.limit("10/minute")
def register(request: Request, payload: Annotated[RegisterRequest, Body()], response: Response, db: Session = Depends(get_db)) -> TokenResponse:
    if db.scalar(select(User).where(User.email == payload.email.lower())):
        raise HTTPException(status_code=409, detail="Email is already registered.")
    # Public registration cannot self-assign privileged roles.
    role = payload.role if payload.role == "student" else "student"
    user = User(email=payload.email.lower(), password_hash=hash_password(payload.password), full_name=payload.full_name, role=role)
    db.add(user)
    db.commit()
    db.refresh(user)
    return issue_tokens(db, user, response)


@app.post("/api/auth/login", response_model=TokenResponse)
@limiter.limit("10/minute")
def login(request: Request, payload: Annotated[LoginRequest, Body()], response: Response, db: Session = Depends(get_db)) -> TokenResponse:
    user = authenticate_user(db, payload.email, payload.password)
    return issue_tokens(db, user, response)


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
    user = authenticate_user(db, form_data.username, form_data.password)
    return issue_tokens(db, user, response)


@app.post("/api/auth/refresh", response_model=RefreshResponse)
def refresh(request: Request, response: Response, db: Session = Depends(get_db)) -> RefreshResponse:
    raw = request.cookies.get("mindful_refresh")
    if not raw:
        raise HTTPException(status_code=401, detail="Refresh token is required.")
    token = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_opaque_token(raw), RefreshToken.revoked_at.is_(None)))
    if token is None or is_expired(token.expires_at):
        raise HTTPException(status_code=401, detail="Refresh token is invalid or expired.")
    token.revoked_at = datetime.now(timezone.utc)
    user = db.get(User, token.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="User is inactive or missing.")
    issued = issue_tokens(db, user, response)
    return RefreshResponse(access_token=issued.access_token, role=issued.role)


@app.post("/api/auth/logout", status_code=204, response_model=None)
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> Response:
    raw = request.cookies.get("mindful_refresh")
    if raw:
        token = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_opaque_token(raw)))
        if token:
            token.revoked_at = datetime.now(timezone.utc)
            db.commit()
    response.delete_cookie("mindful_refresh")
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@app.post("/api/auth/password-reset/request")
def request_password_reset(payload: PasswordResetRequest, db: Session = Depends(get_db)) -> dict[str, str]:
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user:
        raw = new_opaque_token()
        db.add(PasswordResetToken(user_id=user.id, token_hash=hash_opaque_token(raw), expires_at=datetime.now(timezone.utc) + timedelta(minutes=settings.password_reset_minutes)))
        db.commit()
        logger.info("password_reset_requested", email=user.email, reset_token=raw)
    return {"message": "If the account exists, reset instructions were sent."}


@app.post("/api/auth/password-reset/confirm")
def confirm_password_reset(payload: PasswordResetConfirm, db: Session = Depends(get_db)) -> dict[str, str]:
    reset = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_opaque_token(payload.token), PasswordResetToken.used_at.is_(None)))
    if reset is None or is_expired(reset.expires_at):
        raise HTTPException(status_code=400, detail="Reset token is invalid or expired.")
    user = db.get(User, reset.user_id)
    user.password_hash = hash_password(payload.new_password)
    reset.used_at = datetime.now(timezone.utc)
    db.commit()
    return {"message": "Password updated."}


@app.post("/api/consent", response_model=ConsentResponse)
def give_consent(user: DbUser, db: Session = Depends(get_db)) -> ConsentResponse:
    consent = db.scalar(select(Consent).where(Consent.user_id == user.id))
    if consent is None:
        consent = Consent(user_id=user.id, is_active=True, version=settings.consent_version)
        db.add(consent)
    else:
        consent.is_active = True
        consent.version = settings.consent_version
        consent.withdrawn_at = None
    db.commit()
    return ConsentResponse(consent_given=True)


@app.delete("/api/consent", response_model=ConsentResponse)
def withdraw_consent(user: DbUser, db: Session = Depends(get_db)) -> ConsentResponse:
    consent = db.scalar(select(Consent).where(Consent.user_id == user.id))
    if consent:
        consent.is_active = False
        consent.withdrawn_at = datetime.now(timezone.utc)
        db.commit()
    return ConsentResponse(consent_given=False)


@app.post("/api/surveys")
def submit_survey(payload: SurveyRequest, user: DbUser, db: Session = Depends(get_db)) -> dict[str, int]:
    require_consent(db, user.id)
    survey = SurveyResponse(user_id=user.id, **payload.model_dump())
    db.add(survey)
    db.commit()
    return {"id": survey.id}


@app.post("/api/lifestyle")
def submit_lifestyle(payload: LifestyleRequest, user: DbUser, db: Session = Depends(get_db)) -> dict[str, int]:
    require_consent(db, user.id)
    lifestyle = LifestyleLog(user_id=user.id, **payload.model_dump())
    db.add(lifestyle)
    db.commit()
    return {"id": lifestyle.id}


def latest_inputs(db: Session, user_id: int) -> dict:
    survey = db.scalar(select(SurveyResponse).where(SurveyResponse.user_id == user_id).order_by(SurveyResponse.submitted_at.desc()))
    lifestyle = db.scalar(select(LifestyleLog).where(LifestyleLog.user_id == user_id).order_by(LifestyleLog.submitted_at.desc()))
    if survey is None or lifestyle is None:
        raise HTTPException(status_code=400, detail="Submit both a survey and lifestyle record first.")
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
        return predict_student(inputs, model_dir=Path(settings.model_dir))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail="Trained ML artifacts are unavailable.") from exc


@app.post("/api/predictions/run", response_model=PredictionResponse)
def run_prediction(user: DbUser, db: Session = Depends(get_db)) -> dict:
    require_consent(db, user.id)
    inputs = latest_inputs(db, user.id)
    result = run_ml(inputs)
    prediction = RiskPrediction(
        user_id=user.id,
        stress_risk=result["stress_risk"]["risk_level"],
        anxiety_risk=result["anxiety_risk"]["risk_level"],
        depression_risk=result["depression_risk"]["risk_level"],
        confidence={key: value["confidence"] for key, value in result.items()},
        top_factors={key: value["top_factors"] for key, value in result.items()},
    )
    db.add(prediction)
    db.commit()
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
def my_summary(user: DbUser, db: Session = Depends(get_db)) -> dict:
    require_consent(db, user.id)
    latest = db.scalar(select(RiskPrediction).where(RiskPrediction.user_id == user.id).order_by(RiskPrediction.created_at.desc()))
    return {"student_id": pseudonym(user.id), "latest_prediction": latest}


@app.get("/api/me/history", response_model=None)
def my_history(user: DbUser, db: Session = Depends(get_db)) -> dict:
    require_consent(db, user.id)
    return {
        "predictions": list(db.scalars(select(RiskPrediction).where(RiskPrediction.user_id == user.id).order_by(RiskPrediction.created_at.desc())).all()),
        "surveys": list(db.scalars(select(SurveyResponse).where(SurveyResponse.user_id == user.id).order_by(SurveyResponse.submitted_at.desc())).all()),
        "lifestyle": list(db.scalars(select(LifestyleLog).where(LifestyleLog.user_id == user.id).order_by(LifestyleLog.submitted_at.desc())).all()),
    }


@app.get("/api/me/resources")
def support_resources(user: DbUser) -> list[dict[str, str]]:
    return [
        {"title": "Campus counselling service", "description": "Contact the campus counselling team for confidential support."},
        {"title": "Immediate support", "description": settings.safety_helpline},
    ]


@app.get("/api/counselor/students")
def counselor_students(
    user: User = Depends(require_roles("counselor", "admin")),
    db: Session = Depends(get_db),
    risk: str | None = Query(default=None),
) -> list[dict]:
    stmt = select(RiskPrediction, User).join(User, User.id == RiskPrediction.user_id).join(Consent, Consent.user_id == User.id).where(Consent.is_active.is_(True))
    rows = db.execute(stmt.order_by(RiskPrediction.created_at.desc())).all()
    result = []
    for prediction, student in rows:
        if risk and risk not in {prediction.stress_risk, prediction.anxiety_risk, prediction.depression_risk}:
            continue
        result.append({"student_id": pseudonym(student.id), "prediction_id": prediction.id, "stress_risk": prediction.stress_risk, "anxiety_risk": prediction.anxiety_risk, "depression_risk": prediction.depression_risk, "reviewed": prediction.reviewed_by_counselor, "created_at": prediction.created_at})
    return result


@app.get("/api/counselor/alerts")
def counselor_alerts(user: User = Depends(require_roles("counselor", "admin")), db: Session = Depends(get_db)) -> list[dict]:
    rows = db.scalars(select(Alert).where(Alert.resolved.is_(False)).order_by(Alert.created_at.desc())).all()
    return [{"id": alert.id, "student_id": pseudonym(alert.user_id), "priority": alert.priority, "reason": alert.reason, "created_at": alert.created_at} for alert in rows]


@app.get("/api/counselor/students/{student_id}")
def counselor_student_detail(student_id: str, user: User = Depends(require_roles("counselor", "admin")), db: Session = Depends(get_db)) -> dict:
    student = db.get(User, int(student_id)) if student_id.isdigit() else next(
        (candidate for candidate in db.scalars(select(User).where(User.role == "student")).all() if pseudonym(candidate.id) == student_id),
        None,
    )
    if student is None or student.role != "student":
        raise HTTPException(status_code=404, detail="Student not found.")
    audit(db, user, "view_individual_record", student.id)
    predictions = db.scalars(select(RiskPrediction).where(RiskPrediction.user_id == student.id).order_by(RiskPrediction.created_at.desc())).all()
    return {"student_id": pseudonym(student.id), "predictions": predictions}


@app.post("/api/counselor/students/{student_id}/reveal")
def reveal_identity(student_id: str, reason: str = Query(min_length=10, max_length=500), user: User = Depends(require_roles("counselor", "admin")), db: Session = Depends(get_db)) -> dict[str, str]:
    student = db.get(User, int(student_id)) if student_id.isdigit() else next(
        (candidate for candidate in db.scalars(select(User).where(User.role == "student")).all() if pseudonym(candidate.id) == student_id),
        None,
    )
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found.")
    audit(db, user, "reveal_identity", student.id, reason)
    return {"student_id": pseudonym(student.id), "full_name": student.full_name, "email": student.email}


@app.post("/api/counselor/students/{student_id}/notes", status_code=201)
def add_case_note(student_id: str, payload: CaseNoteRequest, user: User = Depends(require_roles("counselor", "admin")), db: Session = Depends(get_db)) -> dict[str, int]:
    student = db.get(User, int(student_id)) if student_id.isdigit() else next(
        (candidate for candidate in db.scalars(select(User).where(User.role == "student")).all() if pseudonym(candidate.id) == student_id),
        None,
    )
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found.")
    db.add(CaseNote(student_id=student.id, counselor_id=user.id, note=payload.note))
    db.commit()
    audit(db, user, "add_case_note", student.id)
    return {"id": db.scalar(select(func.max(CaseNote.id)))}


@app.post("/api/counselor/predictions/{prediction_id}/review")
def mark_reviewed(prediction_id: int, user: User = Depends(require_roles("counselor", "admin")), db: Session = Depends(get_db)) -> dict[str, bool]:
    prediction = db.get(RiskPrediction, prediction_id)
    if prediction is None:
        raise HTTPException(status_code=404, detail="Prediction not found.")
    prediction.reviewed_by_counselor = True
    db.commit()
    audit(db, user, "mark_prediction_reviewed", prediction.user_id)
    return {"reviewed": True}


@app.get("/api/counselor/students/{student_id}/export")
def export_student_data(student_id: str, user: User = Depends(require_roles("counselor", "admin")), db: Session = Depends(get_db)) -> StreamingResponse:
    student = db.get(User, int(student_id)) if student_id.isdigit() else next(
        (candidate for candidate in db.scalars(select(User).where(User.role == "student")).all() if pseudonym(candidate.id) == student_id), None)
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found.")
    audit(db, user, "export_individual_record", student.id)
    rows = ["pseudonymous_student_id,stress_risk,anxiety_risk,depression_risk,reviewed"]
    for prediction in db.scalars(select(RiskPrediction).where(RiskPrediction.user_id == student.id).order_by(RiskPrediction.created_at)).all():
        rows.append(",".join([pseudonym(student.id), prediction.stress_risk, prediction.anxiety_risk, prediction.depression_risk, str(prediction.reviewed_by_counselor)]))
    return StreamingResponse(iter(["\n".join(rows)]), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=student-risk-export.csv"})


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
    counts = db.execute(select(RiskPrediction.stress_risk, func.count()).group_by(RiskPrediction.stress_risk)).all()
    return {"students_with_consent": db.scalar(select(func.count()).select_from(Consent).where(Consent.is_active.is_(True))), "stress_risk_counts": {str(level): count for level, count in counts}}


@app.get("/api/admin/models", response_model=None)
def admin_models(user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)) -> list[ModelRegistry]:
    return list(db.scalars(select(ModelRegistry).order_by(ModelRegistry.version)).all())


@app.post("/api/admin/models/{version}/activate")
def activate_model(version: str, user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)) -> dict[str, str]:
    model = db.get(ModelRegistry, version)
    if model is None:
        raise HTTPException(status_code=404, detail="Model version not found.")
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
def delete_my_data(user: DbUser, db: Session = Depends(get_db)) -> dict[str, bool]:
    audit(db, user, "delete_my_data", user.id)
    db.query(Alert).filter_by(user_id=user.id).delete()
    db.query(RefreshToken).filter_by(user_id=user.id).delete()
    db.query(PasswordResetToken).filter_by(user_id=user.id).delete()
    db.query(RiskPrediction).filter_by(user_id=user.id).delete()
    db.query(SurveyResponse).filter_by(user_id=user.id).delete()
    db.query(LifestyleLog).filter_by(user_id=user.id).delete()
    db.query(CaseNote).filter_by(student_id=user.id).delete()
    db.query(Consent).filter_by(user_id=user.id).delete()
    db.commit()
    return {"deleted": True}


project_path = Path(__file__).resolve().parents[2]
frontend_path = next((path for path in [project_path / "frontend-dist", project_path / "frontend" / "dist", project_path] if path.exists()), project_path)
app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")
