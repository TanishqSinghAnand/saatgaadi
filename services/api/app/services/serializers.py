"""Row -> JSON (camelCase, matching packages/shared/src/types/domain.ts)."""

from __future__ import annotations

from typing import Any

from app.core.timeutil import iso
from app.models import (
    Alert,
    Facility,
    Hazard,
    Incident,
    IncidentEvent,
    IncidentReport,
    MissingPerson,
    MissingPersonSighting,
    Need,
    Resource,
    ResourceAssignment,
    Responder,
    RoadClosure,
    Shelter,
    User,
)
from app.services.geo import coarsen
from app.services.ops_context import closure_effective_status
from app.services.verification_service import badge, confidence_level, is_stale


def user_dict(u: User) -> dict[str, Any]:
    return {
        "id": u.id,
        "email": u.email,
        "name": u.name,
        "role": u.role,
        "responderId": u.responder_id,
        "language": u.language,
        "isDemo": u.is_demo,
    }


def assignment_dict(a: ResourceAssignment, resource: Resource | None = None) -> dict[str, Any]:
    return {
        "id": a.id,
        "incidentId": a.incident_id,
        "resourceId": a.resource_id,
        "resourceName": resource.name if resource else a.resource_id,
        "resourceType": resource.type if resource else None,
        "responderId": a.responder_id,
        "status": a.status,
        "recommended": a.recommended,
        "score": a.score,
        "scoreFactors": a.score_factors,
        "distanceKm": a.distance_km,
        "etaMin": a.eta_min,
        "route": a.route,
        "assignedBy": a.assigned_by,
        "assignedAt": iso(a.assigned_at),
        "acceptedAt": iso(a.accepted_at),
        "enRouteAt": iso(a.en_route_at),
        "onSceneAt": iso(a.on_scene_at),
        "resolvedAt": iso(a.resolved_at),
        "updatedAt": iso(a.updated_at),
        "version": a.version,
    }


def incident_dict(i: Incident, assignments: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    d: dict[str, Any] = {
        "id": i.id,
        "type": i.type,
        "title": i.title,
        "description": i.description,
        "lat": i.lat,
        "lng": i.lng,
        "area": i.area,
        "priority": i.priority,
        "priorityScore": i.priority_score,
        "priorityFactors": i.priority_factors,
        "suggestedPriority": i.suggested_priority,
        "priorityConfirmed": i.priority_confirmed,
        "priorityConfirmedBy": i.priority_confirmed_by,
        "status": i.status,
        "source": i.source,
        "badge": badge(i),
        "stale": is_stale(i),
        "verificationStatus": i.verification_status,
        "confidence": i.confidence,
        "confidenceLevel": confidence_level(i.confidence),
        "reportCount": i.report_count,
        "responderConfirmations": i.responder_confirmations,
        "officialConfirmations": i.official_confirmations,
        "peopleAffected": i.people_affected,
        "injured": i.injured,
        "criticalMedical": i.critical_medical,
        "trapped": i.trapped,
        "vulnerable": i.vulnerable,
        "isolated": i.isolated,
        "isSos": i.is_sos,
        "inHazardZone": i.in_hazard_zone,
        "hazardSeverity": i.hazard_severity,
        "conflict": i.conflict,
        "roadClosureId": i.road_closure_id,
        "summary": i.summary,
        "createdAt": iso(i.created_at),
        "updatedAt": iso(i.updated_at),
        "lastVerifiedAt": iso(i.last_verified_at),
        "lastReportAt": iso(i.last_report_at),
        "acknowledgedAt": iso(i.acknowledged_at),
        "resolvedAt": iso(i.resolved_at),
        "version": i.version,
        "isDemo": i.is_demo,
    }
    if assignments is not None:
        d["assignments"] = assignments
    return d


def report_dict(r: IncidentReport, restricted: bool = False) -> dict[str, Any]:
    return {
        "id": r.id,
        "incidentId": r.incident_id,
        "type": r.type,
        "isSos": r.is_sos,
        "source": r.source,
        "description": r.description,
        "lat": coarsen(r.lat) if restricted else r.lat,
        "lng": coarsen(r.lng) if restricted else r.lng,
        "severity": r.severity,
        "peopleAffected": r.people_affected,
        "injured": r.injured,
        "criticalMedical": r.critical_medical,
        "trapped": r.trapped,
        "vulnerable": r.vulnerable,
        "roadClaim": r.road_claim,
        "reporterUserId": None if restricted else r.reporter_user_id,
        "reporterLabel": r.reporter_label,
        "deviceId": None if restricted else r.device_id,
        "packetId": r.packet_id,
        "via": r.via,
        "hopCount": r.hop_count,
        "relayPath": r.relay_path,
        "reportedAt": iso(r.reported_at),
        "receivedAt": iso(r.received_at),
        "language": r.language,
        "mediaIds": r.media_ids,
        "extraction": r.extraction,
        "clusterScore": r.cluster_score,
        "originVerified": r.origin_verified,
        "late": r.late,
    }


def event_dict(e: IncidentEvent) -> dict[str, Any]:
    return {
        "id": e.id,
        "incidentId": e.incident_id,
        "type": e.type,
        "actorLabel": e.actor_label,
        "data": e.data,
        "occurredAt": iso(e.occurred_at),
        "recordedAt": iso(e.recorded_at),
        "applied": e.applied,
    }


def resource_dict(r: Resource) -> dict[str, Any]:
    return {
        "id": r.id,
        "name": r.name,
        "type": r.type,
        "status": r.status,
        "lat": r.lat,
        "lng": r.lng,
        "base": r.base,
        "skills": r.skills,
        "equipment": r.equipment,
        "quantity": r.quantity,
        "unit": r.unit,
        "crew": r.crew,
        "responderId": r.responder_id,
        "currentAssignmentId": r.current_assignment_id,
        "note": r.note,
        "updatedAt": iso(r.updated_at),
        "version": r.version,
        "isDemo": r.is_demo,
    }


def responder_dict(r: Responder) -> dict[str, Any]:
    return {
        "id": r.id,
        "callsign": r.callsign,
        "unitType": r.unit_type,
        "userId": r.user_id,
        "resourceId": r.resource_id,
        "status": r.status,
        "lat": r.lat,
        "lng": r.lng,
        "skills": r.skills,
        "lastSeenAt": iso(r.last_seen_at),
        "currentAssignmentId": r.current_assignment_id,
    }


def shelter_dict(s: Shelter, hazard_id: str | None = None) -> dict[str, Any]:
    occ = s.current_occupancy / max(1, s.capacity)
    return {
        "id": s.id,
        "name": s.name,
        "lat": s.lat,
        "lng": s.lng,
        "capacity": s.capacity,
        "currentOccupancy": s.current_occupancy,
        "occupancyPct": round(occ * 100),
        "capacityWarning": "FULL" if occ >= 1 else ("NEAR_CAPACITY" if occ >= 0.85 else None),
        "waterLevel": s.water_level,
        "foodLevel": s.food_level,
        "medicalKitLevel": s.medical_kit_level,
        "accessibility": s.accessibility,
        "medicalSupport": s.medical_support,
        "status": s.status,
        "inHazardZone": hazard_id,
        "updatedAt": iso(s.updated_at),
        "version": s.version,
    }


def alert_dict(a: Alert) -> dict[str, Any]:
    return {
        "id": a.id,
        "title": a.title,
        "description": a.description,
        "source": a.source,
        "hazard": a.hazard,
        "severity": a.severity,
        "urgency": a.urgency,
        "certainty": a.certainty,
        "effectiveAt": iso(a.effective_at),
        "expiresAt": iso(a.expires_at),
        "areaDesc": a.area_desc,
        "polygon": a.polygon,
        "instructions": a.instructions,
        "avoidRoads": a.avoid_roads,
        "recommendedShelterId": a.recommended_shelter_id,
        "status": a.status,
        "isSimulated": a.is_simulated,
        "translations": a.translations,
        "version": a.version,
        "createdAt": iso(a.created_at),
        "updatedAt": iso(a.updated_at),
    }


def hazard_dict(h: Hazard) -> dict[str, Any]:
    return {
        "id": h.id,
        "name": h.name,
        "hazardType": h.hazard_type,
        "severity": h.severity,
        "description": h.description,
        "geometry": h.geojson,
        "active": h.active,
        "source": h.source,
        "updatedAt": iso(h.updated_at),
    }


def closure_dict(c: RoadClosure) -> dict[str, Any]:
    return {
        "id": c.id,
        "roadName": c.road_name,
        "lat": c.lat,
        "lng": c.lng,
        "radiusM": c.radius_m,
        "status": c.status,
        "effectiveStatus": closure_effective_status(c),
        "reason": c.reason,
        "source": c.source,
        "reportedAt": iso(c.reported_at),
        "verifiedAt": iso(c.verified_at),
        "verifiedBy": c.verified_by,
        "incidentId": c.incident_id,
        "claims": c.claims,
        "edgeIds": c.edge_ids,
        "updatedAt": iso(c.updated_at),
    }


def facility_dict(f: Facility) -> dict[str, Any]:
    return {
        "id": f.id,
        "kind": f.kind,
        "name": f.short_name or f.name,
        "fullName": f.name,
        "lat": f.lat,
        "lng": f.lng,
        "area": f.area,
        "bedsAvailable": f.beds_available,
        "trauma": f.trauma,
    }


def need_dict(n: Need) -> dict[str, Any]:
    return {
        "id": n.id,
        "type": n.type,
        "quantity": n.quantity,
        "fulfilledQuantity": n.fulfilled_quantity,
        "unit": n.unit,
        "lat": n.lat,
        "lng": n.lng,
        "area": n.area,
        "shelterId": n.shelter_id,
        "status": n.status,
        "note": n.note,
        "createdAt": iso(n.created_at),
        "updatedAt": iso(n.updated_at),
    }


def sighting_dict(s: MissingPersonSighting, restricted: bool) -> dict[str, Any]:
    return {
        "id": s.id,
        "missingPersonId": s.missing_person_id,
        "lat": None if restricted else s.lat,
        "lng": None if restricted else s.lng,
        "area": s.area,
        "seenAt": iso(s.seen_at),
        "description": s.description if not restricted else None,
        "status": s.status,
        "verifiedBy": None if restricted else s.verified_by,
        "createdAt": iso(s.created_at),
    }


def missing_person_dict(
    m: MissingPerson, restricted: bool, sightings: list[MissingPersonSighting] | None = None
) -> dict[str, Any]:
    """`restricted` = public view: coarse area only, no contact, no exact location, no reporter id."""
    d: dict[str, Any] = {
        "id": m.id,
        "name": m.name,
        "age": m.age,
        "gender": m.gender,
        "area": m.area,
        "lastKnownLat": None if restricted else m.last_known_lat,
        "lastKnownLng": None if restricted else m.last_known_lng,
        "lastSeenAt": iso(m.last_seen_at),
        "clothing": m.clothing,
        "description": None if restricted else m.description,
        "photoMediaId": m.photo_media_id,
        "status": m.status,
        "resolution": m.resolution,
        "contact": None if restricted else m.contact,
        "reporterUserId": None if restricted else m.reporter_user_id,
        "restricted": restricted,
        "sightingCount": len(sightings) if sightings is not None else 0,
        "updatedAt": iso(m.updated_at),
    }
    if sightings is not None:
        d["sightings"] = [sighting_dict(s, restricted) for s in sightings]
    return d
