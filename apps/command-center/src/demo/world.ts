/**
 * Local demo world: the command center's offline/demo data source.
 *
 * Everything here is computed, not drawn: incidents come from the scenario's reports
 * through the same clustering / verification / triage rules as the backend, the
 * virtual phones run the real shared RelayEngine (protocol v1 packets, dedup, TTL,
 * ACK back-propagation) and routes/ETAs come from A* on the OSM road graph.
 * The UI labels this mode "LOCAL DEMO DATA" - the API data source replaces it when a
 * backend is connected.
 */
import {
  HazardModel,
  MemoryRelayStore,
  RelayEngine,
  RoadGraph,
  extractIncident,
  haversineM,
  planRoute,
  pointInGeometry,
  triage,
  validatePacket,
  type AlertSeverity,
  type ClosureInput,
  type HazardInput,
  type IncidentType,
  type MessagePacket,
  type PushResult,
  type RouteResult,
  type TriageFactor,
} from '@disaster-os/shared';
import {
  demoHazardZones,
  facilities as facilityData,
  nearestPlace,
  roadGraphData,
} from '@disaster-os/shared/data';
import scenarioJson from '../../../../data/demo/scenario_chandigarh_flood.json';

type Scenario = typeof scenarioJson;
const scenario = scenarioJson as Scenario;
const MIN = 60_000;

export type FieldNetwork = 'ONLINE' | 'DEGRADED' | 'OFFLINE';
export type Priority = 'P1' | 'P2' | 'P3';

export interface WReport {
  id: string;
  incidentId: string;
  type: IncidentType;
  isSos: boolean;
  source: 'CITIZEN' | 'RESPONDER' | 'OFFICIAL';
  description: string;
  lat: number;
  lng: number;
  people: number;
  injured: number;
  critical: boolean;
  trapped: boolean;
  vulnerable: boolean;
  isolated: boolean;
  roadClaim: 'BLOCKED' | 'OPEN' | null;
  reporterLabel: string;
  deviceId: string | null;
  packetId: string | null;
  via: 'INTERNET' | 'SIMULATED_MESH' | 'SEED';
  hopCount: number;
  relayPath: { deviceId: string; at: string; transport: string }[];
  reportedAt: number;
  receivedAt: number;
  engine: string;
  clusterScore: number;
}

export interface WEvent {
  id: number;
  incidentId: string;
  type: string;
  actor: string;
  at: number;
  data: Record<string, unknown>;
}

export interface WAssignment {
  id: string;
  incidentId: string;
  resourceId: string;
  status: 'ASSIGNED' | 'ACCEPTED' | 'EN_ROUTE' | 'ON_SCENE' | 'RESOLVED';
  etaMin: number | null;
  distanceKm: number | null;
  assignedAt: number;
  route: RouteResult | null;
}

export interface WIncident {
  id: string;
  type: IncidentType;
  title: string;
  lat: number;
  lng: number;
  area: string;
  priority: Priority;
  suggestedPriority: Priority;
  priorityConfirmed: boolean;
  priorityScore: number;
  priorityFactors: TriageFactor[];
  status: 'NEW' | 'TRIAGED' | 'ASSIGNED' | 'EN_ROUTE' | 'ON_SCENE' | 'RESOLVED';
  verification: 'UNVERIFIED' | 'CORROBORATED' | 'RESPONDER_VERIFIED' | 'OFFICIAL' | 'DISPUTED';
  confidence: number;
  reportCount: number;
  responderConfirmations: number;
  people: number;
  injured: number;
  critical: boolean;
  trapped: boolean;
  vulnerable: boolean;
  isolated: boolean;
  isSos: boolean;
  hazardId: string | null;
  hazardName: string | null;
  hazardSeverity: AlertSeverity | null;
  claims: Partial<Record<'BLOCKED' | 'OPEN', number>>;
  lastResponderVerificationAt: number | null;
  recommendation: string | null;
  createdAt: number;
  lastReportAt: number;
  lastVerifiedAt: number | null;
  acknowledgedAt: number | null;
  resolvedAt: number | null;
  closureId: string | null;
  /** set by the server (no new evidence for 6 h); the demo derives it in the queue */
  stale?: boolean;
}

export interface WResource {
  id: string;
  name: string;
  type: string;
  status: 'AVAILABLE' | 'ASSIGNED' | 'EN_ROUTE' | 'ON_SCENE' | 'UNAVAILABLE';
  lat: number;
  lng: number;
  base: string;
  skills: string[];
  equipment: string[];
  quantity?: number;
  unit?: string;
  crew?: number;
  note?: string;
  responder: string | null;
  humanOperated: boolean;
}

export interface WShelter {
  id: string;
  name: string;
  lat: number;
  lng: number;
  capacity: number;
  occupancy: number;
  water: string;
  food: string;
  medical: string;
  accessible: boolean;
  medicalSupport: boolean;
  hazardName: string | null;
}

export interface WClosure {
  id: string;
  roadName: string;
  lat: number;
  lng: number;
  radiusM: number;
  status: 'CLOSED' | 'UNCERTAIN' | 'OPEN';
  reason: string;
  source: string;
  reportedAt: number;
  verifiedAt: number | null;
  edgeIds: number[];
  incidentId: string | null;
}

export interface WAlert {
  id: string;
  title: string;
  description: string;
  severity: string;
  urgency: string;
  certainty: string;
  status: string;
  areaDesc: string;
  polygon: number[][][];
  instructions: string;
  avoidRoads: string[];
  effectiveAt: number;
  expiresAt: number;
  source: string;
}

export interface WHazard {
  id: string;
  name: string;
  severity: AlertSeverity;
  description: string;
  geometry: GeoJSON.Geometry;
}

export interface SimDevice {
  id: string;
  label: string;
  lat: number;
  lng: number;
  gateway: boolean;
  engine: RelayEngine;
  store: MemoryRelayStore;
}

export interface TraceEvent {
  kind:
    'CREATE' | 'HOP' | 'DUPLICATE_DROPPED' | 'UPLOAD' | 'DUPLICATE_AT_SERVER' | 'ACK_AT_ORIGIN' | 'TRIAGED';
  packetId: string;
  at: number;
  tick: number;
  from?: string;
  to?: string;
  hop?: number;
  ttl?: number;
  incidentId?: string | null;
  detail?: string;
}

export interface PacketSummary {
  id: string;
  type: string;
  label: string;
  origin: string;
  createdAt: number;
  status: 'STORED LOCALLY' | 'RELAYING' | 'DELIVERED' | 'ACKNOWLEDGED' | 'REJECTED';
  path: string[];
  hops: number;
  ttlAtUpload: number | null;
  uploadedBy: string | null;
  deliveredAt: number | null;
  incidentId: string | null;
  duplicatesAtServer: number;
  originAcked: boolean;
}

const RELATED: Record<string, number> = {
  'FLOOD|PERSON_TRAPPED': 0.7,
  'BUILDING_COLLAPSE|PERSON_TRAPPED': 0.7,
  'FIRE|PERSON_TRAPPED': 0.6,
  'MEDICAL_EMERGENCY|PERSON_TRAPPED': 0.6,
  'FLOODED_ROAD|ROAD_BLOCKAGE': 0.8,
  'LANDSLIDE|ROAD_BLOCKAGE': 0.6,
  'FIRE|MEDICAL_EMERGENCY': 0.4,
};
const ROAD_TYPES = new Set<string>(['FLOODED_ROAD', 'ROAD_BLOCKAGE']);
const TYPE_ORDER: IncidentType[] = [
  'PERSON_TRAPPED',
  'BUILDING_COLLAPSE',
  'FIRE',
  'MEDICAL_EMERGENCY',
  'LANDSLIDE',
  'FLOODED_ROAD',
  'FLOOD',
  'MISSING_PERSON',
  'ROAD_BLOCKAGE',
  'INFRASTRUCTURE_DAMAGE',
  'POWER_OUTAGE',
  'WATER_SHORTAGE',
  'FOOD_SHORTAGE',
  'OTHER',
];
export const TYPE_LABEL: Record<string, string> = {
  FLOOD: 'Flooding',
  FLOODED_ROAD: 'Flooded road',
  FIRE: 'Fire',
  ROAD_BLOCKAGE: 'Road blocked',
  BUILDING_COLLAPSE: 'Building collapse',
  PERSON_TRAPPED: 'People trapped',
  MEDICAL_EMERGENCY: 'Medical emergency',
  LANDSLIDE: 'Landslide',
  MISSING_PERSON: 'Missing person',
  INFRASTRUCTURE_DAMAGE: 'Infrastructure damage',
  POWER_OUTAGE: 'Power outage',
  WATER_SHORTAGE: 'Water shortage',
  FOOD_SHORTAGE: 'Food shortage',
  OTHER: 'Incident',
};
const SOS_TYPE: Record<string, IncidentType> = {
  MEDICAL: 'MEDICAL_EMERGENCY',
  FIRE: 'FIRE',
  FLOOD: 'FLOOD',
  TRAPPED: 'PERSON_TRAPPED',
  BUILDING_COLLAPSE: 'BUILDING_COLLAPSE',
  LANDSLIDE: 'LANDSLIDE',
  OTHER: 'OTHER',
};
const SEVERITY_RANK: Record<string, number> = { EXTREME: 4, SEVERE: 3, MODERATE: 2, MINOR: 1, UNKNOWN: 0 };

function typeCompat(a: string, b: string): number {
  if (a === b) return 1;
  return RELATED[[a, b].sort().join('|')] ?? 0;
}

function tokens(s: string): Set<string> {
  return new Set(
    s
      .toLowerCase()
      .split(/[^\p{L}\p{N}']+/u)
      .filter((t) => t.length > 2),
  );
}

function jaccard(a: string, b: string): number {
  const ta = tokens(a);
  const tb = tokens(b);
  if (!ta.size || !tb.size) return 0;
  let inter = 0;
  for (const t of ta) if (tb.has(t)) inter++;
  return inter / (ta.size + tb.size - inter);
}

function areaName(lat: number, lng: number): string {
  const p = nearestPlace(lat, lng);
  if (!p) return 'Unknown area';
  return p.city === 'Chandigarh' ? p.name : `${p.name}, ${p.city}`;
}

export class DemoWorld {
  readonly mode = 'demo' as const;
  readonly graph = RoadGraph.fromData(roadGraphData);
  readonly startedAt: number;
  clock: number;
  tick = 0;
  step = 0;
  network: FieldNetwork = 'ONLINE';
  gatewayAvailable = true;
  networkChangedAt: number;
  offlineSince: number | null = null;
  offlineMs = 0;

  incidents = new Map<string, WIncident>();
  reports: WReport[] = [];
  events: WEvent[] = [];
  assignments: WAssignment[] = [];
  resources: WResource[] = [];
  shelters: WShelter[] = [];
  closures: WClosure[] = [];
  hazards: WHazard[] = [];
  alerts: WAlert[] = [];
  hospitals = [] as { id: string; name: string; lat: number; lng: number; beds: number; trauma: boolean }[];
  devices: SimDevice[] = [];
  trace: TraceEvent[] = [];
  packets = new Map<string, PacketSummary>();
  audit: { at: number; actor: string; action: string }[] = [];
  serverSeen = new Map<string, { incidentId: string | null; count: number }>();
  alertsDelivered = 0;

  private seq = 0;
  private eventSeq = 0;
  private inflight: { from: string; to: string; data: string }[] = [];
  private modelCache: { key: string; model: HazardModel } | null = null;
  readonly radioRangeM = scenario.simulation.radioRangeM;

  constructor(now = Date.now()) {
    this.startedAt = now;
    this.clock = now;
    this.networkChangedAt = now;
    this.seed();
  }

  now(): number {
    return this.clock;
  }

  // ---------------------------------------------------------------- seeding
  private seed(): void {
    const t = (min: number) => this.startedAt + min * MIN;
    this.hazards = demoHazardZones.features.map((f) => ({
      id: String(f.properties!.id),
      name: String(f.properties!.name),
      severity: f.properties!.severity as AlertSeverity,
      description: String(f.properties!.description),
      geometry: f.geometry,
    }));
    for (const h of scenario.hospitals) {
      const fac = facilityData.find((f) => f.name === h.match);
      if (fac)
        this.hospitals.push({
          id: fac.id,
          name: h.short,
          lat: fac.lat,
          lng: fac.lng,
          beds: h.beds,
          trauma: h.trauma,
        });
    }
    this.shelters = scenario.shelters.map((s) => ({
      id: s.id,
      name: s.name,
      lat: s.lat,
      lng: s.lng,
      capacity: s.capacity,
      occupancy: s.occupancy,
      water: s.water,
      food: s.food,
      medical: s.medical,
      accessible: s.accessible,
      medicalSupport: s.medicalSupport,
      hazardName: this.hazardAt(s.lat, s.lng)?.name ?? null,
    }));
    const responderUser = new Map(
      scenario.users
        .filter((u) => 'responder' in u)
        .map((u) => [(u as { responder: string }).responder, u.email]),
    );
    this.resources = scenario.resources.map((r) => {
      const rsp = scenario.responders.find((x) => x.resource === r.id);
      return {
        id: r.id,
        name: r.name,
        type: r.type,
        status: (r as { status?: WResource['status'] }).status ?? 'AVAILABLE',
        lat: r.lat,
        lng: r.lng,
        base: r.base,
        skills: (r as { skills?: string[] }).skills ?? [],
        equipment: (r as { equipment?: string[] }).equipment ?? [],
        quantity: (r as { quantity?: number }).quantity,
        unit: (r as { unit?: string }).unit,
        crew: (r as { crew?: number }).crew,
        note: (r as { note?: string }).note,
        responder: rsp?.callsign ?? null,
        humanOperated: rsp ? responderUser.has(rsp.id) : false,
      };
    });
    this.closures = scenario.roadClosures.map((c) => ({
      id: c.id,
      roadName: c.roadName,
      lat: c.lat,
      lng: c.lng,
      radiusM: c.radiusM,
      status: c.status as WClosure['status'],
      reason: c.reason,
      source: c.source,
      reportedAt: t(c.reportedAt),
      verifiedAt: c.verifiedAt == null ? null : t(c.verifiedAt),
      edgeIds: this.graph.edgesForClosure(c.lat, c.lng, c.radiusM, c.roadName),
      incidentId: null,
    }));
    for (const a of scenario.alerts) {
      this.alerts.push({
        id: a.id,
        title: a.title,
        description: a.description,
        severity: a.severity,
        urgency: a.urgency,
        certainty: a.certainty,
        status: a.status,
        areaDesc: a.areaDesc,
        polygon: [a.polygon],
        instructions: a.instructions,
        avoidRoads: [],
        effectiveAt: t(a.effectiveAt),
        expiresAt: t(a.expiresAt),
        source: a.source,
      });
    }
    for (const inc of scenario.incidents) {
      let incidentId: string | null = null;
      inc.reports.forEach((r, idx) => {
        const rr = r as {
          at: number;
          source: string;
          text: string;
          roadStatus?: string;
          people?: number;
          injured?: number;
          vulnerable?: boolean;
          isolated?: boolean;
          responder?: string;
        };
        const res = this.ingest(
          {
            type: inc.type as IncidentType,
            lat: inc.lat,
            lng: inc.lng,
            description: rr.text,
            source: rr.source as WReport['source'],
            people: rr.people,
            injured: rr.injured,
            vulnerable: rr.vulnerable,
            isolated: rr.isolated,
            roadClaim: (rr.roadStatus as WReport['roadClaim']) ?? null,
            reporterLabel: rr.responder
              ? (scenario.responders.find((x) => x.id === rr.responder)?.callsign ?? 'Responder')
              : rr.source === 'OFFICIAL'
                ? 'Traffic police (official)'
                : 'Citizen',
            reportedAt: t(rr.at),
            via: 'SEED',
            title: idx === 0 ? inc.title : undefined,
          },
          false,
        );
        incidentId = res.incidentId;
      });
      const incident = incidentId ? this.incidents.get(incidentId) : undefined;
      if (!incident) continue;
      const seedAssign =
        (inc as { assign?: { resource: string; status: string; at: number; resolvedAt?: number }[] })
          .assign ?? [];
      for (const a of seedAssign) {
        const res = this.resources.find((r) => r.id === a.resource);
        if (!res) continue;
        const asg: WAssignment = {
          id: `ASG-${++this.seq}`,
          incidentId: incident.id,
          resourceId: res.id,
          status: a.status as WAssignment['status'],
          etaMin: null,
          distanceKm: Math.round(haversineM(res.lat, res.lng, incident.lat, incident.lng) / 100) / 10,
          assignedAt: t(a.at),
          route: null,
        };
        this.assignments.push(asg);
        this.event(incident.id, 'RESOURCE_ASSIGNED', 'Demo Operator', t(a.at), { resource: res.name });
        if (a.status === 'RESOLVED') {
          this.event(incident.id, 'RESOLVED', res.responder ?? res.name, t(a.resolvedAt ?? a.at + 30), {});
        } else {
          res.status = a.status === 'EN_ROUTE' ? 'EN_ROUTE' : 'ASSIGNED';
          this.event(incident.id, 'RESPONDER_EN_ROUTE', res.responder ?? res.name, t(a.at + 4), {});
        }
      }
      if (inc.status === 'RESOLVED') {
        incident.status = 'RESOLVED';
        incident.resolvedAt = t(-80);
      } else if (seedAssign.length) {
        incident.status = 'EN_ROUTE';
        incident.priorityConfirmed = true;
        incident.acknowledgedAt = t(seedAssign[0]!.at);
      }
    }
    for (const d of scenario.simulation.devices) {
      const store = new MemoryRelayStore();
      const device: SimDevice = { ...d, store, engine: null as unknown as RelayEngine };
      device.engine = new RelayEngine({
        deviceId: d.id,
        store,
        clock: () => this.clock,
        transport: {
          connectedPeers: () => this.peersOf(d.id).map((p) => ({ endpointId: p, deviceId: p })),
          send: async (to, data) => {
            this.inflight.push({ from: d.id, to, data });
          },
        },
        uplink: {
          isAvailable: () => this.hasInternet(device),
          push: async (packets) => this.serverPush(packets, d.id),
        },
      });
      this.devices.push(device);
    }
  }

  // ---------------------------------------------------------------- geo helpers
  hazardAt(lat: number, lng: number): WHazard | null {
    let best: WHazard | null = null;
    for (const h of this.hazards)
      if (
        pointInGeometry(lat, lng, h.geometry as never) &&
        (!best || SEVERITY_RANK[h.severity]! > SEVERITY_RANK[best.severity]!)
      )
        best = h;
    return best;
  }

  model(): HazardModel {
    const closures: ClosureInput[] = this.closures.map((c) => ({
      id: c.id,
      roadName: c.roadName,
      lat: c.lat,
      lng: c.lng,
      radiusM: c.radiusM,
      effectiveStatus: c.status === 'OPEN' ? 'OPEN' : 'BLOCKED',
      edgeIds: c.edgeIds,
      reason: c.reason,
    }));
    const hazards: HazardInput[] = this.hazards.map((h) => ({
      id: h.id,
      name: h.name,
      severity: h.severity,
      polygon: h.geometry as never,
    }));
    const key = JSON.stringify(closures.map((c) => [c.id, c.effectiveStatus]));
    if (!this.modelCache || this.modelCache.key !== key)
      this.modelCache = { key, model: new HazardModel(this.graph, { hazards, closures }) };
    return this.modelCache.model;
  }

  route(
    from: { lat: number; lng: number },
    to: { lat: number; lng: number },
    profile: 'responder' | 'evacuation' = 'responder',
  ): RouteResult {
    return planRoute(this.graph, this.model(), { from, to, profile });
  }

  // ---------------------------------------------------------------- incidents
  private event(
    incidentId: string,
    type: string,
    actor: string,
    at: number,
    data: Record<string, unknown>,
  ): void {
    this.events.push({ id: ++this.eventSeq, incidentId, type, actor, at, data });
  }

  ingest(
    inp: {
      type: IncidentType;
      lat: number;
      lng: number;
      description: string;
      source: WReport['source'];
      people?: number | null;
      injured?: number | null;
      critical?: boolean;
      vulnerable?: boolean;
      isolated?: boolean;
      roadClaim?: WReport['roadClaim'];
      reporterLabel: string;
      reportedAt: number;
      via: WReport['via'];
      isSos?: boolean;
      deviceId?: string;
      packetId?: string;
      hopCount?: number;
      relayPath?: WReport['relayPath'];
      title?: string;
    },
    live = true,
  ): { incidentId: string; merged: boolean; score: number } {
    const hz = this.hazardAt(inp.lat, inp.lng);
    const ex = extractIncident(inp.description, {
      isSos: inp.isSos,
      hazardSeverity: hz?.severity ?? null,
      now: inp.reportedAt,
    });
    let type = inp.type;
    if (type === 'OTHER' && ex.type !== 'OTHER') type = ex.type;
    const report: WReport = {
      id: `R-${inp.packetId ?? ++this.seq}`,
      incidentId: '',
      type,
      isSos: !!inp.isSos,
      source: inp.source,
      description: inp.description,
      lat: inp.lat,
      lng: inp.lng,
      people: inp.people ?? ex.peopleAffected ?? 0,
      injured: inp.injured ?? ex.injured ?? 0,
      critical: !!inp.critical || ex.criticalMedical,
      trapped: type === 'PERSON_TRAPPED' || ex.trapped,
      vulnerable: !!inp.vulnerable || ex.vulnerable,
      isolated: !!inp.isolated || ex.isolated,
      roadClaim: inp.roadClaim ?? ex.roadClaim,
      reporterLabel: inp.reporterLabel,
      deviceId: inp.deviceId ?? null,
      packetId: inp.packetId ?? null,
      via: inp.via,
      hopCount: inp.hopCount ?? 0,
      relayPath: inp.relayPath ?? [],
      reportedAt: inp.reportedAt,
      receivedAt: live ? this.clock : inp.reportedAt,
      engine: ex.engine,
      clusterScore: 0,
    };

    // clustering: same closure first, then weighted similarity
    let target: WIncident | null = null;
    let score = 0;
    if (ROAD_TYPES.has(type)) {
      const c = this.closures.find((c) => haversineM(c.lat, c.lng, inp.lat, inp.lng) <= c.radiusM + 150);
      if (c?.incidentId) {
        target = this.incidents.get(c.incidentId) ?? null;
        score = 1;
      }
    }
    if (!target) {
      for (const inc of this.incidents.values()) {
        if (inc.status === 'RESOLVED') continue;
        const compat = typeCompat(type, inc.type);
        if (!compat || ROAD_TYPES.has(type) !== ROAD_TYPES.has(inc.type)) continue;
        const radius = ROAD_TYPES.has(type) ? 300 : 400;
        const d = haversineM(inp.lat, inp.lng, inc.lat, inc.lng);
        const dt = Math.abs(inp.reportedAt - inc.lastReportAt);
        if (d > radius || dt > 6 * 3600_000) continue;
        const s =
          0.45 * (1 - d / radius) +
          0.2 * (1 - dt / (6 * 3600_000)) +
          0.25 * compat +
          0.1 * jaccard(inp.description, inc.title);
        if (s > score) {
          score = s;
          target = inc;
        }
      }
      if (score < 0.55) target = null;
    }
    const merged = !!target;
    if (!target) {
      const id = `INC-${String(this.incidents.size + 1).padStart(4, '0')}`;
      const area = areaName(inp.lat, inp.lng);
      target = {
        id,
        type,
        title: inp.title ?? `${inp.isSos ? 'SOS: ' : ''}${TYPE_LABEL[type]} - ${area}`,
        lat: inp.lat,
        lng: inp.lng,
        area,
        priority: 'P3',
        suggestedPriority: 'P3',
        priorityConfirmed: false,
        priorityScore: 0,
        priorityFactors: [],
        status: 'NEW',
        verification: 'UNVERIFIED',
        confidence: 0.35,
        reportCount: 0,
        responderConfirmations: 0,
        people: 0,
        injured: 0,
        critical: false,
        trapped: false,
        vulnerable: false,
        isolated: false,
        isSos: false,
        hazardId: null,
        hazardName: null,
        hazardSeverity: null,
        claims: {},
        lastResponderVerificationAt: null,
        recommendation: null,
        createdAt: inp.reportedAt,
        lastReportAt: inp.reportedAt,
        lastVerifiedAt: null,
        acknowledgedAt: null,
        resolvedAt: null,
        closureId: null,
      };
      this.incidents.set(id, target);
      this.event(id, 'REPORTED', inp.reporterLabel, inp.reportedAt, { via: inp.via, isSos: !!inp.isSos });
    }
    report.incidentId = target.id;
    report.clusterScore = Math.round(score * 100) / 100;
    this.reports.push(report);

    if (TYPE_ORDER.indexOf(type) < TYPE_ORDER.indexOf(target.type)) target.type = type;
    target.people = Math.max(target.people, report.people);
    target.injured = Math.max(target.injured, report.injured);
    target.critical ||= report.critical;
    target.trapped ||= report.trapped;
    target.vulnerable ||= report.vulnerable;
    target.isolated ||= report.isolated;
    if (inp.isSos && !target.isSos) {
      target.isSos = true;
      if (!target.title.startsWith('SOS')) target.title = `SOS: ${target.title}`;
    }
    target.lastReportAt = Math.max(target.lastReportAt, inp.reportedAt);

    (inp.relayPath ?? []).slice(1).forEach((hop, i) =>
      this.event(target!.id, 'RELAYED', hop.deviceId, Date.parse(hop.at), {
        hop: i + 1,
        transport: hop.transport,
      }),
    );
    if (live)
      this.event(target.id, 'RECEIVED', 'server', this.clock, { via: inp.via, hops: inp.hopCount ?? 0 });
    if (merged)
      this.event(target.id, 'REPORT_ADDED', 'clustering', live ? this.clock : inp.reportedAt, {
        score: report.clusterScore,
      });

    this.recomputeVerification(target);
    const before = target.suggestedPriority;
    this.retriage(target);
    if (!merged || before !== target.suggestedPriority)
      this.event(
        target.id,
        merged ? 'PRIORITY_CHANGED' : 'TRIAGED',
        'triage engine',
        live ? this.clock : inp.reportedAt,
        {
          priority: target.suggestedPriority,
          score: target.priorityScore,
        },
      );

    if (ROAD_TYPES.has(type) && report.roadClaim) {
      let c =
        this.closures.find((c) => haversineM(c.lat, c.lng, inp.lat, inp.lng) <= c.radiusM + 150) ?? null;
      if (!c && report.roadClaim === 'BLOCKED') {
        const edges = this.graph.edgesForClosure(inp.lat, inp.lng, 150, null);
        c = {
          id: `RC-${++this.seq}`,
          roadName: edges.length ? this.graph.edges[edges[0]!]!.name : 'Unnamed road',
          lat: inp.lat,
          lng: inp.lng,
          radiusM: 150,
          status: 'UNCERTAIN',
          reason: `${TYPE_LABEL[type]} reported by citizen`,
          source: inp.source,
          reportedAt: inp.reportedAt,
          verifiedAt: null,
          edgeIds: edges,
          incidentId: null,
        };
        this.closures.push(c);
      }
      if (c) {
        c.incidentId ??= target.id;
        target.closureId = c.id;
        const verified = this.lastVerifiedClaim(target);
        if (verified === 'BLOCKED') c.status = 'CLOSED';
        else if (verified === 'OPEN') c.status = 'OPEN';
        else if ((target.claims.BLOCKED ?? 0) > 0 && c.status !== 'CLOSED') c.status = 'UNCERTAIN';
      }
    }
    return { incidentId: target.id, merged, score };
  }

  private lastVerifiedClaim(inc: WIncident): 'BLOCKED' | 'OPEN' | null {
    const v = this.reports
      .filter((r) => r.incidentId === inc.id && r.source !== 'CITIZEN' && r.roadClaim)
      .sort((a, b) => a.reportedAt - b.reportedAt);
    return v.length ? v[v.length - 1]!.roadClaim : null;
  }

  private recomputeVerification(inc: WIncident): void {
    const rs = this.reports.filter((r) => r.incidentId === inc.id);
    const citizens = rs.filter((r) => r.source === 'CITIZEN');
    const responders = rs.filter((r) => r.source === 'RESPONDER');
    const official = rs.filter((r) => r.source === 'OFFICIAL');
    const claims: WIncident['claims'] = {};
    for (const r of rs) if (r.roadClaim) claims[r.roadClaim] = (claims[r.roadClaim] ?? 0) + 1;
    const conflicting = (claims.BLOCKED ?? 0) > 0 && (claims.OPEN ?? 0) > 0;
    inc.reportCount = rs.length;
    inc.responderConfirmations = responders.length;
    inc.claims = claims;
    if (official.length) inc.verification = 'OFFICIAL';
    else if (responders.length) inc.verification = 'RESPONDER_VERIFIED';
    else if (conflicting) inc.verification = 'DISPUTED';
    else if (citizens.length >= 2) inc.verification = 'CORROBORATED';
    else inc.verification = 'UNVERIFIED';
    const verifiedTimes = [...responders, ...official].map((r) => r.reportedAt);
    inc.lastVerifiedAt = verifiedTimes.length ? Math.max(...verifiedTimes) : null;
    const total = (claims.BLOCKED ?? 0) + (claims.OPEN ?? 0);
    inc.confidence =
      inc.verification === 'OFFICIAL'
        ? 0.95
        : inc.verification === 'RESPONDER_VERIFIED'
          ? 0.88
          : inc.verification === 'DISPUTED'
            ? (0.7 * Math.max(claims.BLOCKED ?? 0, claims.OPEN ?? 0)) / Math.max(1, total)
            : Math.min(0.8, 0.35 + 0.12 * Math.max(0, citizens.length - 1));
    if (
      ['UNVERIFIED', 'CORROBORATED', 'DISPUTED'].includes(inc.verification) &&
      this.clock - inc.lastReportAt > 6 * 3600_000
    )
      inc.confidence *= 0.6;
    const vClaims = [...responders, ...official]
      .filter((r) => r.roadClaim)
      .sort((a, b) => a.reportedAt - b.reportedAt);
    const lastV = vClaims[vClaims.length - 1];
    inc.lastResponderVerificationAt = lastV?.reportedAt ?? null;
    if (total) {
      if (lastV) inc.recommendation = `${lastV.source} VERIFIED ${lastV.roadClaim}`;
      else if (claims.BLOCKED) inc.recommendation = 'TREAT AS BLOCKED UNTIL VERIFIED';
      else inc.recommendation = 'REPORTED OPEN (CITIZEN REPORTS ONLY)';
    }
  }

  private retriage(inc: WIncident): void {
    const hz = this.hazardAt(inc.lat, inc.lng);
    inc.hazardId = hz?.id ?? null;
    inc.hazardName = hz?.name ?? null;
    inc.hazardSeverity = hz?.severity ?? null;
    const r = triage({
      type: inc.type,
      isSos: inc.isSos,
      peopleAffected: inc.people,
      injured: inc.injured,
      criticalMedical: inc.critical,
      trapped: inc.trapped,
      vulnerable: inc.vulnerable,
      isolated: inc.isolated,
      hazardSeverity: hz?.severity ?? null,
      hazardName: hz?.name ?? null,
      reportedAt: inc.lastReportAt,
      verification: inc.verification,
      now: this.clock,
    });
    inc.suggestedPriority = r.priority;
    inc.priorityScore = r.score;
    inc.priorityFactors = r.factors;
    if (!inc.priorityConfirmed) inc.priority = r.priority;
  }

  timeline(incidentId: string): WEvent[] {
    return this.events.filter((e) => e.incidentId === incidentId).sort((a, b) => a.at - b.at || a.id - b.id);
  }

  reportsOf(incidentId: string): WReport[] {
    return this.reports
      .filter((r) => r.incidentId === incidentId)
      .sort((a, b) => a.reportedAt - b.reportedAt);
  }

  confirmPriority(id: string, priority: Priority): void {
    const inc = this.incidents.get(id);
    if (!inc) return;
    inc.priority = priority;
    inc.priorityConfirmed = true;
    inc.acknowledgedAt ??= this.clock;
    if (inc.status === 'NEW') inc.status = 'TRIAGED';
    this.event(id, 'PRIORITY_CONFIRMED', 'Demo Operator', this.clock, { priority });
    this.audit.push({ at: this.clock, actor: 'Demo Operator', action: `confirmed ${id} as ${priority}` });
  }

  // ---------------------------------------------------------------- allocation
  needsFor(inc: WIncident): { type: string; reason: string; skills: string[]; equipment: string[] }[] {
    const out: { type: string; reason: string; skills: string[]; equipment: string[] }[] = [];
    const need = (type: string, reason: string, skills: string[] = [], equipment: string[] = []) => {
      if (!out.some((n) => n.type === type)) out.push({ type, reason, skills, equipment });
    };
    const flood = inc.hazardId !== null;
    if ((inc.type === 'PERSON_TRAPPED' || inc.type === 'FLOOD') && flood) {
      need('BOAT', 'people in a flood zone need water rescue', ['FLOOD_CERTIFIED'], ['LIFE_JACKETS']);
      need('RESCUE_TEAM', 'rescue / evacuation support', ['SWIFT_WATER'], ['ROPE', 'LIFE_JACKETS']);
    } else if (['PERSON_TRAPPED', 'LANDSLIDE', 'FLOOD'].includes(inc.type))
      need('RESCUE_TEAM', 'search and rescue', [], ['ROPE']);
    if (inc.type === 'BUILDING_COLLAPSE')
      need('RESCUE_TEAM', 'collapse search and rescue', ['COLLAPSE_SAR'], ['HYDRAULIC_CUTTER']);
    if (inc.type === 'FIRE') need('FIRE_VEHICLE', 'active fire', ['FIREFIGHTING'], ['WATER_TANK']);
    if (inc.type === 'MEDICAL_EMERGENCY' || inc.injured > 0 || inc.critical)
      need(
        'AMBULANCE',
        inc.critical ? 'critical medical care' : 'injured people',
        inc.critical ? ['ALS'] : [],
        ['OXYGEN', 'STRETCHER'],
      );
    if (inc.type === 'WATER_SHORTAGE') need('WATER', 'drinking water shortage');
    if (inc.type === 'FOOD_SHORTAGE') need('FOOD', 'food shortage');
    if (inc.type === 'POWER_OUTAGE') need('GENERATOR', 'critical power outage');
    return out;
  }

  recommend(inc: WIncident) {
    return this.needsFor(inc).map((need) => {
      const pool = this.resources
        .filter((r) => r.type === need.type && r.status === 'AVAILABLE')
        .sort(
          (a, b) => haversineM(a.lat, a.lng, inc.lat, inc.lng) - haversineM(b.lat, b.lng, inc.lat, inc.lng),
        )
        .slice(0, 5);
      const candidates = pool
        .map((r) => {
          const straight = haversineM(r.lat, r.lng, inc.lat, inc.lng);
          let etaMin: number;
          let distanceKm: number;
          let route: RouteResult | null = null;
          let travel: string;
          if (r.type === 'BOAT') {
            distanceKm = Math.round((straight * 1.3) / 100) / 10;
            etaMin = Math.max(1, Math.round((distanceKm / 12) * 60));
            travel = 'water estimate (straight line x1.3 at 12 km/h)';
          } else {
            route = this.route(r, inc);
            if (!route.found) return null;
            etaMin = route.etaMin;
            distanceKm = Math.round(route.distanceM / 100) / 10;
            travel = route.viaSummary;
          }
          const matched = need.skills.filter((s) => r.skills.includes(s));
          const skill = need.skills.length ? matched.length / need.skills.length : 1;
          const equip = need.equipment.length
            ? need.equipment.filter((e) => r.equipment.includes(e)).length / need.equipment.length
            : 1;
          const risk = route?.maxRisk ?? 0;
          const score =
            Math.round((100 - etaMin * 3 - (1 - skill) * 30 - (1 - equip) * 10 - risk * 10) * 10) / 10;
          return {
            resource: r,
            etaMin,
            distanceKm,
            straightKm: Math.round(straight / 100) / 10,
            route,
            routable: route !== null,
            travel,
            skillsMatched: matched,
            skillsMissing: need.skills.filter((s) => !r.skills.includes(s)),
            avoided: (route?.avoided ?? []).filter((a) => a.verdict === 'BLOCKED').map((a) => a.name),
            score,
          };
        })
        .filter((c): c is NonNullable<typeof c> => c !== null)
        .sort((a, b) => b.score - a.score);
      return { ...need, candidates: candidates.slice(0, 3) };
    });
  }

  assign(incidentId: string, resourceId: string, actor = 'Demo Operator'): WAssignment | null {
    const inc = this.incidents.get(incidentId);
    const res = this.resources.find((r) => r.id === resourceId);
    if (!inc || !res || res.status !== 'AVAILABLE') return null;
    const route = res.type === 'BOAT' ? null : this.route(res, inc);
    const a: WAssignment = {
      id: `ASG-${++this.seq}`,
      incidentId,
      resourceId,
      status: 'ASSIGNED',
      etaMin:
        route?.etaMin ??
        Math.max(1, Math.round(((haversineM(res.lat, res.lng, inc.lat, inc.lng) * 1.3) / 1000 / 12) * 60)),
      distanceKm: route
        ? Math.round(route.distanceM / 100) / 10
        : Math.round((haversineM(res.lat, res.lng, inc.lat, inc.lng) * 1.3) / 100) / 10,
      assignedAt: this.clock,
      route,
    };
    this.assignments.push(a);
    res.status = 'ASSIGNED';
    inc.acknowledgedAt ??= this.clock;
    inc.priorityConfirmed = true;
    if (inc.status === 'NEW' || inc.status === 'TRIAGED') inc.status = 'ASSIGNED';
    this.event(incidentId, 'RESOURCE_ASSIGNED', actor, this.clock, { resource: res.name, etaMin: a.etaMin });
    this.audit.push({ at: this.clock, actor, action: `assigned ${res.name} to ${incidentId}` });
    return a;
  }

  setAssignmentStatus(asgId: string, status: WAssignment['status'], actor: string): void {
    const a = this.assignments.find((x) => x.id === asgId);
    if (!a) return;
    const rank = { ASSIGNED: 1, ACCEPTED: 2, EN_ROUTE: 3, ON_SCENE: 4, RESOLVED: 5 };
    const inc = this.incidents.get(a.incidentId)!;
    if (rank[status] <= rank[a.status]) {
      this.event(a.incidentId, 'STALE_UPDATE_IGNORED', actor, this.clock, {
        requested: status,
        current: a.status,
      });
      return;
    }
    a.status = status;
    const res = this.resources.find((r) => r.id === a.resourceId)!;
    const evt = {
      ACCEPTED: 'RESPONDER_ACCEPTED',
      EN_ROUTE: 'RESPONDER_EN_ROUTE',
      ON_SCENE: 'RESPONDER_ON_SCENE',
      RESOLVED: 'RESOLVED',
      ASSIGNED: 'RESOURCE_ASSIGNED',
    }[status];
    this.event(a.incidentId, evt, actor, this.clock, { resource: res.name });
    if (status === 'ON_SCENE') {
      res.lat = inc.lat;
      res.lng = inc.lng;
    }
    res.status =
      status === 'RESOLVED'
        ? 'AVAILABLE'
        : status === 'ACCEPTED'
          ? 'ASSIGNED'
          : (status as WResource['status']);
    if (status === 'RESOLVED') {
      inc.status = 'RESOLVED';
      inc.resolvedAt = this.clock;
      for (const other of this.assignments.filter(
        (x) => x.incidentId === inc.id && x.status !== 'RESOLVED',
      )) {
        other.status = 'RESOLVED';
        const r2 = this.resources.find((r) => r.id === other.resourceId);
        if (r2) r2.status = 'AVAILABLE';
      }
    } else {
      const active = this.assignments.filter((x) => x.incidentId === inc.id && x.status !== 'RESOLVED');
      const top = Math.max(...active.map((x) => rank[x.status]));
      inc.status = top >= 4 ? 'ON_SCENE' : top >= 3 ? 'EN_ROUTE' : 'ASSIGNED';
    }
    this.audit.push({ at: this.clock, actor, action: `${res.name} ${status} (${inc.id})` });
  }

  // ---------------------------------------------------------------- field network + virtual mesh
  setNetwork(state: FieldNetwork, gateway?: boolean): void {
    if (this.network !== 'ONLINE' && state === 'ONLINE' && this.offlineSince !== null) {
      this.offlineMs += this.clock - this.offlineSince;
      this.offlineSince = null;
    }
    if (this.network === 'ONLINE' && state !== 'ONLINE') this.offlineSince = this.clock;
    this.network = state;
    this.gatewayAvailable = gateway ?? state === 'ONLINE';
    this.networkChangedAt = this.clock;
    this.audit.push({
      at: this.clock,
      actor: 'Demo Operator',
      action: `field network -> ${state}${this.gatewayAvailable ? '' : ' (gateway down)'}`,
    });
  }

  hasInternet(d: { id: string; gateway: boolean }): boolean {
    if (this.network === 'ONLINE') return true;
    if (this.network === 'DEGRADED') return ((this.tick * 7 + d.id.length * 13) % 10) / 10 < 0.4;
    return d.gateway && this.gatewayAvailable;
  }

  peersOf(id: string): string[] {
    const me = this.devices.find((d) => d.id === id);
    if (!me) return [];
    return this.devices
      .filter((d) => d.id !== id && haversineM(me.lat, me.lng, d.lat, d.lng) <= this.radioRangeM)
      .map((d) => d.id);
  }

  private serverPush(packets: MessagePacket[], uploader: string): PushResult[] {
    return packets.map((p) => {
      const ackedAt = new Date(this.clock).toISOString();
      const v = validatePacket(p, null);
      if (!v.ok) return { packetId: p.id, status: 'REJECTED', reason: v.code, ackedAt };
      const seen = this.serverSeen.get(p.id);
      const summary = this.packets.get(p.id);
      if (seen) {
        seen.count++;
        if (summary) summary.duplicatesAtServer++;
        this.trace.push({
          kind: 'DUPLICATE_AT_SERVER',
          packetId: p.id,
          at: this.clock,
          tick: this.tick,
          from: uploader,
        });
        return { packetId: p.id, status: 'DUPLICATE', incidentId: seen.incidentId, ackedAt };
      }
      const pl = p.payload as Record<string, unknown>;
      const isSos = p.type === 'SOS';
      const type = (isSos ? SOS_TYPE[String(pl.emergencyType)] : (pl.type as IncidentType)) ?? 'OTHER';
      const res = this.ingest({
        type,
        lat: p.latitude ?? 0,
        lng: p.longitude ?? 0,
        description: String(pl.description ?? ''),
        source: 'CITIZEN',
        people: (pl.people as number) ?? null,
        injured: (pl.injured as number) ?? null,
        critical: !!pl.critical,
        roadClaim: (pl.roadStatus as WReport['roadClaim']) ?? null,
        reporterLabel: String(pl.reporterLabel ?? 'Citizen'),
        reportedAt: Date.parse(p.createdAt),
        via: p.hopCount > 0 ? 'SIMULATED_MESH' : 'INTERNET',
        isSos,
        deviceId: p.sourceDeviceId,
        packetId: p.id,
        hopCount: p.hopCount,
        relayPath: p.relayPath,
      });
      this.serverSeen.set(p.id, { incidentId: res.incidentId, count: 1 });
      if (summary) {
        summary.status = 'DELIVERED';
        summary.deliveredAt = this.clock;
        summary.uploadedBy = uploader;
        summary.incidentId = res.incidentId;
        summary.hops = p.hopCount;
        summary.ttlAtUpload = p.ttl;
        summary.path = p.relayPath.map((h) => h.deviceId);
      }
      this.trace.push({
        kind: 'UPLOAD',
        packetId: p.id,
        at: this.clock,
        tick: this.tick,
        from: uploader,
        hop: p.hopCount,
        ttl: p.ttl,
        incidentId: res.incidentId,
      });
      const inc = this.incidents.get(res.incidentId);
      if (inc)
        this.trace.push({
          kind: 'TRIAGED',
          packetId: p.id,
          at: this.clock,
          tick: this.tick,
          incidentId: inc.id,
          detail: `${inc.priority} (score ${inc.priorityScore})${res.merged ? `, merged into ${inc.id}` : ''}`,
        });
      return { packetId: p.id, status: 'ACCEPTED', incidentId: res.incidentId, ackedAt };
    });
  }

  async createOnDevice(
    deviceId: string,
    type: 'SOS' | 'INCIDENT_REPORT',
    payload: Record<string, unknown>,
    lat: number,
    lng: number,
    label: string,
  ) {
    const d = this.devices.find((x) => x.id === deviceId);
    if (!d) throw new Error(`unknown device ${deviceId}`);
    const item = await d.engine.createLocal({
      type,
      payload,
      latitude: lat,
      longitude: lng,
      priority: type === 'SOS' || payload.type === 'PERSON_TRAPPED' ? 'P1' : 'P3',
    });
    this.packets.set(item.id, {
      id: item.id,
      type,
      label,
      origin: deviceId,
      createdAt: this.clock,
      status: 'STORED LOCALLY',
      path: [deviceId],
      hops: 0,
      ttlAtUpload: null,
      uploadedBy: null,
      deliveredAt: null,
      incidentId: null,
      duplicatesAtServer: 0,
      originAcked: false,
    });
    this.trace.push({
      kind: 'CREATE',
      packetId: item.id,
      at: this.clock,
      tick: this.tick,
      from: deviceId,
      ttl: item.packet.ttl,
    });
    return item;
  }

  /**
   * One radio round: every phone flushes (uplink, then forward to peers), then this round's
   * transmissions are received. A packet therefore moves exactly one hop per round.
   */
  async radioTick(): Promise<void> {
    this.tick++;
    this.clock += 40_000;
    for (const d of this.devices) await d.engine.flush();
    const deliveries = this.inflight;
    this.inflight = [];
    for (const m of deliveries) {
      const dev = this.devices.find((d) => d.id === m.to);
      if (!dev) continue;
      const out = await dev.engine.receive(m.data, m.from, 'SIMULATED_MESH');
      const pkt = JSON.parse(m.data) as MessagePacket;
      if (out.outcome === 'ACCEPTED') {
        this.trace.push({
          kind: 'HOP',
          packetId: pkt.id,
          at: this.clock,
          tick: this.tick,
          from: m.from,
          to: m.to,
          hop: pkt.hopCount + 1,
          ttl: pkt.ttl - 1,
        });
        const s = this.packets.get(pkt.id);
        if (s) {
          if (s.status === 'STORED LOCALLY') s.status = 'RELAYING';
          if (!s.path.includes(m.to)) s.path.push(m.to);
          s.hops = Math.max(s.hops, pkt.hopCount + 1);
        }
      } else if (out.outcome === 'DUPLICATE' && pkt.type !== 'ACK') {
        this.trace.push({
          kind: 'DUPLICATE_DROPPED',
          packetId: pkt.id,
          at: this.clock,
          tick: this.tick,
          from: m.from,
          to: m.to,
        });
      }
    }
    // origin learns about delivery (direct upload or ACK relayed back)
    for (const s of this.packets.values()) {
      if (!s.originAcked) {
        const origin = this.devices.find((d) => d.id === s.origin);
        const item = origin ? await origin.store.get(s.id) : null;
        if (item && (item.status === 'DELIVERED' || item.status === 'ACKNOWLEDGED')) {
          s.originAcked = true;
          this.trace.push({
            kind: 'ACK_AT_ORIGIN',
            packetId: s.id,
            at: this.clock,
            tick: this.tick,
            to: s.origin,
            detail: item.deliveredVia === 'RELAY' ? 'ACK relayed back through the mesh' : 'direct upload',
          });
        }
      }
      // Operator acknowledgement (confirm / dispatch) reaches the phone once it knows about delivery.
      const inc = s.incidentId ? this.incidents.get(s.incidentId) : undefined;
      if (s.originAcked && inc?.acknowledgedAt) s.status = 'ACKNOWLEDGED';
    }
  }

  async deviceStats(id: string) {
    const d = this.devices.find((x) => x.id === id);
    return d ? d.engine.stats() : null;
  }

  // ---------------------------------------------------------------- storyline
  storyline() {
    return scenario.simulation.storyline;
  }

  async advance(): Promise<string> {
    const steps = scenario.simulation.storyline;
    if (this.step >= steps.length) {
      await this.radioTick();
      return 'Storyline complete - radio round';
    }
    const s = steps[this.step]! as (typeof steps)[number] & {
      device?: string;
      report?: {
        type: string;
        text: string;
        lat: number;
        lng: number;
        people?: number;
        injured?: number;
        critical?: boolean;
        roadStatus?: string;
      };
      network?: FieldNetwork;
      gateway?: boolean;
    };
    this.step++;
    this.clock += 60_000;
    const dev = s.device ? this.devices.find((d) => d.id === s.device) : undefined;
    switch (s.action) {
      case 'ISSUE_ALERT': {
        const tpl = scenario.floodWarningTemplate;
        this.alerts.unshift({
          id: tpl.id,
          title: tpl.title,
          description: tpl.description,
          severity: tpl.severity,
          urgency: tpl.urgency,
          certainty: tpl.certainty,
          status: 'ACTIVE',
          areaDesc: tpl.areaDesc,
          polygon: [tpl.polygon],
          instructions: tpl.instructions,
          avoidRoads: tpl.avoidRoads,
          effectiveAt: this.clock,
          expiresAt: this.clock + tpl.expiresInMin * MIN,
          source: tpl.source,
        });
        this.audit.push({ at: this.clock, actor: 'Demo Operator', action: `issued alert "${tpl.title}"` });
        break;
      }
      case 'DELIVER_ALERT':
        this.alertsDelivered += this.devices.filter((d) =>
          pointInGeometry(d.lat, d.lng, [scenario.floodWarningTemplate.polygon]),
        ).length;
        break;
      case 'REPORT':
      case 'SOS': {
        const r = s.report!;
        const payload =
          s.action === 'SOS'
            ? {
                emergencyType: 'TRAPPED',
                people: r.people,
                injured: r.injured,
                critical: r.critical,
                description: r.text,
                reporterLabel: dev!.label,
              }
            : {
                type: r.type,
                description: r.text,
                people: r.people,
                roadStatus: r.roadStatus,
                reporterLabel: dev!.label,
              };
        await this.createOnDevice(
          s.device!,
          s.action === 'SOS' ? 'SOS' : 'INCIDENT_REPORT',
          payload,
          r.lat,
          r.lng,
          s.label,
        );
        if (s.action === 'REPORT' && dev && this.hasInternet(dev)) await dev.engine.flush();
        break;
      }
      case 'NETWORK':
        this.setNetwork(s.network!, s.gateway);
        break;
      case 'RELAY_TICK':
        for (let i = 0; i < ((s as { count?: number }).count ?? 1); i++) await this.radioTick();
        break;
    }
    return s.label;
  }

  async runTo(step: number): Promise<void> {
    while (this.step < step) await this.advance();
  }

  // ---------------------------------------------------------------- metrics
  async metrics() {
    const open = [...this.incidents.values()].filter((i) => i.status !== 'RESOLVED');
    let queued = 0;
    let carrying = 0;
    for (const d of this.devices) {
      const s = await d.engine.stats();
      queued += s.queued + s.relaying;
      carrying += s.carryingForOthers;
    }
    const delivered = [...this.packets.values()].filter(
      (p) => p.status === 'DELIVERED' || p.status === 'ACKNOWLEDGED',
    );
    const relayed = delivered.filter((p) => p.hops > 0);
    const assignTimes = [...this.incidents.values()]
      .map((i) => {
        const first = this.assignments
          .filter((a) => a.incidentId === i.id)
          .sort((a, b) => a.assignedAt - b.assignedAt)[0];
        return first && first.assignedAt >= i.createdAt ? (first.assignedAt - i.createdAt) / MIN : null;
      })
      .filter((x): x is number => x !== null);
    const cap = this.shelters.reduce((s, x) => s + x.capacity, 0);
    const occ = this.shelters.reduce((s, x) => s + x.occupancy, 0);
    return {
      openIncidents: open.length,
      p1: open.filter((i) => i.priority === 'P1').length,
      p2: open.filter((i) => i.priority === 'P2').length,
      p3: open.filter((i) => i.priority === 'P3').length,
      unverified: open.filter((i) => i.verification === 'UNVERIFIED').length,
      disputed: open.filter((i) => i.verification === 'DISPUTED').length,
      respondersAvailable: this.resources.filter(
        (r) =>
          ['RESCUE_TEAM', 'BOAT', 'AMBULANCE', 'FIRE_VEHICLE'].includes(r.type) && r.status === 'AVAILABLE',
      ).length,
      ambulancesAvailable: this.resources.filter((r) => r.type === 'AMBULANCE' && r.status === 'AVAILABLE')
        .length,
      sheltersOpen: this.shelters.filter((s) => s.occupancy < s.capacity && !s.hazardName).length,
      shelterOccupancyPct: Math.round((occ * 100) / cap),
      queued,
      carrying,
      delivered: delivered.length,
      relayed: relayed.length,
      avgHops: relayed.length
        ? Math.round((relayed.reduce((s, p) => s + p.hops, 0) / relayed.length) * 10) / 10
        : 0,
      duplicatesAtServer: [...this.packets.values()].reduce((s, p) => s + p.duplicatesAtServer, 0),
      reportsMerged: this.reports.filter((r) => r.clusterScore > 0).length,
      dispatched: this.assignments.length,
      avgAssignMin: assignTimes.length
        ? Math.round((assignTimes.reduce((a, b) => a + b, 0) / assignTimes.length) * 10) / 10
        : null,
      offlineMin: Math.round(
        (this.offlineMs + (this.offlineSince !== null ? this.clock - this.offlineSince : 0)) / MIN,
      ),
    };
  }
}
