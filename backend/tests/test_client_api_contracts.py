"""Cross-platform client route contracts against the FastAPI application.

These checks deliberately inspect the clients' declared HTTP methods and paths
instead of duplicating a second API schema. They catch accidental client/server
route drift while leaving request behavior covered by frontend and repository
tests.
"""

import re
from pathlib import Path

from backend.app.main import app


ROOT = Path(__file__).resolve().parents[2]
CLIENT_ROUTE = re.compile(r"\bapi\.(get|post|put|patch|delete)\(\s*([\"'`])(.+?)\2", re.DOTALL)
RETROFIT_ROUTE = re.compile(r"@(GET|POST|PUT|PATCH|DELETE)\(\"([^\"]+)\"\)")
ANDROID_API_FILES = (
    ROOT / "android/app/src/main/java/com/mindfulai/studentwellbeing/data/remote/MindfulAiApi.kt",
    ROOT / "android/app/src/main/java/com/mindfulai/studentwellbeing/data/remote/TokenRefreshApi.kt",
    ROOT / "android/app/src/main/java/com/mindfulcampus/guardian/GuardianApi.kt",
)


def backend_routes() -> set[tuple[str, str]]:
    return {
        (method, route.path)
        for route in app.routes
        for method in getattr(route, "methods", set())
    }


def route_exists(routes: set[tuple[str, str]], method: str, path: str) -> bool:
    """Match a client route to a registered FastAPI path, including parameters."""
    candidate = path.strip("/").split("/")
    for route_method, route_path in routes:
        if route_method != method:
            continue
        expected = route_path.strip("/").split("/")
        if len(candidate) != len(expected):
            continue
        if all(
            actual == wanted or (wanted.startswith("{") and wanted.endswith("}"))
            for actual, wanted in zip(candidate, expected)
        ):
            return True
    return False


def frontend_routes() -> set[tuple[str, str]]:
    declared = set()
    for source in (ROOT / "frontend/src").glob("*.jsx"):
        content = source.read_text(encoding="utf-8")
        for method, _quote, client_path in CLIENT_ROUTE.findall(content):
            path = re.sub(r"\$\{[^}]+\}", "{client_param}", client_path)
            if path.startswith("/"):
                # Axios is configured with baseURL=/api.
                declared.add((method.upper(), f"/api{path}"))
    return declared


def android_routes() -> set[tuple[str, str]]:
    declared = set()
    for source in ANDROID_API_FILES:
        content = source.read_text(encoding="utf-8")
        for method, client_path in RETROFIT_ROUTE.findall(content):
            declared.add((method, f"/{client_path}"))
    return declared


def assert_client_routes_exist(client: str, declared: set[tuple[str, str]]) -> None:
    routes = backend_routes()
    missing = sorted(
        (method, path)
        for method, path in declared
        if not route_exists(routes, method, path)
    )
    assert declared, f"No {client} API routes were discovered; update the contract parser."
    assert not missing, f"{client} routes missing from FastAPI: {missing}"


def test_web_client_routes_match_fastapi() -> None:
    assert_client_routes_exist("Web", frontend_routes())


def test_android_retrofit_routes_match_fastapi() -> None:
    assert_client_routes_exist("Android", android_routes())


def test_platform_critical_auth_privacy_and_submission_routes_are_present() -> None:
    routes = backend_routes()
    expected = {
        ("POST", "/api/auth/mobile/register"),
        ("POST", "/api/auth/mobile/login"),
        ("POST", "/api/auth/mobile/refresh"),
        ("POST", "/api/auth/mobile/logout"),
        ("GET", "/api/consent"),
        ("PUT", "/api/consent"),
        ("POST", "/api/surveys"),
        ("POST", "/api/lifestyle"),
        ("POST", "/api/predictions/run"),
        ("POST", "/api/me/device-usage"),
        ("DELETE", "/api/me/data"),
    }
    missing = sorted(expected - routes)
    assert not missing, f"Critical cross-platform API contract is missing: {missing}"
