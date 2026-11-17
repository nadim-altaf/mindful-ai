from datetime import datetime, timezone

from sqlalchemy import select

from backend.app.models import (
    Alert,
    AuditLog,
    Consent,
    DeviceUsageSummary,
    DistractionLog,
    FocusSession,
    GuardianSettings,
    JournalEntry,
    LifestyleLog,
    PasswordResetToken,
    PlannerPreference,
    RefreshToken,
    RiskPrediction,
    StudyTask,
    SurveyResponse,
    User,
    WellbeingGoal,
)
from backend.app.security import create_access_token, hash_password


def register(client, email="student@example.com", role="student"):
    response = client.post("/api/auth/register", json={"email": email, "password": "password123", "full_name": "Test User", "role": role})
    assert response.status_code == 201
    return response.json()["access_token"]


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_registration_login_and_role_restriction(client):
    token = register(client)
    login = client.post("/api/auth/login", json={"email": "student@example.com", "password": "password123"})
    assert login.status_code == 200
    assert client.get("/api/counselor/students", headers=auth(token)).status_code == 403


def test_swagger_oauth2_form_login_and_protected_endpoint(client):
    register(client)
    form_login = client.post(
        "/api/auth/token",
        data={"username": "student@example.com", "password": "password123"},
    )
    assert form_login.status_code == 200
    oauth_token = form_login.json()["access_token"]
    assert oauth_token
    assert client.post("/api/predictions/run").status_code == 401
    headers = auth(oauth_token)
    assert client.post("/api/consent", headers=headers).status_code == 200
    assert client.post(
        "/api/surveys",
        json={"phq9_total": 4, "gad7_total": 3, "phq9_item_9": 0},
        headers=headers,
    ).status_code == 200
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
    ).status_code == 200
    assert client.post("/api/predictions/run", headers=headers).status_code == 200
    summary = client.get("/api/me/summary", headers=headers)
    assert summary.status_code == 200
    assert summary.json()["latest_prediction"]["stress_risk"]
    assert summary.json()["changes"]["available"] is False


def test_summary_reports_real_changes_after_second_checkin(client):
    token = register(client)
    headers = auth(token)
    assert client.post("/api/consent", headers=headers).status_code == 200
    survey = {"phq9_total": 4, "gad7_total": 3, "phq9_item_9": 0}
    lifestyle = {
        "sleep_hours": 7,
        "social_activity_per_week": 2,
        "attendance_percentage": 80,
        "gpa_trend": "stable",
        "stress_level": 3,
        "year_of_study": 2,
    }
    assert client.post("/api/surveys", json=survey, headers=headers).status_code == 200
    assert client.post("/api/lifestyle", json=lifestyle, headers=headers).status_code == 200
    assert client.post("/api/predictions/run", headers=headers).status_code == 200
    survey["phq9_total"] = 10
    lifestyle["sleep_hours"] = 5
    lifestyle["stress_level"] = 5
    assert client.post("/api/surveys", json=survey, headers=headers).status_code == 200
    assert client.post("/api/lifestyle", json=lifestyle, headers=headers).status_code == 200
    assert client.post("/api/predictions/run", headers=headers).status_code == 200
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
    assert client.post("/api/consent", headers=headers).status_code == 200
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
    assert client.post(
        "/api/auth/mobile/refresh",
        json={"refresh_token": body["refresh_token"]},
    ).status_code == 401


def test_consent_rule_does_not_save_survey(client):
    token = register(client)
    survey = {"phq9_total": 4, "gad7_total": 3, "phq9_item_9": 0}
    response = client.post("/api/surveys", json=survey, headers=auth(token))
    assert response.status_code == 403
    client.post("/api/consent", headers=auth(token))
    saved = client.post("/api/surveys", json=survey, headers=auth(token))
    assert saved.status_code == 200
    client.delete("/api/consent", headers=auth(token))
    assert client.post("/api/surveys", json=survey, headers=auth(token)).status_code == 403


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
    assert client.post("/api/consent", headers=headers).status_code == 200
    response = client.post("/api/predict", json=payload, headers=headers)
    assert response.status_code == 200
    assert response.json()["persisted"] is False


def test_wellbeing_assistant_is_consent_gated_and_safety_bounded(client):
    token = register(client)
    headers = auth(token)
    payload = {"message": "I cannot stay safe tonight"}
    assert client.post("/api/me/assistant", json=payload, headers=headers).status_code == 403
    assert client.post("/api/consent", headers=headers).status_code == 200
    response = client.post("/api/me/assistant", json=payload, headers=headers)
    assert response.status_code == 200
    assert response.json()["safety_escalation"] is True
    assert response.json()["automated_outreach"] is False


def test_wellbeing_assistant_escalates_common_crisis_phrases(client):
    token = register(client)
    headers = auth(token)
    assert client.post("/api/consent", headers=headers).status_code == 200
    for message in ("I feel suicidal", "I want to die", "how can I overdose"):
        response = client.post("/api/me/assistant", json={"message": message}, headers=headers)
        assert response.status_code == 200
        assert response.json()["safety_escalation"] is True
        assert response.json()["automated_outreach"] is False
        assert "emergency" in response.json()["response"].lower()


def test_delete_my_data_removes_all_student_owned_records_and_blocks_sync(client):
    token = register(client)
    headers = auth(token)
    assert client.post("/api/consent", headers=headers).status_code == 200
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

    assert client.delete("/api/me/data", headers=headers).status_code == 200
    with client.session_factory() as session:
        user = session.scalar(select(User).where(User.email == "student@example.com"))
        for model in (
            Consent, SurveyResponse, LifestyleLog, RiskPrediction, Alert, RefreshToken,
            PasswordResetToken, GuardianSettings, FocusSession, JournalEntry,
            WellbeingGoal, StudyTask, PlannerPreference, DistractionLog, DeviceUsageSummary,
        ):
            assert session.query(model).filter_by(user_id=user.id).count() == 0
    assert client.get("/api/me/privacy", headers=headers).json()["consent_active"] is False
    assert client.post("/api/me/device-usage", json={
        "captured_at": "2026-11-03T10:00:00Z", "total_minutes": 1, "social_minutes": 0, "app_breakdown": {},
    }, headers=headers).status_code == 403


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


def test_privileged_roles_cannot_be_self_assigned(client):
    student_token = register(client)
    assert client.get("/api/admin/stats", headers=auth(student_token)).status_code == 403
    admin_token = register(client, "admin@example.com", "admin")
    assert client.get("/api/admin/stats", headers=auth(admin_token)).status_code == 403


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
        token = create_access_token(str(counselor.id), counselor.role)

    headers = auth(token)
    assert client.post("/api/consent", headers=headers).status_code == 403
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
        assert user.password_hash.startswith("$2")


def test_guardian_settings_focus_report_and_journal_are_consent_and_owner_scoped(client):
    token = register(client)
    headers = auth(token)
    assert client.get("/api/me/guardian/settings", headers=headers).status_code == 403
    assert client.post("/api/consent", headers=headers).status_code == 200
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
    client.post("/api/consent", headers=auth(first_token))
    entry = client.post("/api/me/journal", headers=auth(first_token), json={"content": "Private"}).json()
    second_token = register(client, "second@example.com")
    client.post("/api/consent", headers=auth(second_token))
    assert client.patch(f"/api/me/journal/{entry['id']}", headers=auth(second_token), json={"content": "No"}).status_code == 404
    assert client.delete(f"/api/me/journal/{entry['id']}", headers=auth(second_token)).status_code == 404


def test_goals_are_consent_owned_and_progress_uses_real_focus_sessions(client):
    token = register(client, "goals@example.com")
    headers = auth(token)
    payload = {"goal_type": "focus_minutes", "title": "Study focus", "target_value": 30, "unit": "minutes", "period_days": 7}
    assert client.post("/api/me/goals", json=payload, headers=headers).status_code == 403
    client.post("/api/consent", headers=headers)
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
    client.post("/api/consent", headers=headers)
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
    with client.session_factory() as session:
        counselor = User(email="counselor@example.com", full_name="Counselor", role="counselor", password_hash=hash_password("password123"))
        session.add(counselor)
        session.commit()
        counselor_token = create_access_token(str(counselor.id), counselor.role)
        student = session.query(User).filter_by(email="student@example.com").one()
        student_id = student.id
    response = client.get(f"/api/counselor/students/{student_id}", headers=auth(counselor_token))
    assert response.status_code == 200
    with client.session_factory() as session:
        event = session.query(AuditLog).filter_by(action="view_individual_record", target_user_id=student_id).one()
        assert event.actor_id is not None


def test_delete_my_data_removes_consent_and_records(client):
    token = register(client)
    headers = auth(token)
    client.post("/api/consent", headers=headers)
    client.post("/api/surveys", json={"phq9_total": 4, "gad7_total": 3, "phq9_item_9": 0}, headers=headers)
    client.delete("/api/me/data", headers=headers)
    assert client.get("/api/me/summary", headers=headers).status_code == 403


def test_refresh_and_logout_revoke_cookie(client):
    register(client)
    login = client.post("/api/auth/login", json={"email": "student@example.com", "password": "password123"})
    assert login.status_code == 200
    refreshed = client.post("/api/auth/refresh")
    assert refreshed.status_code == 200
    assert client.post("/api/auth/logout").status_code == 204
    assert client.post("/api/auth/refresh").status_code == 401


def test_safety_rule_creates_alert(client):
    token = register(client)
    headers = auth(token)
    client.post("/api/consent", headers=headers)
    client.post("/api/surveys", json={"phq9_total": 4, "gad7_total": 3, "phq9_item_9": 1}, headers=headers)
    client.post("/api/lifestyle", json={
        "sleep_hours": 7, "social_activity_per_week": 2, "attendance_percentage": 80,
        "gpa_trend": "stable", "stress_level": 3, "year_of_study": 2,
    }, headers=headers)
    prediction = client.post("/api/predictions/run", headers=headers)
    assert prediction.status_code == 200
    assert prediction.json()["safety_message"]
    with client.session_factory() as session:
        assert session.query(__import__("backend.app.models", fromlist=["Alert"]).Alert).count() == 1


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
    client.post("/api/consent", headers=headers)
    saved = client.post("/api/me/device-usage", headers=headers, json=payload)
    assert saved.status_code == 201
    recommendations = client.get("/api/me/recommendations", headers=headers)
    assert recommendations.status_code == 200
    assert recommendations.json()["usage_connected"] is True
    assert recommendations.json()["recommendations"]
