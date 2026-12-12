from __future__ import annotations

import logging
from collections.abc import Callable

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.logging import log_event
from app.core.security import TokenError, decode_token
from app.db.base import get_db
from app.models import User

log = logging.getLogger("disasteros.auth")
bearer = HTTPBearer(auto_error=False)

COMMAND = ("COMMAND_CENTER", "ADMIN")
FIELD_STAFF = ("RESPONDER", "COMMAND_CENTER", "ADMIN")
ANY_ROLE = ("CITIZEN", "RESPONDER", "COMMAND_CENTER", "ADMIN")


def api_error(code: int, err: str, message: str) -> HTTPException:
    return HTTPException(status_code=code, detail={"code": err, "message": message})


def user_from_token(db: Session, token: str) -> User:
    try:
        claims = decode_token(token, "access")
    except TokenError as exc:
        log_event(log, "auth failure", logging.WARNING, reason=str(exc))
        raise api_error(401, "TOKEN_EXPIRED" if "expired" in str(exc) else "INVALID_TOKEN", str(exc)) from exc
    user = db.get(User, str(claims.get("sub")))
    if user is None or not user.is_active or user.token_version != claims.get("tv"):
        log_event(log, "auth failure", logging.WARNING, reason="unknown or revoked user")
        raise api_error(401, "INVALID_TOKEN", "session is no longer valid")
    return user


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if creds is None or not creds.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "AUTH_REQUIRED", "message": "authentication required"},
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user_from_token(db, creds.credentials)


def require_roles(*roles: str) -> Callable[..., User]:
    def dep(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            log_event(log, "authorization denied", logging.WARNING, role=user.role, required=",".join(roles))
            raise api_error(403, "FORBIDDEN", f"requires role {' or '.join(roles)}")
        return user

    return dep
