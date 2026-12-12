from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import auth


def test_login_and_me(client: TestClient, tokens: dict[str, str]) -> None:
    r = client.get("/api/v1/me", headers=auth(tokens, "responder"))
    assert r.status_code == 200
    body = r.json()
    assert body["role"] == "RESPONDER"
    assert body["responder"]["callsign"] == "Rescue Team 07"


def test_bad_credentials_and_missing_token(client: TestClient) -> None:
    r = client.post("/api/v1/auth/login", json={"email": "command@demo.local", "password": "wrong-password"})
    assert r.status_code == 401
    assert r.json()["detail"]["code"] == "INVALID_CREDENTIALS"
    assert client.get("/api/v1/me").status_code == 401
    assert (
        client.get("/api/v1/me", headers={"Authorization": "Bearer not-a-jwt"}).json()["detail"]["code"]
        == "INVALID_TOKEN"
    )


def test_register_creates_citizen_only(client: TestClient) -> None:
    r = client.post(
        "/api/v1/auth/register",
        json={"email": "new.person@example.org", "password": "longenough1", "name": "New Person"},
    )
    assert r.status_code == 201, r.text
    assert r.json()["user"]["role"] == "CITIZEN"
    dup = client.post(
        "/api/v1/auth/register", json={"email": "new.person@example.org", "password": "longenough1", "name": "Again"}
    )
    assert dup.status_code == 409
    weak = client.post("/api/v1/auth/register", json={"email": "x@example.org", "password": "short", "name": "X"})
    assert weak.status_code == 422


def test_refresh_and_revocation(client: TestClient) -> None:
    client.post(
        "/api/v1/auth/register", json={"email": "revoke.me@example.org", "password": "longenough1", "name": "Revoke Me"}
    )
    login = client.post("/api/v1/auth/login", json={"email": "revoke.me@example.org", "password": "longenough1"}).json()
    r = client.post("/api/v1/auth/refresh", json={"refreshToken": login["refreshToken"]})
    assert r.status_code == 200
    access = r.json()["accessToken"]
    assert client.post("/api/v1/auth/logout-all", headers={"Authorization": f"Bearer {access}"}).status_code == 200
    # every earlier token is now revoked
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {access}"}).status_code == 401
    assert client.post("/api/v1/auth/refresh", json={"refreshToken": login["refreshToken"]}).status_code == 401


def test_role_based_access(client: TestClient, tokens: dict[str, str]) -> None:
    citizen = auth(tokens, "citizen")
    for path in (
        "/api/v1/metrics",
        "/api/v1/audit",
        "/api/v1/resources",
        "/api/v1/responders",
        "/api/v1/simulation/state",
    ):
        assert client.get(path, headers=citizen).status_code == 403, path
    assert (
        client.post(
            "/api/v1/alerts",
            headers=citizen,
            json={"title": "x", "polygon": [[76.7, 30.7], [76.8, 30.7], [76.8, 30.8], [76.7, 30.7]]},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/simulation/network", headers=auth(tokens, "responder"), json={"state": "OFFLINE"}
        ).status_code
        == 403
    )
    assert client.get("/api/v1/metrics", headers=auth(tokens, "command")).status_code == 200


def test_validation_rejects_bad_coordinates(client: TestClient, tokens: dict[str, str]) -> None:
    r = client.post(
        "/api/v1/incidents", headers=auth(tokens, "citizen"), json={"type": "FIRE", "lat": 123, "lng": 76.8}
    )
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "VALIDATION_ERROR"


def test_production_refuses_published_demo_password() -> None:
    import pytest

    from app.core import config
    from app.core.config import Settings

    strong = "x" * 48
    with pytest.raises(RuntimeError, match="DEMO_PASSWORD"):
        Settings(app_env="production", jwt_secret=strong, demo_mode=True).validate_for_runtime()
    with pytest.raises(RuntimeError, match="DEMO_PASSWORD"):
        Settings(app_env="production", jwt_secret=strong, demo_mode=False, seed_on_start=True).validate_for_runtime()
    with pytest.raises(RuntimeError, match="12 characters"):
        Settings(app_env="production", jwt_secret=strong, demo_password="short").validate_for_runtime()
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        Settings(
            app_env="production", jwt_secret=config._DEV_JWT_SECRET, demo_mode=False, seed_on_start=False
        ).validate_for_runtime()
    # allowed: a private demo password, or demo data switched off
    Settings(app_env="production", jwt_secret=strong, demo_password="a-private-demo-pass").validate_for_runtime()
    Settings(app_env="production", jwt_secret=strong, demo_mode=False, seed_on_start=False).validate_for_runtime()
