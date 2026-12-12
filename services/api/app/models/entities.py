"""ORM models (normalised PostgreSQL/PostGIS schema, portable to SQLite for tests).

Enum-like columns are stored as short strings validated by Pydantic schemas; the
allowed values live in app/models/enums.py and mirror packages/shared.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, deferred, mapped_column

from app.core.timeutil import utcnow
from app.db.base import Base
from app.db.types import Geo, JSONType, UTCDateTime


def _now() -> datetime:
    return utcnow()


# ------------------------------------------------------------------ identity
class Role(Base):
    __tablename__ = "roles"
    name: Mapped[str] = mapped_column(String(32), primary_key=True)
    description: Mapped[str] = mapped_column(String(200))
    permissions: Mapped[list[str]] = mapped_column(JSONType, default=list)


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(ForeignKey("roles.name"), index=True)
    responder_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    language: Mapped[str] = mapped_column(String(8), default="en")
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    home_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    home_lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    token_version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)
    last_login_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class Device(Base):
    __tablename__ = "devices"
    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    packet_key: Mapped[str] = mapped_column(String(128))
    platform: Mapped[str] = mapped_column(String(32), default="android")
    app_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_gateway: Mapped[bool] = mapped_column(Boolean, default=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False)
    last_seen_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    last_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_stats: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    last_pull_cursor: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)


# ------------------------------------------------------------------ incidents
class Incident(Base):
    __tablename__ = "incidents"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    seq: Mapped[int] = mapped_column(Integer, unique=True)
    type: Mapped[str] = mapped_column(String(32), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    location: Mapped[str | None] = deferred(mapped_column(Geo("POINT"), nullable=True))
    area: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    priority: Mapped[str] = mapped_column(String(4), index=True)
    priority_score: Mapped[int] = mapped_column(Integer, default=0)
    priority_factors: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list)
    suggested_priority: Mapped[str] = mapped_column(String(4))
    priority_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    priority_confirmed_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    priority_confirmed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(16), index=True, default="NEW")
    source: Mapped[str] = mapped_column(String(16), default="CITIZEN")
    verification_status: Mapped[str] = mapped_column(String(24), index=True, default="UNVERIFIED")
    confidence: Mapped[float] = mapped_column(Float, default=0.3)
    report_count: Mapped[int] = mapped_column(Integer, default=0)
    responder_confirmations: Mapped[int] = mapped_column(Integer, default=0)
    official_confirmations: Mapped[int] = mapped_column(Integer, default=0)
    people_affected: Mapped[int] = mapped_column(Integer, default=0)
    injured: Mapped[int] = mapped_column(Integer, default=0)
    critical_medical: Mapped[bool] = mapped_column(Boolean, default=False)
    trapped: Mapped[bool] = mapped_column(Boolean, default=False)
    vulnerable: Mapped[bool] = mapped_column(Boolean, default=False)
    isolated: Mapped[bool] = mapped_column(Boolean, default=False)
    is_sos: Mapped[bool] = mapped_column(Boolean, default=False)
    in_hazard_zone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    hazard_severity: Mapped[str | None] = mapped_column(String(16), nullable=True)
    conflict: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    road_closure_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now, index=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now, index=True)
    last_verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    last_report_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)
    acknowledged_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)

    __table_args__ = (Index("ix_incidents_lat_lng", "lat", "lng"),)


class IncidentReport(Base):
    __tablename__ = "incident_reports"
    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    incident_id: Mapped[str | None] = mapped_column(
        ForeignKey("incidents.id", ondelete="CASCADE"), nullable=True, index=True
    )
    type: Mapped[str] = mapped_column(String(32))
    is_sos: Mapped[bool] = mapped_column(Boolean, default=False)
    source: Mapped[str] = mapped_column(String(16), default="CITIZEN")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    location: Mapped[str | None] = deferred(mapped_column(Geo("POINT"), nullable=True))
    severity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    people_affected: Mapped[int] = mapped_column(Integer, default=0)
    injured: Mapped[int] = mapped_column(Integer, default=0)
    critical_medical: Mapped[bool] = mapped_column(Boolean, default=False)
    trapped: Mapped[bool] = mapped_column(Boolean, default=False)
    vulnerable: Mapped[bool] = mapped_column(Boolean, default=False)
    isolated: Mapped[bool] = mapped_column(Boolean, default=False)
    road_claim: Mapped[str | None] = mapped_column(String(8), nullable=True)
    reporter_user_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    reporter_label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    responder_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    device_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    packet_id: Mapped[str | None] = mapped_column(String(128), nullable=True, unique=True)
    via: Mapped[str] = mapped_column(String(16), default="INTERNET")
    hop_count: Mapped[int] = mapped_column(Integer, default=0)
    relay_path: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list)
    reported_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now, index=True)
    received_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)
    language: Mapped[str | None] = mapped_column(String(8), nullable=True)
    media_ids: Mapped[list[str]] = mapped_column(JSONType, default=list)
    extraction: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    cluster_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    origin_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    late: Mapped[bool] = mapped_column(Boolean, default=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)


class IncidentEvent(Base):
    __tablename__ = "incident_events"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    incident_id: Mapped[str] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), index=True)
    type: Mapped[str] = mapped_column(String(32), index=True)
    actor_user_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    actor_label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    data: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    occurred_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now, index=True)
    recorded_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)
    packet_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    applied: Mapped[bool] = mapped_column(Boolean, default=True)


class IncidentCluster(Base):
    """Audit record of every clustering decision (which report joined which incident and why)."""

    __tablename__ = "incident_clusters"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    incident_id: Mapped[str] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), index=True)
    report_id: Mapped[str] = mapped_column(ForeignKey("incident_reports.id", ondelete="CASCADE"), index=True)
    decision: Mapped[str] = mapped_column(String(16))  # NEW_INCIDENT | MERGED | MANUAL
    score: Mapped[float] = mapped_column(Float, default=0)
    factors: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)


# ------------------------------------------------------------------ alerts + hazards + roads
class Alert(Base):
    __tablename__ = "alerts"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    external_id: Mapped[str | None] = mapped_column(String(200), nullable=True, unique=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(200))
    hazard: Mapped[str] = mapped_column(String(16))
    severity: Mapped[str] = mapped_column(String(16), index=True)
    urgency: Mapped[str] = mapped_column(String(16))
    certainty: Mapped[str] = mapped_column(String(16))
    effective_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    area_desc: Mapped[str] = mapped_column(String(300))
    polygon: Mapped[list[Any] | None] = mapped_column(JSONType, nullable=True)
    geometry: Mapped[str | None] = deferred(mapped_column(Geo("GEOMETRY"), nullable=True))
    instructions: Mapped[str] = mapped_column(Text, default="")
    avoid_roads: Mapped[list[str]] = mapped_column(JSONType, default=list)
    recommended_shelter_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(16), index=True, default="ACTIVE")
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    translations: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now, index=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now, index=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)


class Hazard(Base):
    __tablename__ = "hazards"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    hazard_type: Mapped[str] = mapped_column(String(16))
    severity: Mapped[str] = mapped_column(String(16))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    geojson: Mapped[dict[str, Any]] = mapped_column(JSONType)
    geometry: Mapped[str | None] = deferred(mapped_column(Geo("GEOMETRY"), nullable=True))
    active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    source: Mapped[str] = mapped_column(String(32), default="SIMULATION")
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)


class Road(Base):
    """Database mirror of the routing graph edges (data/maps/road_graph.json)."""

    __tablename__ = "roads"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160), index=True)
    road_class: Mapped[str] = mapped_column(String(32))
    length_m: Mapped[float] = mapped_column(Float)
    speed_kph: Mapped[float] = mapped_column(Float)
    geometry: Mapped[str | None] = deferred(mapped_column(Geo("LINESTRING"), nullable=True))


class RoadClosure(Base):
    __tablename__ = "road_closures"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    road_name: Mapped[str] = mapped_column(String(160))
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    location: Mapped[str | None] = deferred(mapped_column(Geo("POINT"), nullable=True))
    radius_m: Mapped[float] = mapped_column(Float, default=150)
    status: Mapped[str] = mapped_column(String(16), index=True)  # CLOSED | UNCERTAIN | OPEN
    reason: Mapped[str] = mapped_column(String(300))
    source: Mapped[str] = mapped_column(String(16))
    reported_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)
    verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    verified_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    incident_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    claims: Mapped[dict[str, int]] = mapped_column(JSONType, default=dict)
    edge_ids: Mapped[list[int]] = mapped_column(JSONType, default=list)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now, index=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)


class EvacuationRoute(Base):
    __tablename__ = "evacuation_routes"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    origin_label: Mapped[str] = mapped_column(String(120))
    origin_lat: Mapped[float] = mapped_column(Float)
    origin_lng: Mapped[float] = mapped_column(Float)
    shelter_id: Mapped[str] = mapped_column(String(64))
    coordinates: Mapped[list[list[float]]] = mapped_column(JSONType, default=list)
    geometry: Mapped[str | None] = deferred(mapped_column(Geo("LINESTRING"), nullable=True))
    distance_m: Mapped[float] = mapped_column(Float)
    eta_min: Mapped[float] = mapped_column(Float)
    via: Mapped[str] = mapped_column(String(300), default="")
    computed_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)


class Facility(Base):
    __tablename__ = "facilities"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    kind: Mapped[str] = mapped_column(String(16), index=True)
    name: Mapped[str] = mapped_column(String(200))
    short_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    location: Mapped[str | None] = deferred(mapped_column(Geo("POINT"), nullable=True))
    area: Mapped[str | None] = mapped_column(String(80), nullable=True)
    beds_available: Mapped[int | None] = mapped_column(Integer, nullable=True)
    trauma: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)


# ------------------------------------------------------------------ responders + resources
class Responder(Base):
    __tablename__ = "responders"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    callsign: Mapped[str] = mapped_column(String(80))
    unit_type: Mapped[str] = mapped_column(String(24))
    user_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    resource_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="AVAILABLE", index=True)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    skills: Mapped[list[str]] = mapped_column(JSONType, default=list)
    last_seen_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    current_assignment_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)


class ResponderStatus(Base):
    """Append-only history of responder status updates (incl. late/offline ones)."""

    __tablename__ = "responder_status"
    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    responder_id: Mapped[str] = mapped_column(ForeignKey("responders.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(16))
    assignment_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    incident_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    reported_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)
    received_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now, index=True)
    packet_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    applied: Mapped[bool] = mapped_column(Boolean, default=True)
    reason: Mapped[str | None] = mapped_column(String(200), nullable=True)


class Resource(Base):
    __tablename__ = "resources"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    type: Mapped[str] = mapped_column(String(24), index=True)
    status: Mapped[str] = mapped_column(String(16), default="AVAILABLE", index=True)
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    location: Mapped[str | None] = deferred(mapped_column(Geo("POINT"), nullable=True))
    home_lat: Mapped[float] = mapped_column(Float)
    home_lng: Mapped[float] = mapped_column(Float)
    base: Mapped[str | None] = mapped_column(String(160), nullable=True)
    skills: Mapped[list[str]] = mapped_column(JSONType, default=list)
    equipment: Mapped[list[str]] = mapped_column(JSONType, default=list)
    quantity: Mapped[float | None] = mapped_column(Float, nullable=True)
    unit: Mapped[str | None] = mapped_column(String(24), nullable=True)
    crew: Mapped[int | None] = mapped_column(Integer, nullable=True)
    responder_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    current_assignment_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    note: Mapped[str | None] = mapped_column(String(300), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)


class ResourceAssignment(Base):
    __tablename__ = "resource_assignments"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    incident_id: Mapped[str] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), index=True)
    resource_id: Mapped[str] = mapped_column(ForeignKey("resources.id", ondelete="CASCADE"), index=True)
    responder_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(16), index=True)
    recommended: Mapped[bool] = mapped_column(Boolean, default=False)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    score_factors: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    distance_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    eta_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    route: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    assigned_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    assigned_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)
    accepted_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    en_route_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    on_scene_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)


# ------------------------------------------------------------------ shelters + needs
class Shelter(Base):
    __tablename__ = "shelters"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    location: Mapped[str | None] = deferred(mapped_column(Geo("POINT"), nullable=True))
    capacity: Mapped[int] = mapped_column(Integer)
    current_occupancy: Mapped[int] = mapped_column(Integer, default=0)
    base_occupancy: Mapped[int] = mapped_column(Integer, default=0)
    water_level: Mapped[str] = mapped_column(String(8), default="MEDIUM")
    food_level: Mapped[str] = mapped_column(String(8), default="MEDIUM")
    medical_kit_level: Mapped[str] = mapped_column(String(8), default="MEDIUM")
    accessibility: Mapped[bool] = mapped_column(Boolean, default=True)
    medical_support: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(8), default="OPEN", index=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)


class ShelterCheckin(Base):
    __tablename__ = "shelter_checkins"
    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    shelter_id: Mapped[str] = mapped_column(ForeignKey("shelters.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    people_count: Mapped[int] = mapped_column(Integer, default=1)
    direction: Mapped[str] = mapped_column(String(4))  # IN | OUT
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now, index=True)
    packet_id: Mapped[str | None] = mapped_column(String(128), nullable=True)


class Need(Base):
    __tablename__ = "needs"
    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    type: Mapped[str] = mapped_column(String(24), index=True)
    quantity: Mapped[float] = mapped_column(Float)
    fulfilled_quantity: Mapped[float] = mapped_column(Float, default=0)
    unit: Mapped[str] = mapped_column(String(24))
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    area: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    shelter_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="OPEN", index=True)
    note: Mapped[str | None] = mapped_column(String(300), nullable=True)
    requested_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    packet_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)


# ------------------------------------------------------------------ people
class MissingPerson(Base):
    __tablename__ = "missing_persons"
    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gender: Mapped[str | None] = mapped_column(String(16), nullable=True)
    photo_media_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_known_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_known_lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    area: Mapped[str | None] = mapped_column(String(80), nullable=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    clothing: Mapped[str | None] = mapped_column(String(300), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    contact: Mapped[str | None] = mapped_column(String(120), nullable=True)
    reporter_user_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(24), default="MISSING", index=True)
    resolution: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)


class MissingPersonSighting(Base):
    __tablename__ = "missing_person_sightings"
    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    missing_person_id: Mapped[str] = mapped_column(ForeignKey("missing_persons.id", ondelete="CASCADE"), index=True)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    area: Mapped[str | None] = mapped_column(String(80), nullable=True)
    seen_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    reporter_user_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="REPORTED")
    verified_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)


class FamilyContact(Base):
    __tablename__ = "family_contacts"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    contact_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True)
    contact_email: Mapped[str] = mapped_column(String(254))
    name: Mapped[str] = mapped_column(String(120))
    relation: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)
    __table_args__ = (UniqueConstraint("owner_user_id", "contact_email", name="uq_family_owner_contact"),)


class SafetyCheckin(Base):
    __tablename__ = "safety_checkins"
    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(16))
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    area: Mapped[str | None] = mapped_column(String(80), nullable=True)
    note: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now, index=True)
    packet_id: Mapped[str | None] = mapped_column(String(128), nullable=True)


# ------------------------------------------------------------------ sync + relay
class Message(Base):
    """Every packet the server has received (idempotency key = packet id)."""

    __tablename__ = "messages"
    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    type: Mapped[str] = mapped_column(String(24), index=True)
    priority: Mapped[str] = mapped_column(String(4))
    source_device_id: Mapped[str] = mapped_column(String(128), index=True)
    source_user_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    uploaded_by_device_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    uploaded_by_user_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
    received_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now, index=True)
    hop_count: Mapped[int] = mapped_column(Integer, default=0)
    ttl: Mapped[int] = mapped_column(Integer, default=0)
    relay_path: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list)
    via: Mapped[str] = mapped_column(String(16), default="INTERNET")
    checksum: Mapped[str] = mapped_column(String(64))
    signature_valid: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(16))
    reject_reason: Mapped[str | None] = mapped_column(String(200), nullable=True)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0)
    result_ref: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False)


class MessageRelay(Base):
    __tablename__ = "message_relays"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    message_id: Mapped[str] = mapped_column(ForeignKey("messages.id", ondelete="CASCADE"), index=True)
    hop_index: Mapped[int] = mapped_column(Integer)
    device_id: Mapped[str] = mapped_column(String(128))
    transport: Mapped[str] = mapped_column(String(16))
    at: Mapped[datetime] = mapped_column(UTCDateTime)


class SyncEvent(Base):
    __tablename__ = "sync_events"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    device_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    user_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    kind: Mapped[str] = mapped_column(String(16), index=True)  # PUSH | PULL | ACK | CONFLICT
    packets: Mapped[int] = mapped_column(Integer, default=0)
    accepted: Mapped[int] = mapped_column(Integer, default=0)
    duplicates: Mapped[int] = mapped_column(Integer, default=0)
    rejected: Mapped[int] = mapped_column(Integer, default=0)
    detail: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now, index=True)


# ------------------------------------------------------------------ system
class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    actor_user_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    actor_label: Mapped[str] = mapped_column(String(160))
    action: Mapped[str] = mapped_column(String(64), index=True)
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    details: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now, index=True)


class Media(Base):
    __tablename__ = "media"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner_user_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    kind: Mapped[str] = mapped_column(String(8))  # image | audio
    mime: Mapped[str] = mapped_column(String(64))
    size: Mapped[int] = mapped_column(Integer)
    storage_key: Mapped[str] = mapped_column(String(300))
    report_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)


class SimulationState(Base):
    """Singleton row (id=1) holding the failure simulator + virtual mesh state."""

    __tablename__ = "simulation_state"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    scenario: Mapped[str] = mapped_column(String(64), default="CHD-FLOOD")
    network_state: Mapped[str] = mapped_column(String(16), default="ONLINE")
    gateway_available: Mapped[bool] = mapped_column(Boolean, default=True)
    running: Mapped[bool] = mapped_column(Boolean, default=False)
    step: Mapped[int] = mapped_column(Integer, default=0)
    tick: Mapped[int] = mapped_column(Integer, default=0)
    seed: Mapped[int] = mapped_column(Integer, default=42)
    incident_load: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    network_changed_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)
    mesh: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    log: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list)
    reset_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)
    request_counter: Mapped[int] = mapped_column(Integer, default=0)


class NetworkStateLog(Base):
    __tablename__ = "network_state_log"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    state: Mapped[str] = mapped_column(String(16))
    gateway_available: Mapped[bool] = mapped_column(Boolean)
    at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now, index=True)
    actor_label: Mapped[str | None] = mapped_column(String(120), nullable=True)


class Counter(Base):
    __tablename__ = "counters"
    name: Mapped[str] = mapped_column(String(32), primary_key=True)
    value: Mapped[int] = mapped_column(Integer, default=0)
