"""Request bodies (Pydantic). JSON is camelCase to match the TypeScript clients."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel

IncidentTypeT = Literal[
    "FLOOD", "FLOODED_ROAD", "FIRE", "ROAD_BLOCKAGE", "BUILDING_COLLAPSE", "PERSON_TRAPPED", "MEDICAL_EMERGENCY",
    "LANDSLIDE", "MISSING_PERSON", "INFRASTRUCTURE_DAMAGE", "POWER_OUTAGE", "WATER_SHORTAGE", "FOOD_SHORTAGE", "OTHER",
]  # fmt: skip
PriorityT = Literal["P1", "P2", "P3"]
SeverityT = Literal["EXTREME", "SEVERE", "MODERATE", "MINOR", "UNKNOWN"]
Email = Annotated[
    str, Field(pattern=r"^[^@\s]{1,64}@[^@\s]{1,190}\.[^@\s]{2,24}$", max_length=254), AfterValidator(str.lower)
]
Lat = Field(ge=-90, le=90)
Lng = Field(ge=-180, le=180)


def OptLat() -> Any:
    return Field(default=None, ge=-90, le=90)


def OptLng() -> Any:
    return Field(default=None, ge=-180, le=180)


class Body(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="forbid", str_strip_whitespace=True
    )


class RegisterIn(Body):
    email: Email
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=120)
    language: Literal["en", "hi", "pa"] = "en"
    phone: str | None = Field(default=None, max_length=32)


class LoginIn(Body):
    email: Email
    password: str = Field(min_length=1, max_length=128)


class RefreshIn(Body):
    refresh_token: str = Field(min_length=10, max_length=4096)


class DeviceRegisterIn(Body):
    device_id: str = Field(min_length=3, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$")
    platform: Literal["android", "ios", "web", "sim"] = "android"
    app_version: str | None = Field(default=None, max_length=32)
    is_gateway: bool = False


class IncidentCreateIn(Body):
    type: IncidentTypeT = "OTHER"
    lat: float = Lat
    lng: float = Lng
    description: str | None = Field(default=None, max_length=2000)
    people_affected: int | None = Field(default=None, ge=0, le=5000)
    injured: int | None = Field(default=None, ge=0, le=5000)
    critical_medical: bool = False
    vulnerable: bool = False
    road_status: Literal["BLOCKED", "OPEN"] | None = None
    severity: int | None = Field(default=None, ge=1, le=5)
    is_sos: bool = False
    client_id: str | None = Field(default=None, max_length=100, pattern=r"^[A-Za-z0-9_.:-]+$")


class IncidentPatchIn(Body):
    title: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    type: IncidentTypeT | None = None
    people_affected: int | None = Field(default=None, ge=0, le=5000)
    injured: int | None = Field(default=None, ge=0, le=5000)
    base_version: int | None = None


class ConfirmPriorityIn(Body):
    priority: PriorityT
    reason: str | None = Field(default=None, max_length=300)


class VerifyIn(Body):
    verdict: Literal["CONFIRMED", "FALSE_REPORT"] = "CONFIRMED"
    road_status: Literal["BLOCKED", "OPEN"] | None = None
    note: str | None = Field(default=None, max_length=500)


class AssignIn(Body):
    resource_ids: list[str] = Field(min_length=1, max_length=10)
    recommended: bool = True


class IncidentStatusIn(Body):
    status: Literal["RESOLVED", "REOPEN"]
    note: str | None = Field(default=None, max_length=500)


class MissionStatusIn(Body):
    assignment_id: str = Field(max_length=64)
    status: Literal["ACCEPTED", "EN_ROUTE", "ON_SCENE", "RESOLVED", "DECLINED"]
    lat: float | None = OptLat()
    lng: float | None = OptLng()
    note: str | None = Field(default=None, max_length=500)
    reported_at: datetime | None = None


class AlertIn(Body):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=4000)
    hazard: Literal["FLOOD", "FIRE", "EARTHQUAKE", "LANDSLIDE", "STORM", "HEATWAVE", "CHEMICAL", "OTHER"] = "FLOOD"
    severity: SeverityT = "SEVERE"
    urgency: Literal["IMMEDIATE", "EXPECTED", "FUTURE", "PAST", "UNKNOWN"] = "IMMEDIATE"
    certainty: Literal["OBSERVED", "LIKELY", "POSSIBLE", "UNLIKELY", "UNKNOWN"] = "LIKELY"
    area_desc: str = Field(default="", max_length=300)
    polygon: list[list[float]] = Field(min_length=4, max_length=500)
    instructions: str = Field(default="", max_length=2000)
    avoid_roads: list[str] = Field(default_factory=list, max_length=20)
    effective_at: datetime | None = None
    expires_at: datetime | None = None
    recommended_shelter_id: str | None = None

    @field_validator("polygon")
    @classmethod
    def _poly(cls, v: list[list[float]]) -> list[list[float]]:
        for pt in v:
            if len(pt) != 2 or not (-180 <= pt[0] <= 180 and -90 <= pt[1] <= 90):
                raise ValueError("polygon points must be [lng, lat]")
        if v[0] != v[-1]:
            v = [*v, v[0]]
        return v


class AlertStatusIn(Body):
    status: Literal["ACTIVE", "UPDATED", "EXPIRED", "CANCELLED"]
    instructions: str | None = Field(default=None, max_length=2000)
    description: str | None = Field(default=None, max_length=4000)
    severity: SeverityT | None = None


class ResourceIn(Body):
    id: str = Field(min_length=2, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=1, max_length=120)
    type: Literal[
        "AMBULANCE",
        "BOAT",
        "RESCUE_TEAM",
        "FIRE_VEHICLE",
        "MEDICAL_KIT",
        "WATER",
        "FOOD",
        "GENERATOR",
        "BLANKET",
        "VOLUNTEER",
        "OTHER",
    ]
    lat: float = Lat
    lng: float = Lng
    base: str | None = Field(default=None, max_length=160)
    skills: list[str] = Field(default_factory=list, max_length=20)
    equipment: list[str] = Field(default_factory=list, max_length=20)
    quantity: float | None = Field(default=None, ge=0)
    unit: str | None = Field(default=None, max_length=24)
    crew: int | None = Field(default=None, ge=0, le=200)


class ResourcePatchIn(Body):
    status: Literal["AVAILABLE", "RESERVED", "UNAVAILABLE"] | None = None
    quantity: float | None = Field(default=None, ge=0)
    note: str | None = Field(default=None, max_length=300)
    lat: float | None = OptLat()
    lng: float | None = OptLng()
    base_version: int | None = None


class ShelterCheckinIn(Body):
    shelter_id: str = Field(max_length=64)
    people: int = Field(ge=1, le=500)
    direction: Literal["IN", "OUT"] = "IN"
    client_id: str | None = Field(default=None, max_length=100)


class ShelterPatchIn(Body):
    capacity: int | None = Field(default=None, ge=1, le=100000)
    current_occupancy: int | None = Field(default=None, ge=0, le=100000)
    water_level: Literal["NONE", "LOW", "MEDIUM", "HIGH"] | None = None
    food_level: Literal["NONE", "LOW", "MEDIUM", "HIGH"] | None = None
    medical_kit_level: Literal["NONE", "LOW", "MEDIUM", "HIGH"] | None = None
    status: Literal["OPEN", "FULL", "CLOSED", "UNSAFE"] | None = None
    base_version: int | None = None


class MissingPersonIn(Body):
    name: str = Field(min_length=1, max_length=120)
    age: int | None = Field(default=None, ge=0, le=130)
    gender: str | None = Field(default=None, max_length=16)
    last_known_lat: float | None = OptLat()
    last_known_lng: float | None = OptLng()
    last_seen_at: datetime | None = None
    clothing: str | None = Field(default=None, max_length=300)
    description: str | None = Field(default=None, max_length=2000)
    contact: str | None = Field(default=None, max_length=120)
    photo_media_id: str | None = Field(default=None, max_length=64)
    client_id: str | None = Field(default=None, max_length=100)


class SightingIn(Body):
    lat: float | None = OptLat()
    lng: float | None = OptLng()
    seen_at: datetime | None = None
    description: str | None = Field(default=None, max_length=1000)


class SightingStatusIn(Body):
    status: Literal["POSSIBLE_MATCH", "VERIFIED", "REJECTED"]


class MissingResolveIn(Body):
    resolution: Literal["FOUND_SAFE", "FOUND_INJURED", "FOUND_DECEASED", "OTHER"]


class FamilyAddIn(Body):
    email: Email
    name: str = Field(min_length=1, max_length=120)
    relation: str | None = Field(default=None, max_length=40)


class SafetyIn(Body):
    status: Literal["SAFE", "NEEDS_HELP", "UNKNOWN"]
    lat: float | None = OptLat()
    lng: float | None = OptLng()
    note: str | None = Field(default=None, max_length=300)
    client_id: str | None = Field(default=None, max_length=100)


class NeedIn(Body):
    type: Literal[
        "WATER", "FOOD", "MEDICINE", "BABY_SUPPLIES", "BLOOD", "POWER", "SHELTER", "MEDICAL_ASSISTANCE", "OTHER"
    ]
    quantity: float = Field(ge=0, le=1_000_000)
    unit: str = Field(default="units", max_length=24)
    lat: float = Lat
    lng: float = Lng
    shelter_id: str | None = None
    note: str | None = Field(default=None, max_length=300)


class NeedFulfilIn(Body):
    quantity: float = Field(ge=0, le=1_000_000)


class RoadClosureIn(Body):
    road_name: str = Field(min_length=1, max_length=160)
    lat: float = Lat
    lng: float = Lng
    radius_m: float = Field(default=150, ge=20, le=1000)
    reason: str = Field(min_length=3, max_length=300)
    status: Literal["CLOSED", "UNCERTAIN", "OPEN"] = "CLOSED"


class RouteIn(Body):
    from_lat: float = Lat
    from_lng: float = Lng
    to_lat: float = Lat
    to_lng: float = Lng
    profile: Literal["responder", "evacuation"] = "responder"


class EvacIn(Body):
    lat: float = Lat
    lng: float = Lng
    people: int = Field(default=1, ge=1, le=500)
    needs_accessibility: bool = False
    needs_medical: bool = False


class SyncPushIn(Body):
    device_id: str | None = Field(default=None, max_length=128)
    packets: list[dict[str, Any]] = Field(max_length=100)
    device_stats: dict[str, int] | None = None


class SyncAckIn(Body):
    device_id: str | None = Field(default=None, max_length=128)
    cursor: str | None = Field(default=None, max_length=64)
    alert_ids: list[str] = Field(default_factory=list, max_length=500)


class NetworkIn(Body):
    state: Literal["ONLINE", "DEGRADED", "OFFLINE"]
    gateway_available: bool | None = None


class SimStartIn(Body):
    load: Literal[0, 10, 50, 200] = 0
    network: Literal["ONLINE", "DEGRADED", "OFFLINE"] | None = None


class VirtualDeviceIn(Body):
    lat: float = Lat
    lng: float = Lng
    gateway: bool = False
    label: str | None = Field(default=None, max_length=80)


class ExtractIn(Body):
    text: str = Field(min_length=1, max_length=2000)
    is_sos: bool = False


class TranslateIn(Body):
    text: str = Field(min_length=1, max_length=2000)
    target: Literal["en", "hi", "pa"]
