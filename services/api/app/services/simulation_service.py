"""Failure simulator + virtual mesh (clearly labelled SIMULATION everywhere).

What it really does (no UI-only effects):
* Field network state (ONLINE / DEGRADED / OFFLINE + gateway availability) is enforced
  by middleware on every request from mobile clients (X-Client: mobile): OFFLINE returns
  503 SIMULATED_OUTAGE, DEGRADED adds latency and drops a share of requests.
* Virtual phones carry real protocol-v1 packets (checksummed) and relay them one hop per
  tick with the same rules as the phones (dedup, TTL, no send-back, ACK back-propagation).
  Uploads go through the exact same ingestion path as real devices (sync_service).
* A deterministic storyline reproduces the Chandigarh flood demo step by step.
"""

from __future__ import annotations

import logging
import random
import threading
import time
from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.core.canonical import compute_checksum
from app.core.logging import log_event
from app.core.timeutil import iso, new_id, utcnow
from app.models import Incident, NetworkStateLog, Resource, ResourceAssignment, Responder, SimulationState, User
from app.services.ai_service import rules_only
from app.services.alert_service import issue_flood_warning
from app.services.audit import audit
from app.services.geo import bbox_of, demo_hazard_zones, haversine_m, point_in_geometry, scenario
from app.services.resource_service import update_assignment_status
from app.services.sync_service import process_packets
from app.services.uow import queue_event

log = logging.getLogger("disasteros.sim")

TTL = {"P0": 10, "P1": 8, "P2": 6, "P3": 4, "P4": 2}
EXPIRY_H = {"P0": 6, "P1": 72, "P2": 24, "P3": 12, "P4": 6}
PREFIX = {"SOS": "SOS", "INCIDENT_REPORT": "RPT", "NEED_REPORT": "NED"}
PRIO_ORDER = {"P0": 0, "P1": 1, "P2": 2, "P3": 3, "P4": 4}
DEGRADED_SUCCESS = 0.4
MAX_EVENTS = 300

_net_cache: dict[str, Any] = {"at": 0.0, "value": ("ONLINE", True)}
_net_lock = threading.Lock()


# ------------------------------------------------------------------ state + network
def get_state(db: Session) -> SimulationState:
    st = db.get(SimulationState, 1)
    if st is None:
        st = SimulationState(id=1, mesh=initial_mesh(), log=[], network_changed_at=utcnow(), reset_at=utcnow())
        db.add(st)
        db.flush()
    return st


def initial_mesh() -> dict[str, Any]:
    sim = scenario()["simulation"]
    devices = [{**d, "virtual": True} for d in sim["devices"]]
    return {
        "radioRangeM": sim["radioRangeM"],
        "devices": devices,
        "held": {d["id"]: [] for d in devices},
        "seen": {d["id"]: [] for d in devices},
        "acked": {d["id"]: [] for d in devices},
        "sentTo": {d["id"]: {} for d in devices},
        "packets": {},
        "events": [],
        "counter": 0,
        "alertsDelivered": 0,
    }


def get_network(db: Session) -> dict[str, Any]:
    st = get_state(db)
    return {
        "state": st.network_state,
        "gatewayAvailable": st.gateway_available,
        "changedAt": iso(st.network_changed_at),
        "simulated": True,
        "running": st.running,
        "step": st.step,
    }


def cached_network(session_factory: Any) -> tuple[str, bool]:
    """Network state for the request middleware (1 s cache; single-process deployment)."""
    now = time.monotonic()
    with _net_lock:
        if now - _net_cache["at"] < 1.0:
            return _net_cache["value"]
    db = session_factory()
    try:
        st = db.get(SimulationState, 1)
        value = (st.network_state, st.gateway_available) if st else ("ONLINE", True)
    except Exception:
        value = ("ONLINE", True)
    finally:
        db.close()
    with _net_lock:
        _net_cache.update(at=now, value=value)
    return value


def invalidate_network_cache() -> None:
    with _net_lock:
        _net_cache["at"] = 0.0


def set_network(
    db: Session, state: str, gateway: bool | None, user: User | None, label: str | None = None
) -> dict[str, Any]:
    if state not in ("ONLINE", "DEGRADED", "OFFLINE"):
        raise ValueError("state must be ONLINE, DEGRADED or OFFLINE")
    st = get_state(db)
    st.network_state = state
    if gateway is not None:
        st.gateway_available = gateway
    elif state == "ONLINE":
        st.gateway_available = True
    st.network_changed_at = utcnow()
    db.add(
        NetworkStateLog(
            id=new_id("NET"),
            state=state,
            gateway_available=st.gateway_available,
            at=utcnow(),
            actor_label=label or (user.name if user else "simulation"),
        )
    )
    _log(st, "NETWORK", f"Field network -> {state}{'' if st.gateway_available else ' (gateway down)'}")
    if user:
        audit(db, user, "simulation.network", "simulation", "1", {"state": state, "gateway": st.gateway_available})
    invalidate_network_cache()
    net = get_network(db)
    queue_event(db, "NETWORK_STATE_CHANGED", net, ("command", "responders"))
    log_event(log, "network state changed", state=state, gateway=st.gateway_available)
    return net


def _log(st: SimulationState, kind: str, message: str, **data: Any) -> None:
    entries = list(st.log or [])
    entries.append({"at": iso(utcnow()), "tick": st.tick, "kind": kind, "message": message, **data})
    st.log = entries[-200:]
    flag_modified(st, "log")


def _event(mesh: dict[str, Any], tick: int, kind: str, **data: Any) -> None:
    mesh["events"].append({"tick": tick, "at": iso(utcnow()), "kind": kind, **data})
    mesh["events"] = mesh["events"][-MAX_EVENTS:]


def _stable_unit(seed: str) -> float:
    h = 2166136261
    for ch in seed:
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return h / 0xFFFFFFFF


# ------------------------------------------------------------------ packets (protocol v1, same as the phones)
def make_packet(
    mesh: dict[str, Any], ptype: str, device_id: str, payload: dict[str, Any], lat: float, lng: float, priority: str
) -> dict[str, Any]:
    mesh["counter"] += 1
    now = utcnow()
    created = now.strftime("%Y-%m-%dT%H:%M:%S.") + f"{now.microsecond // 1000:03d}Z"
    pid = f"{PREFIX.get(ptype, 'MSG')}-{device_id.replace('-', '')[-6:]}-sim{mesh['counter']:05d}"
    body = {
        "protocol": 1,
        "id": pid,
        "type": ptype,
        "sourceDeviceId": device_id,
        "sourceUserId": None,
        "createdAt": created,
        "updatedAt": created,
        "expiresAt": iso(now + timedelta(hours=EXPIRY_H[priority])),
        "latitude": round(lat, 6),
        "longitude": round(lng, 6),
        "priority": priority,
        "version": 1,
        "payload": {**payload, "demo": True},
    }
    return {
        **body,
        "checksum": compute_checksum(body),
        "signature": None,
        "ttl": TTL[priority],
        "hopCount": 0,
        "relayPath": [{"deviceId": device_id, "at": created, "transport": "ORIGIN"}],
        "lastKnownStatus": "STORED",
    }


def _device(mesh: dict[str, Any], device_id: str) -> dict[str, Any]:
    d = next((d for d in mesh["devices"] if d["id"] == device_id), None)
    if d is None:
        raise ValueError(f"unknown simulated device {device_id}")
    return d


def _ensure_device(mesh: dict[str, Any], dev: dict[str, Any]) -> None:
    if not any(d["id"] == dev["id"] for d in mesh["devices"]):
        mesh["devices"].append(dev)
    for key in ("held", "seen", "acked"):
        mesh[key].setdefault(dev["id"], [])
    mesh["sentTo"].setdefault(dev["id"], {})


def inject_packet(
    st: SimulationState,
    device_id: str,
    ptype: str,
    payload: dict[str, Any],
    lat: float,
    lng: float,
    priority: str,
    label: str,
) -> dict[str, Any]:
    mesh = st.mesh
    _device(mesh, device_id)
    pkt = make_packet(mesh, ptype, device_id, payload, lat, lng, priority)
    mesh["held"][device_id].append(pkt)
    mesh["seen"][device_id].append(pkt["id"])
    mesh["packets"][pkt["id"]] = {
        "id": pkt["id"],
        "type": ptype,
        "label": label,
        "origin": device_id,
        "priority": priority,
        "createdAt": pkt["createdAt"],
        "status": "STORED LOCALLY",
        "path": [device_id],
        "maxHops": 0,
        "deliveredAt": None,
        "deliveredBy": None,
        "incidentId": None,
        "originAcked": False,
        "duplicatesAtServer": 0,
    }
    _event(mesh, st.tick, "CREATE", packetId=pkt["id"], device=device_id, label=label)
    flag_modified(st, "mesh")
    return pkt


def links(mesh: dict[str, Any]) -> dict[str, list[str]]:
    rng = mesh["radioRangeM"]
    devs = mesh["devices"]
    out: dict[str, list[str]] = {d["id"]: [] for d in devs}
    for i, a in enumerate(devs):
        for b in devs[i + 1 :]:
            if haversine_m(a["lat"], a["lng"], b["lat"], b["lng"]) <= rng:
                out[a["id"]].append(b["id"])
                out[b["id"]].append(a["id"])
    return out


def has_internet(st: SimulationState, dev: dict[str, Any]) -> bool:
    if st.network_state == "ONLINE":
        return True
    if st.network_state == "DEGRADED":
        return _stable_unit(f"{st.seed}:{st.tick}:{dev['id']}") < DEGRADED_SUCCESS
    return bool(dev.get("gateway")) and st.gateway_available


def mesh_tick(db: Session, st: SimulationState) -> dict[str, Any]:
    """One radio round: uplink where possible, then forward one hop, then propagate ACKs one hop."""
    st.tick += 1
    mesh = st.mesh
    report = {"tick": st.tick, "uploaded": 0, "delivered": 0, "duplicates": 0, "hops": 0, "acks": 0}
    lk = links(mesh)

    # 1) uplink
    for dev in sorted(mesh["devices"], key=lambda d: d["id"]):
        if not has_internet(st, dev):
            continue
        acked = set(mesh["acked"][dev["id"]])
        pending = [p for p in mesh["held"][dev["id"]] if p["id"] not in acked]
        pending.sort(key=lambda p: (PRIO_ORDER[p["priority"]], p["createdAt"]))
        pending = pending[:25]
        if not pending:
            continue
        with rules_only():
            results = process_packets(db, pending, uploader_device_id=dev["id"], uploader_user=None, simulated=True)
        report["uploaded"] += len(pending)
        for r in results:
            rec = mesh["packets"].get(r["packetId"])
            if r["status"] in ("ACCEPTED", "ACCEPTED_LATE", "DUPLICATE"):
                mesh["acked"][dev["id"]].append(r["packetId"])
                if rec is not None:
                    held = next((p for p in pending if p["id"] == r["packetId"]), None)
                    if r["status"] == "DUPLICATE":
                        rec["duplicatesAtServer"] += 1
                        report["duplicates"] += 1
                        _event(mesh, st.tick, "DUPLICATE_AT_SERVER", packetId=r["packetId"], device=dev["id"])
                    else:
                        report["delivered"] += 1
                        rec["status"] = "DELIVERED"
                        rec["deliveredAt"] = r["ackedAt"]
                        rec["deliveredBy"] = dev["id"]
                        rec["incidentId"] = r.get("incidentId")
                        rec["deliveredHops"] = held["hopCount"] if held else 0
                        rec["deliveredPath"] = [h["deviceId"] for h in held["relayPath"]] if held else []
                        _event(
                            mesh,
                            st.tick,
                            "UPLOAD",
                            packetId=r["packetId"],
                            device=dev["id"],
                            hops=held["hopCount"] if held else 0,
                            incidentId=r.get("incidentId"),
                        )
                    if dev["id"] == (rec or {}).get("origin"):
                        rec["originAcked"] = True
            elif rec is not None:
                rec["status"] = "REJECTED"
                _event(mesh, st.tick, "REJECTED", packetId=r["packetId"], device=dev["id"], reason=r.get("reason"))

    # 2) forward one hop (snapshot so a packet moves at most one hop per tick)
    snapshot = {d: list(pkts) for d, pkts in mesh["held"].items()}
    for dev_id, pkts in snapshot.items():
        acked = set(mesh["acked"][dev_id])
        for pkt in pkts:
            if pkt["id"] in acked or pkt["ttl"] <= 0:
                continue
            on_path = {h["deviceId"] for h in pkt["relayPath"]}
            sent = mesh["sentTo"][dev_id].setdefault(pkt["id"], [])
            for nb in lk.get(dev_id, []):
                if nb in on_path or nb in sent:
                    continue
                sent.append(nb)
                if pkt["id"] in mesh["seen"][nb]:
                    _event(mesh, st.tick, "DUPLICATE_DROPPED", packetId=pkt["id"], device=nb, source=dev_id)
                    continue
                at = iso(utcnow())
                copy = {
                    **pkt,
                    "ttl": max(0, pkt["ttl"] - 1),
                    "hopCount": pkt["hopCount"] + 1,
                    "relayPath": [*pkt["relayPath"], {"deviceId": nb, "at": at, "transport": "SIMULATED_MESH"}],
                    "lastKnownStatus": "RELAYING",
                }
                mesh["held"][nb].append(copy)
                mesh["seen"][nb].append(pkt["id"])
                report["hops"] += 1
                rec = mesh["packets"].get(pkt["id"])
                if rec is not None:
                    if rec["status"] == "STORED LOCALLY":
                        rec["status"] = "RELAYING"
                    rec["path"] = list(dict.fromkeys([*rec["path"], nb]))
                    rec["maxHops"] = max(rec["maxHops"], copy["hopCount"])
                _event(
                    mesh,
                    st.tick,
                    "HOP",
                    packetId=pkt["id"],
                    source=dev_id,
                    device=nb,
                    hop=copy["hopCount"],
                    ttl=copy["ttl"],
                )
                if copy["ttl"] == 0:
                    _event(mesh, st.tick, "TTL_EXHAUSTED", packetId=pkt["id"], device=nb)

    # 3) ACK back-propagation (one hop per tick)
    known = {d: set(ids) for d, ids in mesh["acked"].items()}
    for dev_id, ids in known.items():
        for nb in lk.get(dev_id, []):
            new = [i for i in ids if i not in known[nb] and i in mesh["seen"][nb]]
            if new:
                mesh["acked"][nb].extend(i for i in new if i not in mesh["acked"][nb])
                report["acks"] += len(new)
                for pid in new:
                    rec = mesh["packets"].get(pid)
                    if rec is not None and rec["origin"] == nb and not rec["originAcked"]:
                        rec["originAcked"] = True
                        _event(mesh, st.tick, "ACK_AT_ORIGIN", packetId=pid, device=nb, source=dev_id)

    # 4) operator acknowledgement becomes visible once the origin knows about delivery
    for rec in mesh["packets"].values():
        if rec.get("incidentId") and rec["status"] == "DELIVERED" and rec["originAcked"]:
            inc = db.get(Incident, rec["incidentId"])
            if inc is not None and inc.acknowledged_at is not None:
                rec["status"] = "ACKNOWLEDGED"

    advance_synthetic_units(db, st)
    flag_modified(st, "mesh")
    _log(
        st,
        "TICK",
        f"Radio round {st.tick}: {report['hops']} hops, {report['delivered']} delivered, {report['duplicates']} duplicates at server",
    )
    queue_event(db, "SIMULATION_UPDATED", {"tick": st.tick, **report})
    return report


def advance_synthetic_units(db: Session, st: SimulationState) -> int:
    """Move simulated units (no human operator) one mission step per tick - labelled SIMULATION."""
    moved = 0
    nxt = {"ASSIGNED": "ACCEPTED", "ACCEPTED": "EN_ROUTE", "EN_ROUTE": "ON_SCENE", "ON_SCENE": "RESOLVED"}
    for a in list(db.scalars(select(ResourceAssignment).where(ResourceAssignment.status.in_(tuple(nxt))))):
        if a.status not in nxt:
            continue  # resolved earlier in this tick together with a sibling mission on the same incident
        rsp = db.get(Responder, a.responder_id) if a.responder_id else None
        if rsp is not None and rsp.user_id is not None:
            continue  # a real person drives this mission
        # stay on scene / en route for a couple of ticks so the demo reads naturally
        stamp = {"EN_ROUTE": a.en_route_at, "ON_SCENE": a.on_scene_at}.get(a.status)
        if stamp is not None and (utcnow() - stamp) < timedelta(seconds=8):
            continue
        res = db.get(Resource, a.resource_id)
        label = f"SIMULATION: {rsp.callsign if rsp else (res.name if res else a.resource_id)}"
        update_assignment_status(db, a, nxt[a.status], actor=label)
        moved += 1
    return moved


# ------------------------------------------------------------------ storyline
def storyline() -> list[dict[str, Any]]:
    return list(scenario()["simulation"]["storyline"])


def advance(db: Session, user: User | None) -> dict[str, Any]:
    st = get_state(db)
    steps = storyline()
    if st.step >= len(steps):
        report = mesh_tick(db, st)
        return {"step": st.step, "done": True, "label": "Storyline complete - radio round only", "tick": report}
    step = steps[st.step]
    st.step += 1
    detail: dict[str, Any] = {}
    action = step["action"]
    if action == "ISSUE_ALERT":
        a = issue_flood_warning(db, user)
        detail = {"alertId": a.id}
    elif action == "DELIVER_ALERT":
        alert_poly = scenario()["floodWarningTemplate"]["polygon"]
        n = sum(1 for d in st.mesh["devices"] if point_in_geometry(d["lat"], d["lng"], [alert_poly]))
        st.mesh["alertsDelivered"] = st.mesh.get("alertsDelivered", 0) + n
        _event(st.mesh, st.tick, "ALERT_DELIVERED", devices=n)
        detail = {"devices": n}
    elif action in ("REPORT", "SOS"):
        rep = step["report"]
        if action == "SOS":
            payload = {
                "emergencyType": "TRAPPED",
                "people": rep.get("people"),
                "injured": rep.get("injured"),
                "critical": rep.get("critical", False),
                "description": rep["text"],
                "reporterLabel": _device(st.mesh, step["device"])["label"],
            }
            pkt = inject_packet(st, step["device"], "SOS", payload, rep["lat"], rep["lng"], "P1", step["label"])
        else:
            payload = {
                "type": rep["type"],
                "description": rep["text"],
                "people": rep.get("people"),
                "roadStatus": rep.get("roadStatus"),
                "reporterLabel": _device(st.mesh, step["device"])["label"],
            }
            pkt = inject_packet(
                st,
                step["device"],
                "INCIDENT_REPORT",
                payload,
                rep["lat"],
                rep["lng"],
                "P1" if rep["type"] == "PERSON_TRAPPED" else "P3",
                step["label"],
            )
            # A connected phone uploads straight away (hop 0).
            dev = _device(st.mesh, step["device"])
            if has_internet(st, dev):
                mesh_tick(db, st)
        detail = {"packetId": pkt["id"]}
    elif action == "NETWORK":
        set_network(db, step["network"], step.get("gateway"), user)
        detail = get_network(db)
    elif action == "RELAY_TICK":
        for _ in range(int(step.get("count", 1))):
            detail = mesh_tick(db, st)
    _log(st, "STEP", f"Step {step['step']}: {step['label']}", step=step["step"])
    flag_modified(st, "mesh")
    queue_event(db, "SIMULATION_UPDATED", {"step": st.step, "label": step["label"]})
    if user:
        audit(db, user, "simulation.advance", "simulation", "1", {"step": step["step"], "label": step["label"]})
    return {"step": st.step, "done": st.step >= len(steps), "label": step["label"], "action": action, "detail": detail}


# ------------------------------------------------------------------ synthetic incident load
LOAD_TEMPLATES: list[tuple[str, str, float]] = [
    ("PERSON_TRAPPED", "{n} people trapped, water rising fast near {area}", 0.18),
    ("FLOOD", "water entered houses in {area}, {n} people need to move", 0.2),
    ("MEDICAL_EMERGENCY", "elderly person unwell, cannot reach hospital from {area}", 0.12),
    ("WATER_SHORTAGE", "no drinking water for {n} people at {area}", 0.12),
    ("FOOD_SHORTAGE", "{n} families need food near {area}", 0.1),
    ("POWER_OUTAGE", "no electricity in {area} since morning", 0.1),
    ("PERSON_TRAPPED", "paani ghus gaya, {n} log phans gaye {area} mein", 0.08),
    ("BUILDING_COLLAPSE", "wall collapsed near {area}, {n} people injured", 0.05),
    ("FIRE", "short circuit fire in a flooded building at {area}", 0.05),
]


def _hotspots(rng: random.Random, count: int) -> list[tuple[float, float]]:
    zones = demo_hazard_zones()
    pts: list[tuple[float, float]] = []
    attempts = 0
    while len(pts) < count and attempts < count * 60:
        attempts += 1
        z = zones[rng.randrange(len(zones))]
        s, w, n, e = bbox_of(z["geometry"])
        lat, lng = rng.uniform(s, n), rng.uniform(w, e)
        if point_in_geometry(lat, lng, z["geometry"]) or rng.random() < 0.15:
            pts.append((lat, lng))
    return pts


def generate_load(db: Session, st: SimulationState, n: int) -> dict[str, Any]:
    """Create n synthetic citizen reports as packets on virtual phones (deterministic per seed)."""
    from app.services.geo import area_name

    n = max(0, min(500, n))
    rng = random.Random(st.seed * 1000 + st.incident_load + n)
    mesh = st.mesh
    weights = [w for *_, w in LOAD_TEMPLATES]
    pts = _hotspots(rng, max(1, n // 3))
    created = 0
    for i in range(n):
        base = pts[i % len(pts)]
        lat = base[0] + rng.uniform(-0.0015, 0.0015)
        lng = base[1] + rng.uniform(-0.0015, 0.0015)
        typ, text, _ = rng.choices(LOAD_TEMPLATES, weights=weights, k=1)[0]
        people = rng.choice([1, 2, 3, 4, 5, 6, 8, 12])
        area = area_name(lat, lng) or "the area"
        dev_id = f"SIM-L{st.incident_load + i:04d}"
        _ensure_device(
            mesh,
            {
                "id": dev_id,
                "label": f"Simulated citizen phone {st.incident_load + i}",
                "lat": lat,
                "lng": lng,
                "gateway": False,
                "virtual": True,
                "load": True,
            },
        )
        payload = {
            "type": typ,
            "description": text.format(n=people, area=area),
            "people": people,
            "reporterLabel": "simulated citizen",
        }
        inject_packet(
            st,
            dev_id,
            "INCIDENT_REPORT",
            payload,
            lat,
            lng,
            "P1" if typ == "PERSON_TRAPPED" else "P3",
            f"Load report {i + 1}",
        )
        created += 1
    st.incident_load += created
    _log(st, "LOAD", f"Generated {created} synthetic reports on virtual phones")
    flag_modified(st, "mesh")
    return {"created": created, "totalLoad": st.incident_load}


def start(db: Session, user: User | None, load: int, network: str | None) -> dict[str, Any]:
    st = get_state(db)
    st.running = True
    st.started_at = st.started_at or utcnow()
    if network:
        set_network(db, network, None, user)
    out = generate_load(db, st, load) if load else {"created": 0}
    _log(st, "START", f"Simulation started (load {load}, network {st.network_state})")
    if user:
        audit(db, user, "simulation.start", "simulation", "1", {"load": load, "network": st.network_state})
    queue_event(db, "SIMULATION_UPDATED", {"running": True})
    return {"running": True, **out}


def stop(db: Session, user: User | None) -> dict[str, Any]:
    st = get_state(db)
    st.running = False
    _log(st, "STOP", "Simulation paused")
    if user:
        audit(db, user, "simulation.stop", "simulation", "1", {})
    queue_event(db, "SIMULATION_UPDATED", {"running": False})
    return {"running": False}


def add_virtual_device(db: Session, lat: float, lng: float, gateway: bool, label: str | None) -> dict[str, Any]:
    st = get_state(db)
    dev = {
        "id": f"SIM-X{len(st.mesh['devices']):03d}",
        "label": label or "Added virtual phone",
        "lat": lat,
        "lng": lng,
        "gateway": gateway,
        "virtual": True,
    }
    _ensure_device(st.mesh, dev)
    flag_modified(st, "mesh")
    return dev


def state_view(db: Session) -> dict[str, Any]:
    st = get_state(db)
    mesh = st.mesh
    lk = links(mesh)
    steps = storyline()
    devices = []
    for d in mesh["devices"]:
        acked = set(mesh["acked"][d["id"]])
        held = mesh["held"][d["id"]]
        devices.append(
            {
                **d,
                "internet": has_internet(st, d),
                "peers": lk.get(d["id"], []),
                "queued": sum(1 for p in held if p["id"] not in acked and p["relayPath"][0]["deviceId"] == d["id"]),
                "carrying": sum(1 for p in held if p["id"] not in acked and p["relayPath"][0]["deviceId"] != d["id"]),
                "delivered": sum(1 for p in held if p["id"] in acked),
            }
        )
    packets = sorted(mesh["packets"].values(), key=lambda p: p["createdAt"], reverse=True)
    return {
        "network": get_network(db),
        "tick": st.tick,
        "step": st.step,
        "running": st.running,
        "storyline": [{**s, "done": i < st.step} for i, s in enumerate(steps)],
        "nextStep": steps[st.step] if st.step < len(steps) else None,
        "radioRangeM": mesh["radioRangeM"],
        "devices": [d for d in devices if not d.get("load")][:40] + [d for d in devices if d.get("load")][:200],
        "packets": packets[:60],
        "events": mesh["events"][-80:],
        "log": (st.log or [])[-40:],
        "incidentLoad": st.incident_load,
        "alertsDelivered": mesh.get("alertsDelivered", 0),
        "label": "SIMULATION - virtual phones, labelled synthetic data",
    }


def mesh_stats(db: Session) -> dict[str, int]:
    st = get_state(db)
    mesh = st.mesh
    queued = 0
    for dev_id, held in mesh["held"].items():
        acked = set(mesh["acked"][dev_id])
        queued += sum(1 for p in held if p["id"] not in acked and p["relayPath"][0]["deviceId"] == dev_id)
    hops = sum(1 for e in mesh["events"] if e["kind"] == "HOP")
    return {
        "simCreated": len(mesh["packets"]),
        "simQueued": queued,
        "simHopEvents": hops,
        "simDelivered": sum(1 for p in mesh["packets"].values() if p["status"] in ("DELIVERED", "ACKNOWLEDGED")),
        "simAlertsDelivered": mesh.get("alertsDelivered", 0),
    }


def responders_without_users(db: Session) -> list[Responder]:
    return [r for r in db.scalars(select(Responder)) if r.user_id is None]
