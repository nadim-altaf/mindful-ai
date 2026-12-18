from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event
from time import sleep

from fastapi import HTTPException, Request
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from backend.app.models import (
    Alert,
    AuditLog,
    CaseNote,
    Consent,
    ConsentEvent,
    CounselorStudentAssignment,
    DeviceUsageSummary,
    DistractionLog,
    FocusSession,
    GuardianSettings,
    JournalEntry,
    LifestyleLog,
    ModelRegistry,
    PasswordResetToken,
    PlannerPreference,
    RefreshToken,
    RiskPrediction,
    StudyTask,
    SurveyResponse,
    User,
    WellbeingGoal,
)
from backend.app.security import create_access_token, hash_opaque_token, hash_password, new_opaque_token, verify_password
from backend.app.schemas import PasswordResetConfirm
import backend.app.main as main_module
from backend.app.database import Base, configure_sqlite_foreign_keys, get_db

TEST_MODEL_VERSION = "model_v1"
TEST_MODEL_PROVENANCE_HASH = "a" * 64


def approved_test_model_status(_path):
    return {
        "status": "approved_individual_support",
        "individualized_predictions_allowed": True,
        "model_bundle": TEST_MODEL_VERSION,
        "manifest_sha256": TEST_MODEL_PROVENANCE_HASH,
    }


def active_test_model():
    return ModelRegistry(
        version=TEST_MODEL_VERSION,
        metrics={},
        active=True,
        provenance_sha256=TEST_MODEL_PROVENANCE_HASH,
    )


def register(client, email="student@example.com", role="student"):
    response = client.post("/api/auth/register", json={"email": email, "password": "password123", "full_name": "Test User", "role": role})
    assert response.status_code == 201
    return response.json()["access_token"]


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def access_for(session, user):
    family_id = new_opaque_token()
    session.add(RefreshToken(
        user_id=user.id,
        token_hash=hash_opaque_token(new_opaque_token()),
        family_id=family_id,
        expires_at=datetime.now(timezone.utc) + timedelta(days=1),
    ))
    session.commit()
    return create_access_token(str(user.id), user.role, family_id)


def grant_all(client, headers):
    return client.put("/api/consent", headers=headers, json={"purposes": {
        "wellbeing_assessments": True,
        "device_usage": True,
        "journal_lifestyle": True,
        "cloud_companion": True,
    }})


def request_prediction(client, headers, survey_id, lifestyle_id):
    return client.post(
        "/api/predictions/run",
        headers=headers,
        json={"survey_id": survey_id, "lifestyle_id": lifestyle_id},
    )


def submit_check_in_records(client, headers, survey, lifestyle):
    survey_response = client.post("/api/surveys", headers=headers, json=survey)
    lifestyle_response = client.post("/api/lifestyle", headers=headers, json=lifestyle)
    assert survey_response.status_code == lifestyle_response.status_code == 200
    return survey_response.json()["id"], lifestyle_response.json()["id"]


def test_registration_login_and_role_restriction(client):
    token = register(client)
    login = client.post("/api/auth/login", json={"email": "student@example.com", "password": "password123"})
    assert login.status_code == 200
    assert client.get("/api/counselor/students", headers=auth(token)).status_code == 403


def test_locked_and_unknown_accounts_share_generic_login_failure(client):
    register(client, "lockout@example.com")
    unknown = client.post("/api/auth/login", json={"email": "unknown@example.com", "password": "wrong-password"})
    for _ in range(main_module.settings.login_max_failures):
        locked = client.post("/api/auth/login", json={"email": "lockout@example.com", "password": "wrong-password"})
    locked_correct_password = client.post("/api/auth/login", json={
        "email": "lockout@example.com", "password": "password123",
    })
    assert unknown.status_code == locked.status_code == locked_correct_password.status_code == 401
    assert unknown.json() == locked.json() == locked_correct_password.json()


def test_inactive_account_cannot_start_a_new_session(client):
    with client.session_factory() as session:
        user = User(
            email="inactive@example.com",
            password_hash=hash_password("password123"),
            full_name="Inactive User",
            is_active=False,
        )
        session.add(user)
        session.commit()
    response = client.post("/api/auth/login", json={"email": "inactive@example.com", "password": "password123"})
    assert response.status_code == 401
    assert response.json() == {"detail": "Incorrect email or password."}


def test_swagger_oauth2_form_login_and_protected_endpoint(client):
    register(client)
    form_login = client.post(
        "/api/auth/token",
        data={"username": "student@example.com", "password": "password123"},
    )
    assert form_login.status_code == 200
    oauth_token = form_login.json()["access_token"]
    assert oauth_token
    assert client.post("/api/predictions/run", json={"survey_id": 1, "lifestyle_id": 1}).status_code == 401
    headers = auth(oauth_token)
    assert grant_all(client, headers).status_code == 200
    survey_response = client.post(
        "/api/surveys",
        json={"phq9_total": 4, "gad7_total": 3, "phq9_item_9": 0},
        headers=headers,
    )
    assert survey_response.status_code == 200
    lifestyle_response = client.post(
        "/api/lifestyle",
        json={
            "sleep_hours": 7,
            "social_activity_per_week": 2,
            "attendance_percentage": 80,
            "gpa_trend": "stable",
            "stress_level": 3,
            "year_of_study": 2,
        },
        headers=headers,
    )
    assert lifestyle_response.status_code == 200
    blocked = request_prediction(client, headers, survey_response.json()["id"], lifestyle_response.json()["id"])
    assert blocked.status_code == 503
    assert "provenance" in blocked.json()["detail"] or "demo-only" in blocked.json()["detail"]
    summary = client.get("/api/me/summary", headers=headers)
    assert summary.status_code == 200
    assert summary.json()["latest_prediction"] is None
    assert summary.json()["prediction_availability"]["individualized_predictions_allowed"] is False
    assert summary.json()["latest_self_reported_screening"] == {
        "phq9_total": 4,
        "gad7_total": 3,
        "submitted_at": summary.json()["latest_self_reported_screening"]["submitted_at"],
    }
    assert summary.json()["changes"]["available"] is False


def test_summary_reports_real_changes_after_second_checkin(client):
    token = register(client)
    headers = auth(token)
    assert grant_all(client, headers).status_code == 200
    survey = {"phq9_total": 4, "gad7_total": 3, "phq9_item_9": 0}
    lifestyle = {
        "sleep_hours": 7,
        "social_activity_per_week": 2,
        "attendance_percentage": 80,
        "gpa_trend": "stable",
        "stress_level": 3,
        "year_of_study": 2,
    }
    first_survey_id, first_lifestyle_id = submit_check_in_records(client, headers, survey, lifestyle)
    assert request_prediction(client, headers, first_survey_id, first_lifestyle_id).status_code == 503
    survey["phq9_total"] = 10
    lifestyle["sleep_hours"] = 5
    lifestyle["stress_level"] = 5
    second_survey_id, second_lifestyle_id = submit_check_in_records(client, headers, survey, lifestyle)
    assert request_prediction(client, headers, second_survey_id, second_lifestyle_id).status_code == 503
    summary = client.get("/api/me/summary", headers=headers)
    assert summary.status_code == 200
    changes = summary.json()["changes"]
    assert changes["available"] is True
    values = {item["name"]: item for item in changes["reported_inputs"]}
    assert values["PHQ-9 symptom score"]["delta"] == 6
    assert values["Sleep hours"]["delta"] == -2


def test_intelligence_endpoint_describes_consent_scoped_patterns(client):
    token = register(client)
    headers = auth(token)
    assert client.get("/api/me/intelligence", headers=headers).status_code == 403
    assert grant_all(client, headers).status_code == 200
    assert client.post("/api/surveys", json={"phq9_total": 4, "gad7_total": 3, "phq9_item_9": 0}, headers=headers).status_code == 200
    assert client.post("/api/lifestyle", json={
        "sleep_hours": 7,
        "social_activity_per_week": 2,
        "attendance_percentage": 80,
        "gpa_trend": "stable",
        "stress_level": 3,
        "year_of_study": 2,
    }, headers=headers).status_code == 200
    response = client.get("/api/me/intelligence", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["available"] is True
    assert body["limitations"]
    assert all("diagnos" not in suggestion["message"].lower() for suggestion in body["suggestions"])


def test_swagger_oauth2_form_login_rejects_invalid_credentials(client):
    register(client)
    response = client.post(
        "/api/auth/token",
        data={"username": "student@example.com", "password": "wrong-password"},
    )
    assert response.status_code == 401


def test_mobile_refresh_rotates_and_mobile_logout_revokes_token(client):
    login = client.post("/api/auth/register", json={
        "email": "mobile@example.com",
        "password": "password123",
        "full_name": "Mobile User",
    })
    assert login.status_code == 201
    mobile_login = client.post("/api/auth/mobile/login", json={
        "email": "mobile@example.com",
        "password": "password123",
    })
    assert mobile_login.status_code == 200
    raw_refresh = mobile_login.json()["refresh_token"]

    rotated = client.post(
        "/api/auth/mobile/refresh",
        json={"refresh_token": raw_refresh},
    )
    assert rotated.status_code == 200
    body = rotated.json()
    assert body["access_token"]
    assert body["refresh_token"] != raw_refresh
    assert client.post(
        "/api/auth/mobile/refresh",
        json={"refresh_token": raw_refresh},
    ).status_code == 401
    assert client.post(
        "/api/auth/mobile/logout",
        json={"refresh_token": body["refresh_token"]},
    ).status_code == 204
    assert client.get("/api/me/privacy", headers=auth(body["access_token"])).status_code == 401
    assert client.post(
        "/api/auth/mobile/refresh",
        json={"refresh_token": body["refresh_token"]},
    ).status_code == 401


def test_mobile_registration_issues_one_native_session_without_browser_cookie(client):
    response = client.post("/api/auth/mobile/register", json={
        "email": "native@example.com",
        "password": "secure-password-123",
        "full_name": "Native User",
    })
    assert response.status_code == 201
    assert response.json()["access_token"]
    assert response.json()["refresh_token"]
    assert "mindful_refresh" not in response.headers.get("set-cookie", "")
    with client.session_factory() as session:
        user_id = session.scalar(select(User.id).where(User.email == "native@example.com"))
        sessions = session.scalars(select(RefreshToken).where(RefreshToken.user_id == user_id)).all()
        assert len(sessions) == 1
        assert sessions[0].family_id


def test_cookie_logout_revokes_refresh_family_and_active_access_tokens(client):
    registration = client.post("/api/auth/register", json={
        "email": "web-session@example.com",
        "password": "secure-password-123",
        "full_name": "Web Session",
    })
    assert registration.status_code == 201
    assert "httponly" in registration.headers["set-cookie"].lower()
    logout = client.post("/api/auth/logout")
    assert logout.status_code == 204
    assert client.get(
        "/api/me/privacy",
        headers=auth(registration.json()["access_token"]),
    ).status_code == 401
    assert client.post("/api/auth/refresh").status_code == 401


def test_refresh_token_rotation_is_atomic_under_concurrent_requests(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'refresh-race.db'}",
        connect_args={"check_same_thread": False, "timeout": 5},
    )
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    raw = new_opaque_token()
    family_id = new_opaque_token()
    with sessions() as setup:
        user = User(
            email="refresh-race@example.com",
            password_hash=hash_password("secure-password-123"),
            full_name="Refresh Race",
        )
        setup.add(user)
        setup.commit()
        user_id = user.id
        setup.add(RefreshToken(
            user_id=user_id,
            token_hash=hash_opaque_token(raw),
            family_id=family_id,
            expires_at=datetime.now(timezone.utc) + timedelta(days=1),
        ))
        setup.commit()

    start = Barrier(2)

    def rotate():
        start.wait(timeout=5)
        with sessions() as session:
            try:
                return main_module.rotate_refresh_token(raw, session)[1]
            except HTTPException:
                return 401

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = [pool.submit(rotate), pool.submit(rotate)]
        results = [future.result(timeout=10) for future in outcomes]
    assert sum(isinstance(result, str) for result in results) == 1
    assert 401 in results
    with sessions() as session:
        active = session.scalars(select(RefreshToken).where(
            RefreshToken.user_id == user_id,
            RefreshToken.family_id == family_id,
            RefreshToken.revoked_at.is_(None),
        )).all()
        assert len(active) == 1
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_password_reset_token_can_be_consumed_only_once_concurrently(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'password-reset-race.db'}",
        connect_args={"check_same_thread": False, "timeout": 5},
    )
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    raw = new_opaque_token()
    with sessions() as setup:
        user = User(
            email="reset-race@example.com",
            password_hash=hash_password("original-password-123"),
            full_name="Reset Race",
        )
        setup.add(user)
        setup.commit()
        user_id = user.id
        setup.add(PasswordResetToken(
            user_id=user_id,
            token_hash=hash_opaque_token(raw),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
        ))
        setup.commit()

    start = Barrier(2)

    def confirm(password):
        start.wait(timeout=5)
        with sessions() as session:
            try:
                main_module.confirm_password_reset(
                    Request({
                        "type": "http",
                        "method": "POST",
                        "scheme": "http",
                        "server": ("testserver", 80),
                        "client": ("127.0.0.1", 12345),
                        "path": "/api/auth/password-reset/confirm",
                        "root_path": "",
                        "query_string": b"",
                        "headers": [],
                    }),
                    PasswordResetConfirm(token=raw, new_password=password),
                    session,
                )
                return "success"
            except HTTPException as exc:
                return exc.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = [
            pool.submit(confirm, "new-password-111"),
            pool.submit(confirm, "new-password-222"),
        ]
        outcomes = [future.result(timeout=10) for future in results]
    assert outcomes.count("success") == 1
    assert outcomes.count(400) == 1
    with sessions() as session:
        stored_hash = session.scalar(select(User.password_hash).where(User.id == user_id))
        assert sum(verify_password(password, stored_hash) for password in ("new-password-111", "new-password-222")) == 1
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_consent_rule_does_not_save_survey(client):
    token = register(client)
    survey = {"phq9_total": 4, "gad7_total": 3, "phq9_item_9": 0}
    response = client.post("/api/surveys", json=survey, headers=auth(token))
    assert response.status_code == 403
    grant_all(client, auth(token))
    saved = client.post("/api/surveys", json=survey, headers=auth(token))
    assert saved.status_code == 200
    client.delete("/api/consent", headers=auth(token))
    assert client.post("/api/surveys", json=survey, headers=auth(token)).status_code == 403


def test_consent_choices_are_independent_and_protected_routes_match_their_purpose(client):
    headers = auth(register(client))
    choices = {
        "wellbeing_assessments": True,
        "device_usage": False,
        "journal_lifestyle": False,
        "cloud_companion": False,
    }
    response = client.put("/api/consent", headers=headers, json={"purposes": choices})
    assert response.status_code == 200
    assert response.json()["purposes"]["wellbeing_assessments"]["granted"] is True
    assert response.json()["purposes"]["device_usage"]["granted"] is False

    survey = {"phq9_total": 4, "gad7_total": 3, "phq9_item_9": 0}
    usage = {
        "captured_at": "2026-11-03T10:00:00Z",
        "total_minutes": 10,
        "social_minutes": 5,
        "app_breakdown": {"com.example.video": 5},
    }
    assert client.post("/api/surveys", json=survey, headers=headers).status_code == 200
    assert client.post("/api/me/device-usage", json=usage, headers=headers).status_code == 403
    assert client.post("/api/me/journal", json={"content": "Private"}, headers=headers).status_code == 403
    assert client.post("/api/me/assistant", json={"message": "I feel stressed"}, headers=headers).status_code == 403

    assert client.patch("/api/consent/device_usage", headers=headers, json={"granted": True}).status_code == 200
    assert client.post("/api/me/device-usage", json=usage, headers=headers).status_code == 201
    assert client.delete("/api/consent/device_usage", headers=headers).status_code == 200
    assert client.post("/api/me/device-usage", json=usage, headers=headers).status_code == 403
    assert client.post("/api/surveys", json=survey, headers=headers).status_code == 200

    assert client.patch("/api/consent/cloud_companion", headers=headers, json={"granted": True}).status_code == 200
    assert client.post("/api/me/assistant", json={"message": "I feel stressed"}, headers=headers).status_code == 200
    assert client.delete("/api/consent", headers=headers).status_code == 200
    final_status = client.get("/api/consent", headers=headers).json()["purposes"]
    assert all(state["granted"] is False for state in final_status.values())


def test_journal_lifestyle_purpose_is_independently_grantable(client):
    headers = auth(register(client))
    choices = {
        "wellbeing_assessments": False,
        "device_usage": False,
        "journal_lifestyle": True,
        "cloud_companion": False,
    }
    assert client.put("/api/consent", headers=headers, json={"purposes": choices}).status_code == 200
    assert client.post("/api/me/journal", json={"content": "Private"}, headers=headers).status_code == 201
    assert client.post("/api/surveys", json={"phq9_total": 4, "gad7_total": 3, "phq9_item_9": 0}, headers=headers).status_code == 403
    assert client.post("/api/me/assistant", json={"message": "Hello"}, headers=headers).status_code == 403


def test_protected_purpose_endpoint_matrix_rejects_when_off(client):
    headers = auth(register(client))
    survey = {"phq9_total": 4, "gad7_total": 3, "phq9_item_9": 0}
    usage = {"captured_at": "2026-11-17T10:00:00Z", "total_minutes": 4, "social_minutes": 2, "app_breakdown": {}}
    lifestyle = {"sleep_hours": 7, "social_activity_per_week": 2, "attendance_percentage": 80, "gpa_trend": "stable", "stress_level": 3, "year_of_study": 2}
    task = {"title": "Study", "estimated_minutes": 30, "priority": "medium", "status": "pending"}
    goal = {"goal_type": "focus_minutes", "title": "Focus", "target_value": 60, "unit": "minutes", "period_days": 7}
    settings = {"social_limit_minutes": 120, "warning_threshold_percent": 80, "limit_reminders_enabled": True, "break_reminders_enabled": True, "focus_goal_minutes": 60, "screen_goal_minutes": 120, "sleep_goal_hours": 8, "break_goal_minutes": 30}
    focus = {"started_at": "2026-11-17T10:00:00Z", "ended_at": "2026-11-17T10:30:00Z", "planned_minutes": 30, "completed_minutes": 30}
    preferences = {"available_start": "09:00", "available_end": "17:00", "break_minutes": 10, "commitments": []}
    for method, path, body in [
        ("post", "/api/surveys", survey), ("post", "/api/predict", {"mood": 3, "stress": 2, "sleep": 2, "connection": 2, "habits": 2}),
        ("post", "/api/lifestyle", lifestyle), ("post", "/api/predictions/run", {"survey_id": 1, "lifestyle_id": 1}),
        ("get", "/api/me/summary", None), ("get", "/api/me/history", None),
        ("get", "/api/me/recommendations", None), ("get", "/api/me/intelligence", None),
        ("post", "/api/me/device-usage", usage), ("get", "/api/me/guardian/settings", None),
        ("put", "/api/me/guardian/settings", settings),
        ("post", "/api/me/assistant", {"message": "Hello"}), ("get", "/api/me/journal", None),
        ("patch", "/api/me/journal/999", {"content": "Update"}),
        ("get", "/api/me/planner/tasks", None), ("post", "/api/me/planner/tasks", task),
        ("patch", "/api/me/planner/tasks/999", task),
        ("get", "/api/me/planner/preferences", None), ("put", "/api/me/planner/preferences", preferences),
        ("post", "/api/me/planner/plan", {"plan_date": "2026-11-21"}),
        ("get", "/api/me/planner/distractions", None), ("post", "/api/me/planner/distractions", {"category": "other", "note": "break"}),
        ("get", "/api/me/guardian/focus-sessions", None), ("post", "/api/me/guardian/focus-sessions", focus),
        ("get", "/api/me/guardian/report", None), ("get", "/api/me/goals", None),
        ("post", "/api/me/goals", goal), ("patch", "/api/me/goals/999", goal),
    ]:
        response = getattr(client, method)(path, headers=headers, json=body) if body is not None else getattr(client, method)(path, headers=headers)
        assert response.status_code == 403, f"{method.upper()} {path} should require active purpose consent"


def test_guardian_report_does_not_expose_device_usage_settings_without_that_purpose(client):
    headers = auth(register(client))
    choices = {"wellbeing_assessments": True, "device_usage": False, "journal_lifestyle": True, "cloud_companion": False}
    assert client.put("/api/consent", headers=headers, json={"purposes": choices}).status_code == 200
    report = client.get("/api/me/guardian/report", headers=headers)
    assert report.status_code == 200
    assert report.json()["goals"] is None


def test_prediction_lineage_is_hidden_from_student_and_counselor_after_withdrawal(client, monkeypatch):
    student_headers = auth(register(client, "lineage-student@example.com"))
    with client.session_factory() as session:
        counselor = User(email="lineage-counselor@example.com", password_hash=hash_password("password123"), full_name="Counselor", role="counselor")
        session.add(counselor); session.commit(); session.refresh(counselor)
        counselor_headers = auth(access_for(session, counselor))
    choices = {"wellbeing_assessments": True, "device_usage": False, "journal_lifestyle": True, "cloud_companion": False}
    assert client.put("/api/consent", headers=student_headers, json={"purposes": choices}).status_code == 200
    monkeypatch.setattr(main_module, "run_ml", lambda inputs: {
        "stress_risk": {"risk_level": "Low", "confidence": 0.8, "top_factors": []},
        "anxiety_risk": {"risk_level": "Low", "confidence": 0.8, "top_factors": []},
        "depression_risk": {"risk_level": "Low", "confidence": 0.8, "top_factors": []},
    })
    monkeypatch.setattr(main_module, "model_safety_status", approved_test_model_status)
    with client.session_factory() as session:
        session.add(active_test_model())
        session.commit()
    survey_id, lifestyle_id = submit_check_in_records(
        client,
        student_headers,
        {"phq9_total": 4, "gad7_total": 3, "phq9_item_9": 0},
        {"sleep_hours": 7, "social_activity_per_week": 2, "attendance_percentage": 80, "gpa_trend": "stable", "stress_level": 3, "year_of_study": 2},
    )
    assert request_prediction(client, student_headers, survey_id, lifestyle_id).status_code == 200
    assert client.get("/api/me/summary", headers=student_headers).json()["latest_prediction"] is not None
    with client.session_factory() as session:
        student_id = session.scalar(select(User.id).where(User.email == "lineage-student@example.com"))
        saved = session.scalar(select(RiskPrediction).where(RiskPrediction.user_id == student_id))
        assert saved.model_version == TEST_MODEL_VERSION
        registered = session.get(ModelRegistry, TEST_MODEL_VERSION)
        registered.active = False
        session.commit()
    assert client.get("/api/me/summary", headers=student_headers).json()["latest_prediction"] is None
    with client.session_factory() as session:
        session.get(ModelRegistry, TEST_MODEL_VERSION).active = True
        session.commit()
    assert client.delete("/api/consent/journal_lifestyle", headers=student_headers).status_code == 200
    assert client.get("/api/me/summary", headers=student_headers).json()["latest_prediction"] is None
    assert client.get("/api/counselor/students", headers=counselor_headers).json() == []
    # A new grant has a new event ID and does not resurrect the prior result.
    assert client.patch("/api/consent/journal_lifestyle", headers=student_headers, json={"granted": True}).status_code == 200
    assert client.get("/api/me/summary", headers=student_headers).json()["latest_prediction"] is None


def test_prediction_uses_exact_interleaved_check_in_records(client, monkeypatch):
    headers = auth(register(client, "bound-prediction@example.com"))
    assert grant_all(client, headers).status_code == 200
    captured_inputs = []
    monkeypatch.setattr(main_module, "run_ml", lambda inputs: captured_inputs.append(inputs) or {
        "stress_risk": {"risk_level": "Low", "confidence": 0.8, "top_factors": []},
        "anxiety_risk": {"risk_level": "Low", "confidence": 0.8, "top_factors": []},
        "depression_risk": {"risk_level": "Low", "confidence": 0.8, "top_factors": []},
    })
    monkeypatch.setattr(main_module, "model_safety_status", approved_test_model_status)
    with client.session_factory() as session:
        session.add(active_test_model())
        session.commit()

    first_survey, first_lifestyle = submit_check_in_records(
        client, headers,
        {"phq9_total": 3, "gad7_total": 2, "phq9_item_9": 0},
        {"sleep_hours": 8, "social_activity_per_week": 1, "attendance_percentage": 90,
         "gpa_trend": "stable", "stress_level": 2, "year_of_study": 1},
    )
    # A later check-in is interleaved before the earlier pair is used.
    submit_check_in_records(
        client, headers,
        {"phq9_total": 18, "gad7_total": 16, "phq9_item_9": 0},
        {"sleep_hours": 4, "social_activity_per_week": 6, "attendance_percentage": 60,
         "gpa_trend": "declining", "stress_level": 5, "year_of_study": 3},
    )

    response = request_prediction(client, headers, first_survey, first_lifestyle)
    assert response.status_code == 200
    assert captured_inputs == [{
        "phq9_total": 3, "gad7_total": 2,
        "sleep_hours": 8, "social_activity_per_week": 1,
        "attendance_percentage": 90, "gpa_trend": "stable",
        "stress_level": 2, "year_of_study": 1,
        "phq9_item_9": 0,
    }]


def test_prediction_rejects_missing_invalid_and_other_users_records(client, monkeypatch):
    owner_headers = auth(register(client, "prediction-owner@example.com"))
    other_headers = auth(register(client, "prediction-other@example.com"))
    assert grant_all(client, owner_headers).status_code == 200
    assert grant_all(client, other_headers).status_code == 200
    owner_ids = submit_check_in_records(
        client, owner_headers,
        {"phq9_total": 4, "gad7_total": 3, "phq9_item_9": 0},
        {"sleep_hours": 7, "social_activity_per_week": 2, "attendance_percentage": 80,
         "gpa_trend": "stable", "stress_level": 3, "year_of_study": 2},
    )
    other_ids = submit_check_in_records(
        client, other_headers,
        {"phq9_total": 5, "gad7_total": 4, "phq9_item_9": 0},
        {"sleep_hours": 6, "social_activity_per_week": 3, "attendance_percentage": 75,
         "gpa_trend": "stable", "stress_level": 3, "year_of_study": 2},
    )
    ml_called = False

    def unexpected_ml_call(_inputs):
        nonlocal ml_called
        ml_called = True
        raise AssertionError("ML must not run for invalid or foreign records")

    monkeypatch.setattr(main_module, "run_ml", unexpected_ml_call)
    assert client.post("/api/predictions/run", headers=owner_headers).status_code == 422
    assert request_prediction(client, owner_headers, 0, owner_ids[1]).status_code == 422
    assert request_prediction(client, owner_headers, 999999, owner_ids[1]).status_code == 404
    assert request_prediction(client, owner_headers, other_ids[0], owner_ids[1]).status_code == 404
    assert request_prediction(client, owner_headers, owner_ids[0], other_ids[1]).status_code == 404
    assert ml_called is False


def test_prediction_rechecks_both_consents_before_generation(client, monkeypatch):
    ml_called = False

    def unexpected_ml_call(_inputs):
        nonlocal ml_called
        ml_called = True
        raise AssertionError("ML must not run without both consent purposes")

    monkeypatch.setattr(main_module, "run_ml", unexpected_ml_call)
    for email, revoked_purpose in [
        ("prediction-assessment-withdrawn@example.com", "wellbeing_assessments"),
        ("prediction-lifestyle-withdrawn@example.com", "journal_lifestyle"),
    ]:
        headers = auth(register(client, email))
        assert grant_all(client, headers).status_code == 200
        survey_id, lifestyle_id = submit_check_in_records(
            client, headers,
            {"phq9_total": 4, "gad7_total": 3, "phq9_item_9": 0},
            {"sleep_hours": 7, "social_activity_per_week": 2, "attendance_percentage": 80,
             "gpa_trend": "stable", "stress_level": 3, "year_of_study": 2},
        )
        assert client.delete(f"/api/consent/{revoked_purpose}", headers=headers).status_code == 200
        assert request_prediction(client, headers, survey_id, lifestyle_id).status_code == 403
    assert ml_called is False


def test_owner_can_delete_journal_and_planner_records_after_withdrawal(client):
    headers = auth(register(client))
    choices = {"wellbeing_assessments": False, "device_usage": False, "journal_lifestyle": True, "cloud_companion": False}
    assert client.put("/api/consent", headers=headers, json={"purposes": choices}).status_code == 200
    journal = client.post("/api/me/journal", headers=headers, json={"content": "private content"}).json()
    task = client.post("/api/me/planner/tasks", headers=headers, json={"title": "private task", "estimated_minutes": 30, "priority": "medium", "status": "pending"}).json()
    assert client.delete("/api/consent/journal_lifestyle", headers=headers).status_code == 200
    index = client.get("/api/me/planner/deletion-index", headers=headers)
    assert index.status_code == 200 and index.json()["tasks"] == [{"id": task["id"], "updated_at": task["updated_at"]}]
    assert "private task" not in index.text
    assert client.delete(f"/api/me/journal/{journal['id']}", headers=headers).status_code == 204
    assert client.delete(f"/api/me/planner/tasks/{task['id']}", headers=headers).status_code == 204
    with client.session_factory() as session:
        assert session.scalar(select(func.count()).select_from(JournalEntry)) == 0
        assert session.scalar(select(func.count()).select_from(StudyTask)) == 0


def test_consent_withdrawal_serializes_behind_in_progress_protected_work(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'consent-race.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    with sessions() as setup:
        user = User(email="race@example.com", password_hash=hash_password("password123"), full_name="Race")
        setup.add(user); setup.commit()
        setup.add(ConsentEvent(user_id=user.id, purpose="journal_lifestyle", is_granted=True, version="test")); setup.commit()
        user_id = user.id
    locked = Event(); release = Event(); withdrawal_started = Event(); withdrawal_done = Event()
    def protected_write():
        with sessions() as session:
            main_module.lock_consent_owner(session, user_id)
            assert main_module.has_consent(session, user_id, main_module.ConsentPurpose.JOURNAL_LIFESTYLE)
            locked.set(); assert release.wait(3)
            session.add(JournalEntry(user_id=user_id, content="authorized before withdrawal")); session.commit()
    def withdraw():
        assert locked.wait(3); withdrawal_started.set()
        with sessions() as session:
            main_module.update_single_consent_purpose(session, session.get(User, user_id), main_module.ConsentPurpose.JOURNAL_LIFESTYLE, False)
        withdrawal_done.set()
    with ThreadPoolExecutor(max_workers=2) as pool:
        active = pool.submit(protected_write); revocation = pool.submit(withdraw)
        assert withdrawal_started.wait(3); sleep(0.1)
        assert not withdrawal_done.is_set()
        release.set(); active.result(timeout=3); revocation.result(timeout=3)
    with sessions() as session:
        assert main_module.has_consent(session, user_id, main_module.ConsentPurpose.JOURNAL_LIFESTYLE) is False
        assert session.scalar(select(func.count()).select_from(JournalEntry).where(JournalEntry.user_id == user_id)) == 1
    Base.metadata.drop_all(engine); engine.dispose()


def test_counselor_assignment_revocation_serializes_with_protected_read(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'assignment-race.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    with sessions() as setup:
        counselor = User(email="race-counselor@example.com", password_hash=hash_password("password123"), full_name="Counselor", role="counselor")
        student = User(email="race-student@example.com", password_hash=hash_password("password123"), full_name="Student")
        setup.add_all([counselor, student])
        setup.commit()
        setup.add_all([
            CounselorStudentAssignment(counselor_id=counselor.id, student_id=student.id),
            ConsentEvent(user_id=student.id, purpose="wellbeing_assessments", is_granted=True, version="test"),
            ConsentEvent(user_id=student.id, purpose="journal_lifestyle", is_granted=True, version="test"),
        ])
        setup.commit()
        counselor_id, student_id = counselor.id, student.id

    access_locked = Event()
    release_read = Event()
    revocation_started = Event()
    revocation_done = Event()

    def protected_read():
        with sessions() as session:
            main_module.require_counselor_student_access(session, counselor_id, student_id)
            access_locked.set()
            assert release_read.wait(3)
            assert session.scalar(select(CounselorStudentAssignment.id).where(
                CounselorStudentAssignment.counselor_id == counselor_id,
                CounselorStudentAssignment.student_id == student_id,
                CounselorStudentAssignment.revoked_at.is_(None),
            )) is not None
            session.rollback()

    def revoke_assignment():
        assert access_locked.wait(3)
        revocation_started.set()
        with sessions() as session:
            main_module.lock_consent_owner(session, student_id)
            assignment = session.scalar(select(CounselorStudentAssignment).where(
                CounselorStudentAssignment.counselor_id == counselor_id,
                CounselorStudentAssignment.student_id == student_id,
            ))
            assignment.revoked_at = main_module.utc_now()
            session.commit()
        revocation_done.set()

    with ThreadPoolExecutor(max_workers=2) as pool:
        reader = pool.submit(protected_read)
        revoker = pool.submit(revoke_assignment)
        assert revocation_started.wait(3)
        sleep(0.1)
        assert not revocation_done.is_set()
        release_read.set()
        reader.result(timeout=3)
        revoker.result(timeout=3)

    with sessions() as session:
        try:
            main_module.require_counselor_student_access(session, counselor_id, student_id)
        except HTTPException as error:
            assert error.status_code == 404
        else:
            raise AssertionError("A revoked counselor assignment remained authorized")
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_multiple_owner_locks_use_stable_order(monkeypatch):
    acquired = []
    monkeypatch.setattr(
        main_module,
        "lock_consent_owner",
        lambda _db, user_id: acquired.append(user_id),
    )
    main_module.lock_consent_owners(object(), [13, 4, 9, 4, 2])
    assert acquired == [2, 4, 9, 13]


def test_each_consent_withdrawal_preserves_other_explicit_choices(client):
    headers = auth(register(client))
    all_purposes = {
        "wellbeing_assessments": True,
        "device_usage": True,
        "journal_lifestyle": True,
        "cloud_companion": True,
    }
    for purpose in all_purposes:
        assert client.put("/api/consent", headers=headers, json={"purposes": all_purposes}).status_code == 200
        response = client.delete(f"/api/consent/{purpose}", headers=headers)
        assert response.status_code == 200
        statuses = response.json()["purposes"]
        assert statuses[purpose]["granted"] is False
        assert all(
            status["granted"] is True
            for key, status in statuses.items()
            if key != purpose
        )


def test_reconsent_records_a_new_given_timestamp(client, monkeypatch):
    headers = auth(register(client))
    choices = {
        "wellbeing_assessments": True,
        "device_usage": False,
        "journal_lifestyle": False,
        "cloud_companion": False,
    }
    assert client.put("/api/consent", headers=headers, json={"purposes": choices}).status_code == 200
    assert client.delete("/api/consent/wellbeing_assessments", headers=headers).status_code == 200

    reconsented_at = datetime(2030, 1, 1, tzinfo=timezone.utc)
    monkeypatch.setattr(main_module, "utc_now", lambda: reconsented_at)
    monkeypatch.setattr(main_module.settings, "consent_version", "2026-04")
    assert client.patch("/api/consent/wellbeing_assessments", headers=headers, json={"granted": True}).status_code == 200

    with client.session_factory() as session:
        user = session.scalar(select(User).where(User.email == "student@example.com"))
        event = session.scalar(select(ConsentEvent).where(
            ConsentEvent.user_id == user.id,
            ConsentEvent.purpose == "wellbeing_assessments",
        ).order_by(ConsentEvent.id.desc()))
        recorded_at = event.recorded_at
        if recorded_at.tzinfo is None:
            recorded_at = recorded_at.replace(tzinfo=timezone.utc)
        assert recorded_at == reconsented_at
        assert event.is_granted is True
        assert event.version == "2026-04"


def test_invalid_token_and_input_are_rejected(client):
    assert client.get("/api/me/resources", headers=auth("not-a-jwt")).status_code == 401
    token = register(client)
    response = client.post(
        "/api/surveys",
        json={"phq9_total": 99, "gad7_total": 3, "phq9_item_9": 0},
        headers=auth(token),
    )
    assert response.status_code == 422


def test_legacy_prediction_requires_student_consent(client):
    payload = {"mood": 3, "stress": 1, "sleep": 2, "connection": 2, "habits": 2}
    assert client.post("/api/predict", json=payload).status_code == 401
    token = register(client)
    headers = auth(token)
    assert client.post("/api/predict", json=payload, headers=headers).status_code == 403
    assert grant_all(client, headers).status_code == 200
    response = client.post("/api/predict", json=payload, headers=headers)
    assert response.status_code == 503
    assert "provenance" in response.json()["detail"]


def test_unverified_legacy_prediction_records_are_not_returned_to_students(client):
    headers = auth(register(client, "legacy-model@example.com"))
    assert grant_all(client, headers).status_code == 200
    with client.session_factory() as session:
        user = session.scalar(select(User).where(User.email == "legacy-model@example.com"))
        grants = main_module.consent_events_by_purpose(session, user.id)
        session.add(RiskPrediction(
            user_id=user.id,
            stress_risk="High",
            anxiety_risk="Moderate",
            depression_risk="High",
            confidence={},
            top_factors={},
            consent_event_ids={
                "wellbeing_assessments": str(grants[main_module.ConsentPurpose.WELLBEING_ASSESSMENTS].id),
                "journal_lifestyle": str(grants[main_module.ConsentPurpose.JOURNAL_LIFESTYLE].id),
            },
        ))
        session.commit()
    summary = client.get("/api/me/summary", headers=headers)
    history = client.get("/api/me/history", headers=headers)
    assert summary.status_code == history.status_code == 200
    assert summary.json()["latest_prediction"] is None
    assert history.json()["predictions"] == []


def test_wellbeing_assistant_is_consent_gated_and_safety_bounded(client):
    token = register(client)
    headers = auth(token)
    payload = {"message": "I cannot stay safe tonight"}
    assert client.post("/api/me/assistant", json=payload, headers=headers).status_code == 403
    assert grant_all(client, headers).status_code == 200
    response = client.post("/api/me/assistant", json=payload, headers=headers)
    assert response.status_code == 200
    assert response.json()["safety_escalation"] is True
    assert response.json()["automated_outreach"] is False


def test_wellbeing_assistant_escalates_common_crisis_phrases(client):
    token = register(client)
    headers = auth(token)
    assert grant_all(client, headers).status_code == 200
    for message in ("I feel suicidal", "I want to die", "how can I overdose"):
        response = client.post("/api/me/assistant", json={"message": message}, headers=headers)
        assert response.status_code == 200
        assert response.json()["safety_escalation"] is True
        assert response.json()["automated_outreach"] is False
        assert "emergency" in response.json()["response"].lower()


def test_delete_my_data_removes_all_student_owned_records_and_blocks_sync(client):
    token = register(client)
    headers = auth(token)
    assert grant_all(client, headers).status_code == 200
    assert client.post("/api/surveys", json={"phq9_total": 4, "gad7_total": 3, "phq9_item_9": 0}, headers=headers).status_code == 200
    assert client.post("/api/lifestyle", json={
        "sleep_hours": 7,
        "social_activity_per_week": 2,
        "attendance_percentage": 80,
        "gpa_trend": "stable",
        "stress_level": 3,
        "year_of_study": 2,
    }, headers=headers).status_code == 200
    assert client.post("/api/me/device-usage", json={
        "captured_at": "2026-11-03T10:00:00Z",
        "total_minutes": 100,
        "social_minutes": 40,
        "app_breakdown": {"Example": 40},
    }, headers=headers).status_code == 201
    assert client.post("/api/me/journal", json={"content": "private journal"}, headers=headers).status_code == 201
    assert client.post("/api/me/goals", json={
        "goal_type": "focus_minutes", "title": "Focus", "target_value": 60, "unit": "minutes", "period_days": 7,
    }, headers=headers).status_code == 201
    assert client.post("/api/me/planner/tasks", json={
        "title": "Assignment", "estimated_minutes": 30, "priority": "high", "status": "pending",
    }, headers=headers).status_code == 201
    assert client.post("/api/me/planner/distractions", json={"category": "social_media"}, headers=headers).status_code == 201
    assert client.post("/api/me/guardian/focus-sessions", json={
        "started_at": "2026-11-03T10:00:00Z", "ended_at": "2026-11-03T10:30:00Z",
        "planned_minutes": 30, "completed_minutes": 30,
    }, headers=headers).status_code == 201

    with client.session_factory() as session:
        user = session.scalar(select(User).where(User.email == "student@example.com"))
        user_id = user.id
        session.add_all([
            GuardianSettings(user_id=user_id),
            PlannerPreference(user_id=user_id, commitments=[]),
            RefreshToken(user_id=user_id, token_hash="refresh-test", expires_at=datetime.now(timezone.utc)),
            PasswordResetToken(user_id=user_id, token_hash="reset-test", expires_at=datetime.now(timezone.utc)),
            RiskPrediction(user_id=user_id, stress_risk="Moderate", anxiety_risk="Low", depression_risk="Low", confidence={}, top_factors={}),
        ])
        session.commit()
        prediction = session.scalar(select(RiskPrediction).where(RiskPrediction.user_id == user_id))
        session.add(Alert(prediction_id=prediction.id, user_id=user_id, reason="test"))
        session.commit()

    deletion = client.delete("/api/me/data", headers=headers)
    assert deletion.status_code == 200
    assert deletion.json() == {"deleted": True}
    with client.session_factory() as session:
        user = session.scalar(select(User).where(User.email == "student@example.com"))
        assert user is not None  # This endpoint deletes personal data, not the account itself.
        for model in (
            Consent, SurveyResponse, LifestyleLog, RiskPrediction, Alert, RefreshToken,
            PasswordResetToken, GuardianSettings, FocusSession, JournalEntry,
            WellbeingGoal, StudyTask, PlannerPreference, DistractionLog, DeviceUsageSummary,
        ):
            assert session.query(model).filter_by(user_id=user.id).count() == 0
    # Deleting personal data revokes every refresh family; the pre-deletion
    # access token must stop working immediately. A fresh login does not
    # restore the deleted consent record.
    assert client.get("/api/me/privacy", headers=headers).status_code == 401
    relogin = client.post("/api/auth/login", json={"email": "student@example.com", "password": "password123"})
    assert relogin.status_code == 200
    fresh_headers = auth(relogin.json()["access_token"])
    assert client.get("/api/me/privacy", headers=fresh_headers).json()["consent_active"] is False
    assert client.post("/api/me/device-usage", json={
        "captured_at": "2026-11-03T10:00:00Z", "total_minutes": 1, "social_minutes": 0, "app_breakdown": {},
    }, headers=fresh_headers).status_code == 403


def test_password_reset_handles_unknown_account_and_invalid_token(client):
    request = client.post(
        "/api/auth/password-reset/request",
        json={"email": "missing@example.com"},
    )
    assert request.status_code == 200
    assert "If the account exists" in request.json()["message"]
    confirm = client.post(
        "/api/auth/password-reset/confirm",
        json={"token": "invalid", "new_password": "NewPassword123!"},
    )
    assert confirm.status_code == 400


def test_password_reset_delivery_failure_does_not_log_sensitive_values(client, monkeypatch, caplog):
    recipient = "private-student@example.com"
    sensitive_marker = "reset-token-must-not-be-logged"
    register(client, recipient)

    def fail_delivery(_recipient, _token):
        raise RuntimeError(sensitive_marker)

    monkeypatch.setattr(main_module, "send_password_reset_email", fail_delivery)
    response = client.post("/api/auth/password-reset/request", json={"email": recipient})

    assert response.status_code == 200
    assert "If the account exists" in response.json()["message"]
    assert sensitive_marker not in caplog.text
    assert recipient not in caplog.text


def test_password_reset_emails_token_changes_password_and_revokes_refresh_tokens(client, monkeypatch):
    delivered = {}
    monkeypatch.setattr(
        main_module,
        "send_password_reset_email",
        lambda recipient, token: delivered.update(recipient=recipient, token=token),
    )
    registration = client.post("/api/auth/register", json={
        "email": "reset@example.com", "password": "password123", "full_name": "Reset User",
    })
    mobile_login = client.post("/api/auth/mobile/login", json={
        "email": "reset@example.com", "password": "password123",
    })
    old_refresh = mobile_login.json()["refresh_token"]

    request = client.post("/api/auth/password-reset/request", json={"email": "reset@example.com"})
    assert request.status_code == 200
    assert "token" not in request.text
    assert delivered["recipient"] == "reset@example.com"
    reset = client.post("/api/auth/password-reset/confirm", json={
        "token": delivered["token"], "new_password": "new-password-456",
    })
    assert reset.status_code == 200
    assert client.post("/api/auth/mobile/refresh", json={"refresh_token": old_refresh}).status_code == 401
    assert client.get("/api/me/privacy", headers=auth(registration.json()["access_token"])).status_code == 401
    reused = client.post("/api/auth/password-reset/confirm", json={
        "token": delivered["token"], "new_password": "another-password-789",
    })
    assert reused.status_code == 400
    assert client.post("/api/auth/mobile/login", json={
        "email": "reset@example.com", "password": "new-password-456",
    }).status_code == 200


def test_privileged_roles_cannot_be_self_assigned(client):
    student_token = register(client)
    assert client.get("/api/admin/stats", headers=auth(student_token)).status_code == 403
    attempt = client.post("/api/auth/register", json={
        "email": "admin@example.com",
        "password": "password123",
        "full_name": "Attempted Admin",
        "role": "admin",
    })
    assert attempt.status_code == 422
    with client.session_factory() as session:
        assert session.scalar(select(User.id).where(User.email == "admin@example.com")) is None


def test_student_data_routes_reject_counselor(client):
    with client.session_factory() as session:
        counselor = User(
            email="counselor-only@example.com",
            full_name="Counselor",
            role="counselor",
            password_hash=hash_password("password123"),
        )
        session.add(counselor)
        session.commit()
        session.refresh(counselor)
        token = access_for(session, counselor)

    headers = auth(token)
    assert client.delete("/api/me/data").status_code == 401
    assert client.put("/api/consent", headers=headers, json={"purposes": {}}).status_code == 403
    assert client.delete("/api/consent", headers=headers).status_code == 403
    assert client.post(
        "/api/surveys",
        json={"phq9_total": 4, "gad7_total": 3, "phq9_item_9": 0},
        headers=headers,
    ).status_code == 403
    assert client.post(
        "/api/lifestyle",
        json={
            "sleep_hours": 7,
            "social_activity_per_week": 2,
            "attendance_percentage": 80,
            "gpa_trend": "stable",
            "stress_level": 3,
            "year_of_study": 2,
        },
        headers=headers,
    ).status_code == 403
    assert client.delete("/api/me/data", headers=headers).status_code == 403


def test_registered_password_is_hashed(client):
    register(client)
    with client.session_factory() as session:
        user = session.query(User).filter_by(email="student@example.com").one()
        assert user.password_hash != "password123"
        assert user.password_hash.startswith("$bcrypt-sha256$")
        assert verify_password("password123", user.password_hash)


def test_legacy_bcrypt_password_is_upgraded_after_successful_login(client):
    from passlib.context import CryptContext

    legacy_hash = CryptContext(schemes=["bcrypt"]).hash("LegacyPassword123")
    with client.session_factory() as session:
        session.add(User(
            email="legacy-hash@example.com",
            password_hash=legacy_hash,
            full_name="Legacy Hash",
        ))
        session.commit()
    response = client.post("/api/auth/login", json={
        "email": "legacy-hash@example.com", "password": "LegacyPassword123",
    })
    assert response.status_code == 200
    with client.session_factory() as session:
        upgraded_hash = session.scalar(select(User.password_hash).where(User.email == "legacy-hash@example.com"))
    assert upgraded_hash.startswith("$bcrypt-sha256$")
    assert verify_password("LegacyPassword123", upgraded_hash)


def test_password_longer_than_bcrypt_72_byte_limit_is_supported(client):
    password = "N7!" + ("secure-long-password-" * 5)
    response = client.post("/api/auth/register", json={
        "email": "long-password@example.com", "password": password, "full_name": "Long Password",
    })
    assert response.status_code == 201
    login = client.post("/api/auth/login", json={"email": "long-password@example.com", "password": password})
    assert login.status_code == 200


def test_guardian_settings_focus_report_and_journal_are_consent_and_owner_scoped(client):
    token = register(client)
    headers = auth(token)
    assert client.get("/api/me/guardian/settings", headers=headers).status_code == 403
    assert grant_all(client, headers).status_code == 200
    settings_response = client.put(
        "/api/me/guardian/settings",
        headers=headers,
        json={
            "social_limit_minutes": 90,
            "warning_threshold_percent": 75,
            "limit_reminders_enabled": True,
            "break_reminders_enabled": False,
            "focus_goal_minutes": 45,
            "screen_goal_minutes": 90,
            "sleep_goal_hours": 8,
            "break_goal_minutes": 20,
        },
    )
    assert settings_response.status_code == 200
    assert settings_response.json()["usage_connected"] is False
    session_response = client.post(
        "/api/me/guardian/focus-sessions",
        headers=headers,
        json={
            "started_at": "2026-10-10T10:00:00Z",
            "ended_at": "2026-10-10T10:25:00Z",
            "planned_minutes": 25,
            "completed_minutes": 25,
            "status": "completed",
            "break_reminders_enabled": True,
        },
    )
    assert session_response.status_code == 201
    entry = client.post("/api/me/journal", headers=headers, json={"content": "A private note."})
    assert entry.status_code == 201
    entry_id = entry.json()["id"]
    assert client.get("/api/me/journal", headers=headers).json()[0]["content"] == "A private note."
    assert client.patch(f"/api/me/journal/{entry_id}", headers=headers, json={"content": "Updated note."}).status_code == 200
    report = client.get("/api/me/guardian/report", headers=headers)
    assert report.status_code == 200
    assert report.json()["focus_minutes"] == 25
    assert report.json()["usage"]["connected"] is False
    client.delete("/api/consent", headers=headers)
    assert client.get("/api/me/journal", headers=headers).status_code == 403
    assert client.get("/api/me/guardian/report", headers=headers).status_code == 403


def test_journal_entries_cannot_be_accessed_by_another_student(client):
    first_token = register(client, "first@example.com")
    grant_all(client, auth(first_token))
    entry = client.post("/api/me/journal", headers=auth(first_token), json={"content": "Private"}).json()
    second_token = register(client, "second@example.com")
    grant_all(client, auth(second_token))
    assert client.patch(f"/api/me/journal/{entry['id']}", headers=auth(second_token), json={"content": "No"}).status_code == 404
    assert client.delete(f"/api/me/journal/{entry['id']}", headers=auth(second_token)).status_code == 404


def test_goals_are_consent_owned_and_progress_uses_real_focus_sessions(client):
    token = register(client, "goals@example.com")
    headers = auth(token)
    payload = {"goal_type": "focus_minutes", "title": "Study focus", "target_value": 30, "unit": "minutes", "period_days": 7}
    assert client.post("/api/me/goals", json=payload, headers=headers).status_code == 403
    grant_all(client, headers)
    goal = client.post("/api/me/goals", json=payload, headers=headers)
    assert goal.status_code == 201
    goal_id = goal.json()["id"]
    client.post(
        "/api/me/guardian/focus-sessions",
        headers=headers,
        json={
            "started_at": "2026-10-10T10:00:00Z",
            "ended_at": "2026-10-10T10:30:00Z",
            "planned_minutes": 30,
            "completed_minutes": 30,
            "status": "completed",
            "break_reminders_enabled": False,
        },
    )
    goals = client.get("/api/me/goals", headers=headers)
    assert goals.status_code == 200
    assert goals.json()[0]["progress_value"] == 30
    assert goals.json()[0]["completed"] is True
    assert client.delete(f"/api/me/goals/{goal_id}", headers=headers).status_code == 204
    assert client.get("/api/me/goals", headers=headers).json() == []


def test_planner_tasks_plan_and_distractions_are_owned_and_deterministic(client):
    token = register(client, "planner@example.com")
    headers = auth(token)
    assert client.get("/api/me/planner/tasks", headers=headers).status_code == 403
    grant_all(client, headers)
    assert client.put("/api/me/planner/preferences", headers=headers, json={
        "available_start": "09:00", "available_end": "11:00", "break_minutes": 10, "commitments": [{"start": "09:40", "end": "09:50"}],
    }).status_code == 200
    first = client.post("/api/me/planner/tasks", headers=headers, json={
        "title": "Urgent task", "description": "Exam preparation", "due_at": "2099-10-10T10:00:00Z",
        "estimated_minutes": 30, "priority": "high", "status": "pending",
    })
    second = client.post("/api/me/planner/tasks", headers=headers, json={
        "title": "Long task", "estimated_minutes": 100, "priority": "low", "status": "pending",
    })
    assert first.status_code == 201 and second.status_code == 201
    plan = client.post("/api/me/planner/plan", headers=headers, json={"plan_date": "2099-10-10"})
    assert plan.status_code == 200
    body = plan.json()
    assert body["deterministic"] is True
    assert body["blocks"][0]["title"] == "Urgent task"
    assert body["unscheduled"][0]["title"] == "Long task"
    distraction = client.post("/api/me/planner/distractions", headers=headers, json={"category": "notifications", "note": "Message interruption"})
    assert distraction.status_code == 201
    other = register(client, "other-planner@example.com")
    assert client.patch(f"/api/me/planner/tasks/{first.json()['id']}", headers=auth(other), json={
        "title": "No access", "estimated_minutes": 10, "priority": "low", "status": "completed",
    }).status_code == 403


def test_individual_record_view_is_audited(client):
    student_token = register(client)
    student_headers = auth(student_token)
    assert grant_all(client, student_headers).status_code == 200
    with client.session_factory() as session:
        counselor = User(email="counselor@example.com", full_name="Counselor", role="counselor", password_hash=hash_password("password123"))
        session.add(counselor)
        session.commit()
        counselor_token = access_for(session, counselor)
        student = session.query(User).filter_by(email="student@example.com").one()
        student_id = student.id
        session.add(CounselorStudentAssignment(
            counselor_id=counselor.id,
            student_id=student_id,
            assigned_by=counselor.id,
        ))
        grants = main_module.consent_events_by_purpose(session, student_id)
        prediction = RiskPrediction(
            user_id=student_id,
            stress_risk="Moderate",
            anxiety_risk="Low",
            depression_risk="Low",
            confidence={},
            top_factors={},
            consent_event_ids={"wellbeing_assessments": str(grants[main_module.ConsentPurpose.WELLBEING_ASSESSMENTS].id), "journal_lifestyle": str(grants[main_module.ConsentPurpose.JOURNAL_LIFESTYLE].id)},
        )
        session.add(prediction)
        session.commit()
        prediction_id = prediction.id
        session.add(Alert(prediction_id=prediction_id, user_id=student_id, reason="Review requested"))
        session.commit()
    student_ref = main_module.pseudonym(student_id)
    response = client.get(f"/api/counselor/students/{student_ref}", headers=auth(counselor_token))
    assert response.status_code == 200
    assert client.get(f"/api/counselor/students/{student_id}", headers=auth(counselor_token)).status_code == 404
    assert client.delete("/api/consent", headers=student_headers).status_code == 200
    assert client.get(f"/api/counselor/students/{student_ref}", headers=auth(counselor_token)).status_code == 404
    assert client.post(
        f"/api/counselor/students/{student_ref}/reveal?reason=authorized+case+review",
        headers=auth(counselor_token),
    ).status_code == 404
    assert client.post(
        f"/api/counselor/students/{student_ref}/notes",
        headers=auth(counselor_token),
        json={"note": "Should not be saved after consent withdrawal"},
    ).status_code == 404
    assert client.get(f"/api/counselor/students/{student_ref}/export", headers=auth(counselor_token)).status_code == 404
    assert client.post(f"/api/counselor/predictions/{prediction_id}/review", headers=auth(counselor_token)).status_code == 404
    assert client.get("/api/counselor/students", headers=auth(counselor_token)).json() == []
    assert client.get("/api/counselor/alerts", headers=auth(counselor_token)).json() == []
    with client.session_factory() as session:
        event = session.query(AuditLog).filter_by(action="view_individual_record", target_user_id=student_id).one()
        assert event.actor_id is not None


def test_counselor_access_requires_explicit_assignment_and_admin_does_not_inherit_it(client, monkeypatch):
    monkeypatch.setattr(main_module, "model_safety_status", approved_test_model_status)
    student_headers = auth(register(client, "assigned-student@example.com"))
    assert grant_all(client, student_headers).status_code == 200
    client.post("/api/surveys", json={"phq9_total": 3, "gad7_total": 2, "phq9_item_9": 0}, headers=student_headers)

    with client.session_factory() as session:
        student = session.scalar(select(User).where(User.email == "assigned-student@example.com"))
        grants = main_module.consent_events_by_purpose(session, student.id)
        prediction = RiskPrediction(
            user_id=student.id,
            stress_risk="Low",
            anxiety_risk="Low",
            depression_risk="Low",
            confidence={},
            top_factors={},
            consent_event_ids={
                "wellbeing_assessments": str(grants[main_module.ConsentPurpose.WELLBEING_ASSESSMENTS].id),
                "journal_lifestyle": str(grants[main_module.ConsentPurpose.JOURNAL_LIFESTYLE].id),
            },
        )
        counselor_a = User(email="assigned-counselor@example.com", password_hash=hash_password("password123"), full_name="Counselor A", role="counselor")
        counselor_b = User(email="unassigned-counselor@example.com", password_hash=hash_password("password123"), full_name="Counselor B", role="counselor")
        admin = User(email="assignment-admin@example.com", password_hash=hash_password("password123"), full_name="Admin", role="admin")
        prediction.model_version = TEST_MODEL_VERSION
        session.add_all([prediction, counselor_a, counselor_b, admin, active_test_model()])
        session.commit()
        session.refresh(prediction)
        session.refresh(counselor_a)
        session.refresh(counselor_b)
        session.refresh(admin)
        student_id, prediction_id = student.id, prediction.id
        session.add(Alert(prediction_id=prediction_id, user_id=student_id, reason="Synthetic review alert"))
        session.commit()
        counselor_a_id, counselor_b_id = counselor_a.id, counselor_b.id
        counselor_a_headers = auth(access_for(session, counselor_a))
        counselor_b_headers = auth(access_for(session, counselor_b))
        admin_headers = auth(access_for(session, admin))

    student_ref = main_module.pseudonym(student_id)
    assignment = {"counselor_id": counselor_a_id, "student_id": student_id}
    assert client.put("/api/admin/counselor-assignments", json=assignment, headers=admin_headers).json() == {"assigned": True}
    assert client.put("/api/admin/counselor-assignments", json=assignment, headers=admin_headers).json() == {"assigned": True}
    with client.session_factory() as session:
        assert session.scalar(select(func.count(CounselorStudentAssignment.id))) == 1
        assert session.scalar(select(func.count(AuditLog.id)).where(AuditLog.action == "grant_counselor_student_access")) == 1

    # An assigned counselor can access the pseudonymous record and actions.
    listing = client.get("/api/counselor/students", headers=counselor_a_headers)
    assert listing.status_code == 200
    assert [row["student_id"] for row in listing.json()] == [student_ref]
    assert [row["student_id"] for row in client.get("/api/counselor/alerts", headers=counselor_a_headers).json()] == [student_ref]
    assert client.get("/api/admin/users", headers=admin_headers).json()[0].keys() >= {
        "id", "email", "full_name", "role", "is_active",
    }
    assert all("password_hash" not in row for row in client.get("/api/admin/users", headers=admin_headers).json())
    assert client.get(f"/api/counselor/students/{student_ref}", headers=counselor_a_headers).status_code == 200
    reveal = client.post(
        f"/api/counselor/students/{student_ref}/reveal?reason=authorized+case+review",
        headers=counselor_a_headers,
    )
    assert reveal.status_code == 200
    assert client.post(
        f"/api/counselor/students/{student_ref}/notes",
        headers=counselor_a_headers,
        json={"note": "Authorized review note"},
    ).status_code == 201
    assert client.post(
        f"/api/counselor/predictions/{prediction_id}/review",
        headers=counselor_a_headers,
    ).json() == {"reviewed": True}
    assert client.get(f"/api/counselor/students/{student_ref}/export", headers=counselor_a_headers).status_code == 200

    # A different counselor cannot infer access from numeric IDs or mutate data.
    assert client.get("/api/counselor/students", headers=counselor_b_headers).json() == []
    denied_record = client.get(f"/api/counselor/students/{student_ref}", headers=counselor_b_headers)
    nonexistent_record = client.get(
        f"/api/counselor/students/{main_module.pseudonym(999999)}",
        headers=counselor_b_headers,
    )
    assert denied_record.status_code == nonexistent_record.status_code == 404
    assert denied_record.json() == nonexistent_record.json()
    assert client.get(f"/api/counselor/students/{student_id}", headers=counselor_a_headers).status_code == 404
    assert client.post(
        f"/api/counselor/students/{student_ref}/reveal?reason=authorized+review+reason",
        headers=counselor_b_headers,
    ).status_code == 404
    assert client.post(
        f"/api/counselor/students/{student_ref}/notes",
        headers=counselor_b_headers,
        json={"note": "Unauthorized note"},
    ).status_code == 404
    assert client.post(
        f"/api/counselor/predictions/{prediction_id}/review",
        headers=counselor_b_headers,
    ).status_code == 404
    assert client.get(f"/api/counselor/students/{student_ref}/export", headers=counselor_b_headers).status_code == 404

    # Admin credentials authorize assignment administration, not counselor data access.
    assert client.get("/api/counselor/students", headers=admin_headers).status_code == 403
    assert client.get(f"/api/counselor/students/{student_ref}", headers=admin_headers).status_code == 403
    assert client.put("/api/admin/counselor-assignments", json=assignment, headers=counselor_b_headers).status_code == 403

    assert client.delete(
        f"/api/admin/counselor-assignments/{counselor_a_id}/{student_id}",
        headers=admin_headers,
    ).json() == {"assigned": False}
    assert client.get(f"/api/counselor/students/{student_ref}", headers=counselor_a_headers).status_code == 404
    assert client.get("/api/counselor/students", headers=counselor_a_headers).json() == []
    assert client.get("/api/counselor/alerts", headers=counselor_a_headers).json() == []
    assert client.post(
        f"/api/counselor/students/{student_ref}/reveal?reason=authorized+case+review",
        headers=counselor_a_headers,
    ).status_code == 404
    assert client.post(
        f"/api/counselor/students/{student_ref}/notes",
        headers=counselor_a_headers,
        json={"note": "Should not be saved after revocation"},
    ).status_code == 404
    assert client.get(f"/api/counselor/students/{student_ref}/export", headers=counselor_a_headers).status_code == 404
    assert client.post(
        f"/api/counselor/predictions/{prediction_id}/review",
        headers=counselor_a_headers,
    ).status_code == 404
    assert client.put("/api/admin/counselor-assignments", json=assignment, headers=admin_headers).json() == {"assigned": True}
    assert client.get(f"/api/counselor/students/{student_ref}", headers=counselor_a_headers).status_code == 200

    with client.session_factory() as session:
        assert session.scalar(select(func.count(CaseNote.id))) == 1
        audit_actions = set(session.scalars(select(AuditLog.action)).all())
        assert "grant_counselor_student_access" in audit_actions
        assert "revoke_counselor_student_access" in audit_actions
        assert session.scalar(select(func.count(AuditLog.id)).where(AuditLog.action == "grant_counselor_student_access")) == 2
        assert session.scalar(select(func.count(AuditLog.id)).where(AuditLog.action == "revoke_counselor_student_access")) == 1
        assert session.scalar(select(func.count(CounselorStudentAssignment.id))) == 1


def test_forged_identity_role_and_owner_fields_cannot_escalate_or_reassign(client):
    privileged_attempt = client.post("/api/auth/register", json={
        "email": "forgery-owner@example.com",
        "password": "password123",
        "full_name": "Test User",
        "role": "admin",
    })
    assert privileged_attempt.status_code == 422
    assert "forgery-owner@example.com" not in privileged_attempt.text
    token = register(client, "forgery-owner@example.com")
    assert client.get("/api/admin/users", headers=auth(token)).status_code == 403
    assert grant_all(client, auth(token)).status_code == 200
    other_token = register(client, "forgery-target@example.com")
    with client.session_factory() as session:
        owner = session.scalar(select(User).where(User.email == "forgery-owner@example.com"))
        target = session.scalar(select(User).where(User.email == "forgery-target@example.com"))
        family_id = session.scalar(select(RefreshToken.family_id).where(RefreshToken.user_id == owner.id))
        assert owner.role == target.role == "student"
        forged_role_token = create_access_token(str(owner.id), "admin", family_id)

    forged_journal = client.post(
        "/api/me/journal",
        headers=auth(token),
        json={"content": "Owner-scoped", "user_id": target.id},
    )
    assert forged_journal.status_code == 201
    forged_survey = client.post(
        "/api/surveys",
        headers=auth(token),
        json={"phq9_total": 1, "gad7_total": 2, "phq9_item_9": 0, "user_id": target.id},
    )
    assert forged_survey.status_code == 200
    assert client.get("/api/admin/users", headers=auth(forged_role_token)).status_code == 403
    assert client.get("/api/me/summary?user_id=2", headers=auth(token)).status_code == 200
    with client.session_factory() as session:
        row = session.get(JournalEntry, forged_journal.json()["id"])
        assert row.user_id != target.id
        assert row.user_id == session.scalar(select(User.id).where(User.email == "forgery-owner@example.com"))
        survey = session.get(SurveyResponse, forged_survey.json()["id"])
        assert survey.user_id == row.user_id
    assert client.get("/api/me/privacy", headers=auth(other_token)).status_code == 200


def test_request_validation_does_not_echo_sensitive_input_and_rejects_oversized_bodies(client):
    marker = "PRIVATE-WELLBEING-CONTENT-DO-NOT-ECHO"
    invalid = client.post("/api/auth/register", json={
        "email": "invalid@example.com",
        "password": marker,
        "full_name": "A",
    })
    assert invalid.status_code == 422
    assert marker not in invalid.text
    assert "input" not in invalid.text

    oversized = client.post(
        "/api/auth/register",
        content=b"{" + (b" " * (1024 * 1024)),
        headers={"Content-Type": "application/json"},
    )
    assert oversized.status_code == 413
    assert "1 MiB" in oversized.json()["detail"]


def test_sensitive_auth_routes_are_rate_limited_and_wrong_methods_are_rejected(client):
    responses = [client.post("/api/auth/login", json={
        "email": "missing@example.com",
        "password": "not-the-password",
    }) for _ in range(11)]
    assert [response.status_code for response in responses[:10]] == [401] * 10
    assert responses[10].status_code == 429
    assert client.post("/api/health").status_code == 405


def test_password_reset_confirmation_is_rate_limited(client):
    responses = [client.post("/api/auth/password-reset/confirm", json={
        "token": f"invalid-reset-token-{index}",
        "new_password": "a-new-password-123",
    }) for index in range(6)]
    assert [response.status_code for response in responses[:5]] == [400] * 5
    assert responses[5].status_code == 429


def test_cors_security_headers_and_cache_policy(client):
    allowed = client.options("/api/health", headers={
        "Origin": "http://localhost:5173",
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "authorization,content-type",
    })
    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "authorization" in allowed.headers["access-control-allow-headers"].lower()
    assert "POST" in allowed.headers["access-control-allow-methods"]

    denied = client.options("/api/health", headers={
        "Origin": "https://untrusted.invalid",
        "Access-Control-Request-Method": "POST",
    })
    assert denied.status_code == 400
    assert "access-control-allow-origin" not in denied.headers

    response = client.get("/api/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["cache-control"] == "no-store"


def test_missing_malformed_and_revoked_authentication_cannot_read_protected_routes(client):
    assert client.get("/api/me/privacy").status_code == 401
    assert client.get("/api/counselor/students").status_code == 401
    assert client.get("/api/admin/users").status_code == 401
    assert client.get("/api/me/privacy", headers={"Authorization": "Bearer not-a-valid-token"}).status_code == 401
    mobile = client.post("/api/auth/mobile/register", json={
        "email": "revoked-access@example.com",
        "password": "password123",
        "full_name": "Revoked Session",
    })
    assert mobile.status_code == 201
    result = mobile.json()
    assert client.post("/api/auth/mobile/logout", json={"refresh_token": result["refresh_token"]}).status_code == 204
    assert client.get("/api/me/privacy", headers=auth(result["access_token"])).status_code == 401


def test_admin_risk_aggregates_exclude_withdrawn_students(client, monkeypatch):
    # This test isolates consent filtering from model governance; the production
    # deployment remains fail-closed unless its manifest is independently approved.
    monkeypatch.setattr(main_module, "model_safety_status", approved_test_model_status)
    student_headers = auth(register(client))
    assert grant_all(client, student_headers).status_code == 200
    with client.session_factory() as session:
        student = session.scalar(select(User).where(User.email == "student@example.com"))
        grants = main_module.consent_events_by_purpose(session, student.id)
        session.add(RiskPrediction(
            user_id=student.id,
            stress_risk="Moderate",
            anxiety_risk="Low",
            depression_risk="Low",
            confidence={},
            top_factors={},
            consent_event_ids={"wellbeing_assessments": str(grants[main_module.ConsentPurpose.WELLBEING_ASSESSMENTS].id), "journal_lifestyle": str(grants[main_module.ConsentPurpose.JOURNAL_LIFESTYLE].id)},
            model_version=TEST_MODEL_VERSION,
        ))
        session.add(active_test_model())
        admin = User(email="admin@example.com", full_name="Admin", role="admin", password_hash=hash_password("password123"))
        session.add(admin)
        session.commit()
        admin_headers = auth(access_for(session, admin))

    assert client.get("/api/admin/stats", headers=admin_headers).json()["stress_risk_counts"] == {"Moderate": 1}
    assert client.delete("/api/consent", headers=student_headers).status_code == 200
    assert client.get("/api/admin/stats", headers=admin_headers).json()["stress_risk_counts"] == {}


def test_admin_cannot_activate_model_without_verified_provenance(client):
    with client.session_factory() as session:
        admin = User(email="model-admin@example.com", password_hash=hash_password("password123"), full_name="Admin", role="admin")
        session.add_all([admin, ModelRegistry(version="model_v1", metrics={})])
        session.commit()
        headers = auth(access_for(session, admin))

    response = client.post("/api/admin/models/model_v1/activate", headers=headers)
    assert response.status_code == 409
    assert "provenance" in response.json()["detail"]
    assert client.post("/api/admin/models/register", headers=headers).status_code == 409
    with client.session_factory() as session:
        assert session.get(ModelRegistry, "model_v1").active is False


def test_approved_model_registration_binds_and_activates_exact_manifest(client, monkeypatch):
    monkeypatch.setattr(main_module, "model_safety_status", approved_test_model_status)
    with client.session_factory() as session:
        admin = User(email="approved-model-admin@example.com", password_hash=hash_password("password123"), full_name="Admin", role="admin")
        session.add(admin)
        session.commit()
        headers = auth(access_for(session, admin))

    registered = client.post("/api/admin/models/register", headers=headers)
    assert registered.status_code == 201
    assert registered.json() == {"version": TEST_MODEL_VERSION, "registered": True, "active": False}
    with client.session_factory() as session:
        row = session.get(ModelRegistry, TEST_MODEL_VERSION)
        assert row.provenance_sha256 == TEST_MODEL_PROVENANCE_HASH
        assert row.active is False

    activated = client.post(f"/api/admin/models/{TEST_MODEL_VERSION}/activate", headers=headers)
    assert activated.status_code == 200
    with client.session_factory() as session:
        assert session.get(ModelRegistry, TEST_MODEL_VERSION).active is True


def test_delete_my_data_removes_consent_and_records(client):
    token = register(client)
    headers = auth(token)
    grant_all(client, headers)
    client.post("/api/surveys", json={"phq9_total": 4, "gad7_total": 3, "phq9_item_9": 0}, headers=headers)
    with client.session_factory() as session:
        student = session.scalar(select(User).where(User.email == "student@example.com"))
        counselor = User(email="delete-counselor@example.com", password_hash=hash_password("password123"), full_name="Counselor", role="counselor")
        session.add(counselor)
        session.flush()
        assignment = CounselorStudentAssignment(counselor_id=counselor.id, student_id=student.id)
        session.add(assignment)
        session.commit()
        assignment_id = assignment.id
    client.delete("/api/me/data", headers=headers)
    # Account data deletion revokes the active access-token family as well as
    # removing consent and personal records.
    assert client.get("/api/me/summary", headers=headers).status_code == 401
    relogin = client.post("/api/auth/login", json={"email": "student@example.com", "password": "password123"})
    assert relogin.status_code == 200
    assert client.get("/api/me/summary", headers=auth(relogin.json()["access_token"])).status_code == 403
    with client.session_factory() as session:
        assignment = session.get(CounselorStudentAssignment, assignment_id)
        assert assignment.revoked_at is not None


def test_refresh_and_logout_revoke_cookie(client):
    register(client)
    login = client.post("/api/auth/login", json={"email": "student@example.com", "password": "password123"})
    assert login.status_code == 200
    refreshed = client.post("/api/auth/refresh")
    assert refreshed.status_code == 200
    assert client.post("/api/auth/logout").status_code == 204
    assert client.post("/api/auth/refresh").status_code == 401


def test_unapproved_model_cannot_create_prediction_or_alert(client):
    token = register(client)
    headers = auth(token)
    grant_all(client, headers)
    survey_response = client.post("/api/surveys", json={"phq9_total": 4, "gad7_total": 3, "phq9_item_9": 1}, headers=headers)
    lifestyle_response = client.post("/api/lifestyle", json={
        "sleep_hours": 7, "social_activity_per_week": 2, "attendance_percentage": 80,
        "gpa_trend": "stable", "stress_level": 3, "year_of_study": 2,
    }, headers=headers)
    prediction = request_prediction(client, headers, survey_response.json()["id"], lifestyle_response.json()["id"])
    assert prediction.status_code == 503
    with client.session_factory() as session:
        assert session.query(RiskPrediction).count() == 0
        assert session.query(Alert).count() == 0


def test_device_usage_requires_consent_and_drives_recommendations(client):
    token = register(client, "usage@example.com")
    headers = auth(token)
    payload = {
        "captured_at": "2026-11-01T10:00:00Z",
        "total_minutes": 180,
        "social_minutes": 90,
        "app_breakdown": {"com.example.video": 90},
    }
    assert client.post("/api/me/device-usage", headers=headers, json=payload).status_code == 403
    grant_all(client, headers)
    saved = client.post("/api/me/device-usage", headers=headers, json=payload)
    assert saved.status_code == 201
    recommendations = client.get("/api/me/recommendations", headers=headers)
    assert recommendations.status_code == 200
    assert recommendations.json()["usage_connected"] is True
    assert recommendations.json()["recommendations"]


def test_device_usage_idempotency_replays_same_record_and_rejects_changed_payload(client):
    token = register(client, "idempotency@example.com")
    headers = auth(token)
    grant_all(client, headers)
    payload = {
        "captured_at": "2026-11-01T10:00:00Z",
        "total_minutes": 180,
        "social_minutes": 90,
        "app_breakdown": {"com.example.video": 90},
        "idempotency_key": "294eb2b9-1102-4b2c-950a-10e03ab08e14",
    }
    first = client.post("/api/me/device-usage", headers=headers, json=payload)
    replay = client.post("/api/me/device-usage", headers=headers, json=payload)
    assert first.status_code == replay.status_code == 201
    assert first.json() == replay.json()
    assert client.post(
        "/api/me/device-usage", headers=headers,
        json={**payload, "total_minutes": 181},
    ).status_code == 409
    with client.session_factory() as session:
        assert session.query(DeviceUsageSummary).count() == 1


def test_device_usage_idempotency_is_scoped_to_authenticated_user(client):
    headers_a = auth(register(client, "idempotency-a@example.com"))
    headers_b = auth(register(client, "idempotency-b@example.com"))
    grant_all(client, headers_a)
    grant_all(client, headers_b)
    payload = {
        "captured_at": "2026-11-01T10:00:00Z",
        "total_minutes": 20,
        "social_minutes": 10,
        "app_breakdown": {"com.example.video": 10},
        "idempotency_key": "294eb2b9-1102-4b2c-950a-10e03ab08e14",
    }
    first = client.post("/api/me/device-usage", headers=headers_a, json=payload)
    second = client.post("/api/me/device-usage", headers=headers_b, json=payload)
    assert first.status_code == second.status_code == 201
    assert first.json()["id"] != second.json()["id"]
    with client.session_factory() as session:
        assert session.query(DeviceUsageSummary).count() == 2


def test_device_usage_concurrent_duplicate_requests_create_one_record(tmp_path):
    engine = create_engine(
        f"sqlite:///{(tmp_path / 'idempotency-race.sqlite3').as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    configure_sqlite_foreign_keys(engine)
    Base.metadata.create_all(engine)
    isolated_sessions = sessionmaker(bind=engine, expire_on_commit=False)

    def override_db():
        with isolated_sessions() as session:
            yield session

    main_module.app.dependency_overrides[get_db] = override_db
    main_module.app.state.limiter.reset()
    test_client = TestClient(main_module.app)
    token = register(test_client, "idempotency-race@example.com")
    headers = auth(token)
    grant_all(test_client, headers)
    payload = {
        "captured_at": "2026-11-01T10:00:00Z",
        "total_minutes": 40,
        "social_minutes": 20,
        "app_breakdown": {"com.example.video": 20},
        "idempotency_key": "294eb2b9-1102-4b2c-950a-10e03ab08e14",
    }
    barrier = Barrier(2)

    def submit():
        barrier.wait(timeout=5)
        return test_client.post("/api/me/device-usage", headers=headers, json=payload)

    try:
        with test_client:
            with ThreadPoolExecutor(max_workers=2) as pool:
                responses = list(pool.map(lambda _: submit(), range(2)))
        assert [response.status_code for response in responses] == [201, 201], [response.json() for response in responses]
        assert responses[0].json() == responses[1].json()
        with isolated_sessions() as session:
            assert session.query(DeviceUsageSummary).count() == 1
    finally:
        main_module.app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_device_usage_accepts_legacy_payload_without_idempotency_key(client):
    headers = auth(register(client, "legacy-usage@example.com"))
    grant_all(client, headers)
    payload = {
        "captured_at": "2026-11-01T10:00:00Z",
        "total_minutes": 10,
        "social_minutes": 2,
        "app_breakdown": {"com.example.video": 2},
    }
    first = client.post("/api/me/device-usage", headers=headers, json=payload)
    second = client.post("/api/me/device-usage", headers=headers, json=payload)
    assert first.status_code == second.status_code == 201
    assert first.json()["id"] != second.json()["id"]


def test_device_usage_rejects_malformed_idempotency_key(client):
    headers = auth(register(client, "malformed-usage-key@example.com"))
    grant_all(client, headers)
    payload = {
        "captured_at": "2026-11-01T10:00:00Z",
        "total_minutes": 10,
        "social_minutes": 2,
        "app_breakdown": {"com.example.video": 2},
        "idempotency_key": "private-app-usage-is-not-a-valid-key",
    }
    assert client.post("/api/me/device-usage", headers=headers, json=payload).status_code == 422
