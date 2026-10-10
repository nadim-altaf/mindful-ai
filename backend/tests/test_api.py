from backend.app.models import AuditLog, User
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


def test_swagger_oauth2_form_login_rejects_invalid_credentials(client):
    register(client)
    response = client.post(
        "/api/auth/token",
        data={"username": "student@example.com", "password": "wrong-password"},
    )
    assert response.status_code == 401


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


def test_privileged_roles_cannot_be_self_assigned(client):
    student_token = register(client)
    assert client.get("/api/admin/stats", headers=auth(student_token)).status_code == 403
    admin_token = register(client, "admin@example.com", "admin")
    assert client.get("/api/admin/stats", headers=auth(admin_token)).status_code == 403


def test_registered_password_is_hashed(client):
    register(client)
    with client.session_factory() as session:
        user = session.query(User).filter_by(email="student@example.com").one()
        assert user.password_hash != "password123"
        assert user.password_hash.startswith("$2")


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
