"""OpenAPI and isolated request/response journey contract checks.

The generated FastAPI OpenAPI document is the server-side source of truth.
Client serializer output and frontend request construction are verified in
their native test suites; these tests cover server schema and real API behavior.
"""

from backend.app.main import app
from backend.app.models import RiskPrediction


OPENAPI = app.openapi()
SCHEMAS = OPENAPI["components"]["schemas"]


def _resolve(schema: dict) -> dict:
    reference = schema.get("$ref")
    if not reference:
        return schema
    name = reference.rsplit("/", 1)[-1]
    return SCHEMAS[name]


def _request(path: str, method: str) -> dict:
    schema = OPENAPI["paths"][path][method.lower()]["requestBody"]["content"]["application/json"]["schema"]
    return _resolve(schema)


def _response(path: str, method: str, status: str = "200") -> dict:
    response = OPENAPI["paths"][path][method.lower()]["responses"][status]
    schema = response.get("content", {}).get("application/json", {}).get("schema", {})
    return _resolve(schema) if schema else {}


def _properties(schema: dict) -> dict:
    return _resolve(schema).get("properties", {})


def test_auth_consent_and_assessment_openapi_payload_shapes() -> None:
    register = _request("/api/auth/mobile/register", "post")
    assert set(register["required"]) == {"email", "password", "full_name"}
    assert set(register["properties"]) == {"email", "password", "full_name", "role"}
    assert register["properties"]["role"]["const"] == "student"

    login = _request("/api/auth/mobile/login", "post")
    assert set(login["required"]) == {"email", "password"}
    assert set(login["properties"]) == {"email", "password"}

    for path in ("/api/auth/mobile/refresh", "/api/auth/mobile/logout"):
        schema = _request(path, "post")
        assert schema["required"] == ["refresh_token"]
        assert schema["properties"]["refresh_token"]["type"] == "string"

    mobile_response = _response("/api/auth/mobile/login", "post")
    assert set(mobile_response["required"]) == {"access_token", "role", "email", "refresh_token"}
    assert mobile_response["properties"]["role"]["enum"] == ["student", "counselor", "admin"]

    consent = _request("/api/consent", "put")
    purpose_schema = consent["properties"]["purposes"]
    purpose_names = _resolve(purpose_schema["propertyNames"])["enum"]
    assert set(purpose_names) == {
        "wellbeing_assessments", "device_usage", "journal_lifestyle", "cloud_companion"
    }
    assert purpose_schema["additionalProperties"] == {"type": "boolean"}
    assert _request("/api/consent/{purpose}", "patch")["properties"]["granted"]["type"] == "boolean"
    consent_status = SCHEMAS["ConsentPurposeStatus"]["properties"]
    assert consent_status["granted"]["type"] == "boolean"
    assert consent_status["explicitly_set"]["type"] == "boolean"
    assert {item.get("type") for item in consent_status["version"]["anyOf"]} == {"string", "null"}
    assert {item.get("type") for item in consent_status["updated_at"]["anyOf"]} == {"string", "null"}

    survey = _request("/api/surveys", "post")
    assert set(survey["required"]) == {"phq9_total", "gad7_total", "phq9_item_9"}
    assert all(survey["properties"][field]["type"] == "integer" for field in survey["required"])

    lifestyle = _request("/api/lifestyle", "post")
    assert set(lifestyle["required"]) == {
        "sleep_hours", "social_activity_per_week", "attendance_percentage",
        "gpa_trend", "stress_level", "year_of_study",
    }
    assert lifestyle["properties"]["gpa_trend"]["enum"] == ["improving", "stable", "declining"]


def test_prediction_deletion_usage_and_guardian_openapi_shapes() -> None:
    prediction = _request("/api/predictions/run", "post")
    assert set(prediction["required"]) == {"survey_id", "lifestyle_id"}
    assert all(prediction["properties"][key]["type"] == "integer" for key in prediction["required"])
    prediction_response = _response("/api/predictions/run", "post")
    assert set(prediction_response["required"]) == {
        "stress_risk", "anxiety_risk", "depression_risk", "confidence", "top_factors"
    }
    assert prediction_response["properties"]["stress_risk"]["enum"] == ["Low", "Moderate", "High"]
    assert {item.get("type") for item in prediction_response["properties"]["safety_message"]["anyOf"]} == {"string", "null"}

    usage = _request("/api/me/device-usage", "post")
    assert set(usage["required"]) == {"captured_at", "total_minutes", "social_minutes"}
    assert usage["properties"]["source"]["const"] == "android_usage_stats"
    assert usage["properties"]["app_breakdown"]["additionalProperties"] == {"type": "integer"}
    assert "idempotency_key" not in usage["required"]  # Backward compatible for older Android clients.
    assert {entry.get("format") for entry in usage["properties"]["idempotency_key"]["anyOf"]} == {"uuid", None}
    assert _response("/api/me/device-usage", "post", "201")["additionalProperties"] == {"type": "integer"}

    guardian = _request("/api/me/guardian/settings", "put")
    assert set(guardian["required"]) == {
        "social_limit_minutes", "warning_threshold_percent", "focus_goal_minutes",
        "screen_goal_minutes", "sleep_goal_hours", "break_goal_minutes",
    }
    deletion = _response("/api/me/data", "delete")
    assert deletion["additionalProperties"] == {"type": "boolean"}


def test_mobile_auth_consent_assessment_usage_and_deletion_journey(client) -> None:
    register_response = client.post("/api/auth/mobile/register", json={
        "email": "payload-contract@example.com",
        "password": "password123",
        "full_name": "Payload Contract",
    })
    assert register_response.status_code == 201
    registered = register_response.json()
    assert set(registered) == {"access_token", "refresh_token", "token_type", "role", "email"}
    assert registered["role"] == "student"
    assert registered["token_type"] == "bearer"

    login = client.post("/api/auth/mobile/login", json={
        "email": "payload-contract@example.com", "password": "password123"
    })
    assert login.status_code == 200
    login_data = login.json()
    assert login_data["email"] == "payload-contract@example.com"

    refresh = client.post("/api/auth/mobile/refresh", json={"refresh_token": login_data["refresh_token"]})
    assert refresh.status_code == 200
    refreshed = refresh.json()
    assert set(refreshed) == {"access_token", "refresh_token", "token_type", "role", "email"}
    headers = {"Authorization": f"Bearer {refreshed['access_token']}"}
    assert client.get("/api/consent", headers=headers).status_code == 200
    malformed_auth = client.get("/api/me/privacy", headers={"Authorization": "Bearer malformed"})
    assert malformed_auth.status_code == 401
    assert isinstance(malformed_auth.json().get("detail"), str)

    choices = {
        "wellbeing_assessments": True,
        "device_usage": False,
        "journal_lifestyle": False,
        "cloud_companion": False,
    }
    consent_response = client.put("/api/consent", headers=headers, json={"purposes": choices})
    assert consent_response.status_code == 200
    purposes = consent_response.json()["purposes"]
    assert set(purposes) == set(choices)
    assert purposes["wellbeing_assessments"]["granted"] is True
    assert purposes["device_usage"]["granted"] is False

    survey_response = client.post("/api/surveys", headers=headers, json={
        "phq9_total": 3, "gad7_total": 2, "phq9_item_9": 0,
    })
    assert survey_response.status_code == 200
    survey_id = survey_response.json()["id"]
    assert isinstance(survey_id, int)
    lifestyle_payload = {
        "sleep_hours": 7.0,
        "social_activity_per_week": 3,
        "attendance_percentage": 85.0,
        "gpa_trend": "stable",
        "stress_level": 2,
        "year_of_study": 2,
    }
    lifestyle_denied = client.post("/api/lifestyle", headers=headers, json=lifestyle_payload)
    assert lifestyle_denied.status_code == 403
    assert isinstance(lifestyle_denied.json().get("detail"), str)
    prediction_denied = client.post("/api/predictions/run", headers=headers, json={
        "survey_id": survey_id, "lifestyle_id": 1,
    })
    assert prediction_denied.status_code == 403
    assert isinstance(prediction_denied.json().get("detail"), str)

    grant_lifestyle = client.patch("/api/consent/journal_lifestyle", headers=headers, json={"granted": True})
    assert grant_lifestyle.status_code == 200
    lifestyle_response = client.post("/api/lifestyle", headers=headers, json=lifestyle_payload)
    assert lifestyle_response.status_code == 200
    lifestyle_id = lifestyle_response.json()["id"]
    assert isinstance(lifestyle_id, int)

    # The valid payload reaches the existing fail-closed governance gate in this
    # isolated fixture: there is no approved model registered for the test user.
    prediction_response = client.post("/api/predictions/run", headers=headers, json={
        "survey_id": survey_id, "lifestyle_id": lifestyle_id,
    })
    assert prediction_response.status_code == 503
    assert "governance" in prediction_response.json()["detail"].lower()
    with client.session_factory() as session:
        assert session.query(RiskPrediction).count() == 0

    usage_payload = {
        "captured_at": "2026-12-18T12:00:00Z",
        "total_minutes": 60,
        "social_minutes": 20,
        "app_breakdown": {"com.example.video": 20},
        "source": "android_usage_stats",
        "idempotency_key": "294eb2b9-1102-4b2c-950a-10e03ab08e14",
    }
    assert client.post("/api/me/device-usage", headers=headers, json=usage_payload).status_code == 403
    assert client.patch("/api/consent/device_usage", headers=headers, json={"granted": True}).status_code == 200
    usage_response = client.post("/api/me/device-usage", headers=headers, json=usage_payload)
    assert usage_response.status_code == 201
    assert isinstance(usage_response.json()["id"], int)
    assert client.post("/api/me/device-usage", headers=headers, json=usage_payload).json() == usage_response.json()
    assert client.delete("/api/consent/device_usage", headers=headers).status_code == 200
    assert client.post("/api/me/device-usage", headers=headers, json=usage_payload).status_code == 403

    logout = client.post("/api/auth/mobile/logout", json={"refresh_token": refreshed["refresh_token"]})
    assert logout.status_code == 204
    assert client.get("/api/consent", headers=headers).status_code == 401

    # A fresh login restores the session but not the deleted account data.
    relogin = client.post("/api/auth/mobile/login", json={
        "email": "payload-contract@example.com", "password": "password123"
    })
    assert relogin.status_code == 200
    deletion_headers = {"Authorization": f"Bearer {relogin.json()['access_token']}"}
    deletion = client.delete("/api/me/data", headers=deletion_headers)
    assert deletion.status_code == 200
    assert deletion.json() == {"deleted": True}
    assert client.get("/api/me/privacy", headers=deletion_headers).status_code == 401
