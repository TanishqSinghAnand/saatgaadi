from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import api_error, get_current_user
from app.core.logging import log_event
from app.core.security import (
    TokenError,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    new_device_key,
    verify_password,
)
from app.core.timeutil import iso, utcnow
from app.db.base import get_db
from app.models import Device, Responder, User
from app.schemas.requests import DeviceRegisterIn, LoginIn, RefreshIn, RegisterIn
from app.services.audit import audit
from app.services.serializers import responder_dict, user_dict
from app.services.uow import commit

router = APIRouter(tags=["auth"])
log = logging.getLogger("disasteros.auth")


def _tokens(user: User) -> dict[str, Any]:
    from app.core.config import get_settings

    return {
        "accessToken": create_access_token(user.id, user.role, user.token_version),
        "refreshToken": create_refresh_token(user.id, user.token_version),
        "tokenType": "bearer",
        "expiresIn": get_settings().jwt_access_ttl_min * 60,
        "user": user_dict(user),
    }


@router.post("/auth/register", status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Public sign-up creates CITIZEN accounts only; staff roles are granted by an admin."""
    if db.scalar(select(User).where(User.email == body.email)):
        raise api_error(409, "EMAIL_TAKEN", "an account with this email already exists")
    import uuid

    user = User(
        id=f"usr-{uuid.uuid4().hex[:12]}",
        email=body.email,
        name=body.name,
        password_hash=hash_password(body.password),
        role="CITIZEN",
        language=body.language,
        phone=body.phone,
        created_at=utcnow(),
    )
    db.add(user)
    audit(db, user, "auth.register", "user", user.id, {})
    commit(db)
    return _tokens(user)


@router.post("/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    user = db.scalar(select(User).where(User.email == body.email))
    if user is None or not user.is_active or not verify_password(body.password, user.password_hash):
        log_event(log, "login failed", logging.WARNING)
        raise api_error(401, "INVALID_CREDENTIALS", "email or password is incorrect")
    user.last_login_at = utcnow()
    commit(db)
    return _tokens(user)


@router.post("/auth/refresh")
def refresh(body: RefreshIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        claims = decode_token(body.refresh_token, "refresh")
    except TokenError as exc:
        raise api_error(401, "INVALID_REFRESH_TOKEN", str(exc)) from exc
    user = db.get(User, str(claims.get("sub")))
    if user is None or not user.is_active or user.token_version != claims.get("tv"):
        raise api_error(401, "INVALID_REFRESH_TOKEN", "session revoked")
    return _tokens(user)


@router.post("/auth/logout-all")
def logout_all(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    """Revoke every token issued to this user (e.g. lost phone)."""
    user.token_version += 1
    audit(db, user, "auth.revoke_all", "user", user.id, {})
    commit(db)
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    out = user_dict(user)
    if user.responder_id:
        rsp = db.get(Responder, user.responder_id)
        out["responder"] = responder_dict(rsp) if rsp else None
    return out


@router.post("/devices/register")
def register_device(
    body: DeviceRegisterIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    """Issue the per-device packet signing key. Re-registering rotates the key."""
    dev = db.get(Device, body.device_id)
    if dev is None:
        dev = Device(id=body.device_id, created_at=utcnow(), packet_key=new_device_key())
        db.add(dev)
    elif dev.user_id != user.id:
        dev.packet_key = new_device_key()
    dev.user_id = user.id
    dev.platform = body.platform
    dev.app_version = body.app_version
    dev.is_gateway = body.is_gateway
    dev.last_seen_at = utcnow()
    audit(db, user, "device.registered", "device", dev.id, {"platform": dev.platform})
    commit(db)
    return {"deviceId": dev.id, "packetKey": dev.packet_key, "registeredAt": iso(dev.created_at)}
