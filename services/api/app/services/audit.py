from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.orm import Session

from app.core.logging import log_event, request_id_var
from app.core.timeutil import new_id, utcnow
from app.models import AuditLog, User

log = logging.getLogger("disasteros.audit")


def actor_label(user: User | None) -> str:
    if user is None:
        return "system"
    return f"{user.name} ({user.role.lower().replace('_', ' ')})"


def audit(
    db: Session,
    user: User | None,
    action: str,
    entity_type: str,
    entity_id: str | None,
    details: dict[str, Any] | None = None,
    label: str | None = None,
) -> AuditLog:
    """Record an operational action. Details must not contain personal data."""
    entry = AuditLog(
        id=new_id("AUD"),
        actor_user_id=user.id if user else None,
        actor_label=label or actor_label(user),
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details or {},
        request_id=request_id_var.get(),
        created_at=utcnow(),
    )
    db.add(entry)
    log_event(log, "audit", action=action, entity_type=entity_type, entity_id=entity_id, actor=entry.actor_label)
    return entry
