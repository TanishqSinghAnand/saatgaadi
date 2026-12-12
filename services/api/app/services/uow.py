"""Commit helper: realtime events are published only after the transaction commits."""

from __future__ import annotations

from typing import Any

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models import Counter
from app.services.realtime import hub


def queue_event(
    db: Session,
    event_type: str,
    data: dict[str, Any],
    channels: tuple[str, ...] = ("command",),
    responder_id: str | None = None,
) -> None:
    db.info.setdefault("rt_events", []).append((event_type, data, channels, responder_id))


def commit(db: Session) -> None:
    db.commit()
    events = db.info.pop("rt_events", [])
    for event_type, data, channels, responder_id in events:
        hub.publish(event_type, data, channels, responder_id)


def rollback(db: Session) -> None:
    db.rollback()
    db.info.pop("rt_events", None)


def next_counter(db: Session, name: str) -> int:
    """Monotonic counter that works on SQLite and PostgreSQL (row lock via UPDATE)."""
    row = db.get(Counter, name)
    if row is None:
        row = Counter(name=name, value=0)
        db.add(row)
        db.flush()
    db.execute(update(Counter).where(Counter.name == name).values(value=Counter.value + 1))
    db.refresh(row)
    return row.value
