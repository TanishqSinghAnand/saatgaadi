"""Test fixtures: a fresh SQLite database (or TEST_DATABASE_URL) built with the real Alembic migration
and the real demo seed, shared by the session; tests that mutate state call `reset`."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

_tmp = Path(tempfile.mkdtemp(prefix="disasteros-test-"))
os.environ.update(
    {
        "APP_ENV": "test",
        # TEST_DATABASE_URL runs the suite on a real (throwaway!) PostgreSQL/PostGIS database instead.
        "DATABASE_URL": os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{(_tmp / 'test.db').as_posix()}",
        "JWT_SECRET": "test-secret-0123456789-0123456789-0123456789",
        "DEMO_MODE": "true",
        "RUN_MIGRATIONS_ON_START": "true",
        "SEED_ON_START": "true",
        "SIMULATION_AUTORUN_INTERVAL_S": "3600",
        "AI_PROVIDER": "none",
        "STORAGE_LOCAL_DIR": str(_tmp / "storage"),
        "AUTH_RATE_LIMIT_PER_MIN": "1000",
    }
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.canonical import compute_checksum, sign_checksum  # noqa: E402
from app.db.base import SessionLocal  # noqa: E402
from app.main import create_app  # noqa: E402

PASSWORD = "DemoPass!2026"


@pytest.fixture(scope="session")
def client() -> Iterator[TestClient]:
    with TestClient(create_app()) as c:
        yield c


def token_for(client: TestClient, email: str) -> str:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return str(r.json()["accessToken"])


@pytest.fixture(scope="session")
def tokens(client: TestClient) -> dict[str, str]:
    return {
        role: token_for(client, f"{role}@demo.local")
        for role in ("command", "admin", "responder", "responder2", "citizen", "citizen2")
    }


def auth(tokens: dict[str, str], who: str, **extra: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tokens[who]}", **extra}


@pytest.fixture
def reset(client: TestClient, tokens: dict[str, str]) -> None:
    r = client.post("/api/v1/demo/reset", headers=auth(tokens, "command"))
    assert r.status_code == 200, r.text


@pytest.fixture
def db() -> Iterator[Any]:
    s = SessionLocal()
    try:
        yield s
    finally:
        s.close()


_counter = {"n": 0}


def make_packet(
    ptype: str,
    device: str,
    payload: dict[str, Any],
    lat: float | None = 30.699,
    lng: float | None = 76.8148,
    priority: str = "P1",
    user_id: str | None = None,
    device_key: str | None = None,
    created: str = "2026-09-30T08:00:00.000Z",
    expires: str = "2099-01-01T00:00:00.000Z",
    ttl: int = 8,
) -> dict[str, Any]:
    """Build a protocol-v1 packet exactly like packages/shared createPacket()."""
    _counter["n"] += 1
    body = {
        "protocol": 1,
        "id": f"{ptype[:3].upper()}-{device.replace('-', '')[-6:]}-t{_counter['n']:05d}",
        "type": ptype,
        "sourceDeviceId": device,
        "sourceUserId": user_id,
        "createdAt": created,
        "updatedAt": created,
        "expiresAt": expires,
        "latitude": lat,
        "longitude": lng,
        "priority": priority,
        "version": 1,
        "payload": payload,
    }
    checksum = compute_checksum(body)
    return {
        **body,
        "checksum": checksum,
        "signature": sign_checksum(device_key, checksum) if device_key else None,
        "ttl": ttl,
        "hopCount": 0,
        "relayPath": [{"deviceId": device, "at": created, "transport": "ORIGIN"}],
        "lastKnownStatus": "STORED",
    }


def relay(packet: dict[str, Any], *devices: str) -> dict[str, Any]:
    """Apply relay bookkeeping for each hop (ttl-1, hop+1, path += device)."""
    p = dict(packet)
    for d in devices:
        p = {
            **p,
            "ttl": max(0, p["ttl"] - 1),
            "hopCount": p["hopCount"] + 1,
            "relayPath": [*p["relayPath"], {"deviceId": d, "at": p["createdAt"], "transport": "NEARBY"}],
            "lastKnownStatus": "RELAYING",
        }
    return p
