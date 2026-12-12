/**
 * Live data source: the command centre backed by the Disaster OS API.
 *
 * It exposes the same view as the local DemoWorld, so every screen works unchanged, but the
 * data comes from the server and every action goes through the API (which enforces login,
 * roles and the audit log). Map drawing reuses the bundled road graph with the server's
 * live closures, so routes still render if the routing API is unreachable.
 */
import { HazardModel, RoadGraph, planRoute, type AlertSeverity, type ClosureInput, type HazardInput, type IncidentType, type RouteResult, type TriageFactor } from '@disaster-os/shared';
import { roadGraphData } from '@disaster-os/shared/data';
import type {
  FieldNetwork,
  PacketSummary,
  Priority,
  TraceEvent,
  WAlert,
  WAssignment,
  WClosure,
  WEvent,
  WHazard,
  WIncident,
  WReport,
  WResource,
  WShelter,
} from '../demo/world';
import { api } from './api';
import type { DeviceView, Hospital, Metrics, NeedRecommendation, StoryStep, WorldView } from './types';

// ---------------------------------------------------------------- server shapes (subset we use)
type Claims = Partial<Record<'BLOCKED' | 'OPEN', number>>;
interface ApiAssignment {
  id: string;
  incidentId: string;
  resourceId: string;
  status: WAssignment['status'];
  etaMin: number | null;
  distanceKm: number | null;
  assignedAt: string;
  route: RouteResult | null;
}
interface ApiIncident {
  id: string;
  type: IncidentType;
  title: string;
  lat: number;
  lng: number;
  area: string | null;
  priority: Priority;
  suggestedPriority: Priority;
  priorityConfirmed: boolean;
  priorityScore: number;
  priorityFactors: TriageFactor[];
  status: WIncident['status'];
  verificationStatus: WIncident['verification'];
  confidence: number;
  reportCount: number;
  responderConfirmations: number;
  peopleAffected: number | null;
  injured: number | null;
  criticalMedical: boolean;
  trapped: boolean;
  vulnerable: boolean;
  isolated: boolean;
  isSos: boolean;
  inHazardZone: string | null;
  hazardSeverity: AlertSeverity | null;
  conflict: { claims: Claims; recommendation: string | null; lastResponderVerificationAt: string | null } | null;
  roadClosureId: string | null;
  stale?: boolean;
  createdAt: string;
  lastReportAt: string;
  lastVerifiedAt: string | null;
  acknowledgedAt: string | null;
  resolvedAt: string | null;
  assignments?: ApiAssignment[];
}
interface ApiResource {
  id: string;
  name: string;
  type: string;
  status: WResource['status'];
  lat: number;
  lng: number;
  base: string | null;
  skills: string[] | null;
  equipment: string[] | null;
  quantity: number | null;
  unit: string | null;
  crew: number | null;
  note: string | null;
  responderId: string | null;
}
interface ApiResponder {
  id: string;
  callsign: string;
  humanOperated: boolean;
}
interface ApiShelter {
  id: string;
  name: string;
  lat: number;
  lng: number;
  capacity: number;
  currentOccupancy: number;
  waterLevel: string;
  foodLevel: string;
  medicalKitLevel: string;
  accessibility: boolean;
  medicalSupport: boolean;
  inHazardZone: string | null;
}
interface ApiClosure {
  id: string;
  roadName: string;
  lat: number;
  lng: number;
  radiusM: number;
  status: WClosure['status'];
  reason: string;
  source: string;
  reportedAt: string;
  verifiedAt: string | null;
  incidentId: string | null;
  edgeIds: number[] | null;
}
interface ApiAlert {
  id: string;
  title: string;
  description: string;
  severity: string;
  urgency: string;
  certainty: string;
  status?: string;
  areaDesc: string;
  polygon: number[][][];
  instructions: string;
  avoidRoads: string[] | null;
  effectiveAt: string;
  expiresAt: string;
  source: string;
}
interface ApiHazard {
  id: string;
  name: string;
  severity: AlertSeverity;
  description: string;
  geometry: GeoJSON.Geometry;
}
interface ApiFacility {
  id: string;
  kind: string;
  name: string;
  lat: number;
  lng: number;
  bedsAvailable: number | null;
  trauma: boolean | null;
}
interface ApiSimPacket {
  id: string;
  type: string;
  label: string;
  origin: string;
  status: PacketSummary['status'];
  path: string[];
  maxHops: number;
  createdAt: string;
  incidentId: string | null;
  deliveredAt: string | null;
  deliveredBy: string | null;
  deliveredHops: number | null;
  deliveredPath: string[] | null;
  duplicatesAtServer: number;
  originAcked: boolean;
}
interface ApiSimEvent {
  at: string;
  kind: string;
  tick: number;
  packetId?: string;
  device?: string;
  source?: string;
  hop?: number;
  hops?: number;
  ttl?: number;
  incidentId?: string;
}
interface ApiSim {
  network: { state: FieldNetwork; gatewayAvailable: boolean };
  step: number;
  storyline: StoryStep[];
  devices: (DeviceView & { internet: boolean; peers: string[]; carrying: number })[];
  packets: ApiSimPacket[];
  events: ApiSimEvent[];
}
interface ApiMetrics {
  incidents: { open: number; p1: number; p2: number; p3: number; unverified: number; disputed: number };
  messages: { received: number; relayed: number; averageRelayHops: number; duplicatePacketsDropped: number; reportsMerged: number; queuedInField: number };
  resources: { respondersAvailable: number; ambulancesAvailable: number };
  response: { dispatched: number; averageAssignmentMin: number | null };
  shelters: { open: number; occupancyPct: number };
  network: { offlineSeconds: number };
}
interface ApiReport {
  id: string;
  incidentId: string;
  type: IncidentType;
  isSos: boolean;
  source: WReport['source'];
  description: string | null;
  lat: number;
  lng: number;
  peopleAffected: number | null;
  injured: number | null;
  criticalMedical: boolean;
  trapped: boolean;
  vulnerable: boolean;
  roadClaim: WReport['roadClaim'];
  reporterLabel: string | null;
  deviceId: string | null;
  packetId: string | null;
  via: WReport['via'];
  hopCount: number;
  relayPath: WReport['relayPath'];
  reportedAt: string;
  receivedAt: string;
  extraction: { engine?: string; isolated?: boolean } | null;
  clusterScore: number | null;
}
interface ApiEvent {
  type: string;
  actorLabel: string | null;
  occurredAt: string;
  data: Record<string, unknown>;
}
interface ApiCandidate {
  resource: ApiResource;
  eligible: boolean;
  score: number;
  etaMin: number;
  distanceKm: number;
  travelMode: string;
  travelNote: string;
  avoidedRoads: string[];
  skillsMatched: string[];
  skillsMissing: string[];
}
interface ApiRecommendations {
  needs: { type: string; reason: string; candidates: ApiCandidate[] }[];
}

const ms = (s: string | null | undefined): number | null => (s ? Date.parse(s) : null);
const EMPTY_METRICS: Metrics = {
  openIncidents: 0,
  p1: 0,
  p2: 0,
  p3: 0,
  unverified: 0,
  disputed: 0,
  respondersAvailable: 0,
  ambulancesAvailable: 0,
  sheltersOpen: 0,
  shelterOccupancyPct: 0,
  queued: 0,
  carrying: 0,
  delivered: 0,
  relayed: 0,
  avgHops: 0,
  duplicatesAtServer: 0,
  reportsMerged: 0,
  dispatched: 0,
  avgAssignMin: null,
  offlineMin: 0,
};

export class LiveWorld implements WorldView {
  readonly mode = 'live' as const;
  readonly graph = RoadGraph.fromData(roadGraphData);
  network: FieldNetwork = 'ONLINE';
  gatewayAvailable = true;
  step = 0;
  incidents = new Map<string, WIncident>();
  assignments: WAssignment[] = [];
  resources: WResource[] = [];
  shelters: WShelter[] = [];
  closures: WClosure[] = [];
  hazards: WHazard[] = [];
  alerts: WAlert[] = [];
  hospitals: Hospital[] = [];
  devices: DeviceView[] = [];
  packets = new Map<string, PacketSummary>();
  trace: TraceEvent[] = [];

  private story: StoryStep[] = [];
  private peers = new Map<string, string[]>();
  private online = new Map<string, boolean>();
  private details = new Map<string, { reports: WReport[]; timeline: WEvent[] }>();
  private recs = new Map<string, NeedRecommendation[]>();
  private metricsCache: Metrics = EMPTY_METRICS;
  private clockOffset = 0;
  private modelCache: { key: string; model: HazardModel } | null = null;

  now(): number {
    return Date.now() + this.clockOffset;
  }
  peersOf(id: string): string[] {
    return this.peers.get(id) ?? [];
  }
  hasInternet(d: { id: string }): boolean {
    return this.online.get(d.id) ?? false;
  }
  timeline(incidentId: string): WEvent[] {
    return this.details.get(incidentId)?.timeline ?? [];
  }
  reportsOf(incidentId: string): WReport[] {
    return this.details.get(incidentId)?.reports ?? [];
  }
  recommend(inc: WIncident): NeedRecommendation[] {
    return this.recs.get(inc.id) ?? [];
  }
  storyline(): StoryStep[] {
    return this.story;
  }
  async metrics(): Promise<Metrics> {
    return this.metricsCache;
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
    const hazards: HazardInput[] = this.hazards.map((h) => ({ id: h.id, name: h.name, severity: h.severity, polygon: h.geometry as never }));
    const key = JSON.stringify([closures.map((c) => [c.id, c.effectiveStatus]), hazards.map((h) => h.id)]);
    if (!this.modelCache || this.modelCache.key !== key) this.modelCache = { key, model: new HazardModel(this.graph, { hazards, closures }) };
    return this.modelCache.model;
  }

  route(from: { lat: number; lng: number }, to: { lat: number; lng: number }, profile: 'responder' | 'evacuation' = 'responder'): RouteResult {
    return planRoute(this.graph, this.model(), { from, to, profile });
  }

  /** Server routing (authoritative), falling back to the same algorithm locally if the API fails. */
  async planRoute(from: { lat: number; lng: number }, to: { lat: number; lng: number }, profile: 'responder' | 'evacuation' = 'responder'): Promise<RouteResult> {
    try {
      return await api<RouteResult>('/routing/route', { method: 'POST', body: { fromLat: from.lat, fromLng: from.lng, toLat: to.lat, toLng: to.lng, profile } });
    } catch {
      const local = this.route(from, to, profile);
      return { ...local, provider: `${local.provider} (offline fallback)` };
    }
  }

  // ---------------------------------------------------------------- loading
  async refresh(): Promise<void> {
    const [list, resources, responders, shelters, closures, alerts, hazards, sim, metrics] = await Promise.all([
      api<{ items: ApiIncident[]; serverTime: string }>('/incidents?status=all&limit=500'),
      api<ApiResource[]>('/resources'),
      api<ApiResponder[]>('/responders'),
      api<ApiShelter[]>('/shelters'),
      api<ApiClosure[]>('/road-closures'),
      api<ApiAlert[]>('/alerts'),
      api<ApiHazard[]>('/hazards'),
      api<ApiSim>('/simulation/state'),
      api<ApiMetrics>('/metrics'),
    ]);
    if (!this.hospitals.length) {
      const facilities = await api<ApiFacility[]>('/facilities');
      this.hospitals = facilities
        .filter((f) => f.kind === 'hospital')
        .map((f) => ({ id: f.id, name: f.name, lat: f.lat, lng: f.lng, beds: f.bedsAvailable ?? 0, trauma: !!f.trauma }));
    }
    this.clockOffset = Date.parse(list.serverTime) - Date.now();

    this.hazards = hazards.map((h) => ({ id: h.id, name: h.name, severity: h.severity, description: h.description, geometry: h.geometry }));
    const hazardName = (id: string | null) => (id ? (this.hazards.find((h) => h.id === id)?.name ?? id) : null);

    this.incidents = new Map(list.items.map((i) => [i.id, this.toIncident(i, hazardName)]));
    this.assignments = list.items.flatMap((i) =>
      (i.assignments ?? []).map((a) => ({
        id: a.id,
        incidentId: a.incidentId,
        resourceId: a.resourceId,
        status: a.status,
        etaMin: a.etaMin,
        distanceKm: a.distanceKm,
        assignedAt: ms(a.assignedAt) ?? 0,
        route: a.route,
      })),
    );
    const crews = new Map(responders.map((r) => [r.id, r]));
    this.resources = resources.map((r) => this.toResource(r, crews));
    this.shelters = shelters.map((s) => ({
      id: s.id,
      name: s.name,
      lat: s.lat,
      lng: s.lng,
      capacity: s.capacity,
      occupancy: s.currentOccupancy,
      water: s.waterLevel,
      food: s.foodLevel,
      medical: s.medicalKitLevel,
      accessible: s.accessibility,
      medicalSupport: s.medicalSupport,
      hazardName: hazardName(s.inHazardZone),
    }));
    this.closures = closures.map((c) => ({
      id: c.id,
      roadName: c.roadName,
      lat: c.lat,
      lng: c.lng,
      radiusM: c.radiusM,
      status: c.status,
      reason: c.reason,
      source: c.source,
      reportedAt: ms(c.reportedAt) ?? 0,
      verifiedAt: ms(c.verifiedAt),
      edgeIds: c.edgeIds ?? [],
      incidentId: c.incidentId,
    }));
    this.alerts = alerts.map((a) => ({
      id: a.id,
      title: a.title,
      description: a.description,
      severity: a.severity,
      urgency: a.urgency,
      certainty: a.certainty,
      status: a.status ?? 'ACTIVE',
      areaDesc: a.areaDesc,
      polygon: a.polygon,
      instructions: a.instructions,
      avoidRoads: a.avoidRoads ?? [],
      effectiveAt: ms(a.effectiveAt) ?? 0,
      expiresAt: ms(a.expiresAt) ?? 0,
      source: a.source,
    }));
    this.applySimulation(sim);
    this.metricsCache = this.toMetrics(metrics, sim);
  }

  /** Reports, timeline and allocation suggestions for one incident (fetched when it is opened). */
  async loadDetail(id: string): Promise<void> {
    const [detail, recs] = await Promise.all([
      api<{ reports: ApiReport[]; timeline: ApiEvent[] }>(`/incidents/${encodeURIComponent(id)}`),
      api<ApiRecommendations>(`/incidents/${encodeURIComponent(id)}/recommendations`),
    ]);
    const known = new Map(this.resources.map((r) => [r.id, r]));
    this.details.set(id, {
      reports: detail.reports
        .map((r) => this.toReport(r))
        .sort((a, b) => a.reportedAt - b.reportedAt),
      timeline: detail.timeline
        .map((e, i) => ({ id: i + 1, incidentId: id, type: e.type, actor: e.actorLabel ?? 'system', at: ms(e.occurredAt) ?? 0, data: e.data }))
        .sort((a, b) => a.at - b.at || a.id - b.id),
    });
    this.recs.set(
      id,
      recs.needs.map((n) => ({
        type: n.type,
        reason: n.reason,
        candidates: n.candidates
          .filter((c) => c.eligible)
          .map((c) => ({
            resource: known.get(c.resource.id) ?? this.toResource(c.resource, new Map()),
            etaMin: c.etaMin,
            distanceKm: c.distanceKm,
            routable: c.travelMode === 'road',
            travel: c.travelNote,
            skillsMatched: c.skillsMatched,
            skillsMissing: c.skillsMissing,
            avoided: c.avoidedRoads,
            score: c.score,
          })),
      })),
    );
  }

  // ---------------------------------------------------------------- actions (all audited server-side)
  async advance(): Promise<string> {
    const r = await api<{ label?: string }>('/simulation/advance', { method: 'POST' });
    return r.label ?? 'Simulation advanced';
  }
  async radioTick(): Promise<void> {
    await api('/simulation/tick', { method: 'POST' });
  }
  async setNetwork(state: FieldNetwork, gatewayAvailable: boolean): Promise<void> {
    await api('/simulation/network', { method: 'POST', body: { state, gatewayAvailable } });
  }
  async confirmPriority(id: string, priority: Priority): Promise<void> {
    await api(`/incidents/${encodeURIComponent(id)}/confirm-priority`, { method: 'POST', body: { priority } });
  }
  async assign(incidentId: string, resourceIds: string[]): Promise<void> {
    await api(`/incidents/${encodeURIComponent(incidentId)}/assign`, { method: 'POST', body: { resourceIds, recommended: true } });
  }
  async setAssignmentStatus(assignmentId: string, status: WAssignment['status']): Promise<void> {
    await api('/responders/status', { method: 'POST', body: { assignmentId, status } });
  }
  async resetDemo(): Promise<void> {
    await api('/demo/reset', { method: 'POST', timeoutMs: 60_000 });
  }

  // ---------------------------------------------------------------- mapping
  private toIncident(i: ApiIncident, hazardName: (id: string | null) => string | null): WIncident {
    return {
      id: i.id,
      type: i.type,
      title: i.title,
      lat: i.lat,
      lng: i.lng,
      area: i.area ?? 'Unknown area',
      priority: i.priority,
      suggestedPriority: i.suggestedPriority,
      priorityConfirmed: i.priorityConfirmed,
      priorityScore: i.priorityScore,
      priorityFactors: i.priorityFactors ?? [],
      status: i.status,
      verification: i.verificationStatus,
      confidence: i.confidence,
      reportCount: i.reportCount,
      responderConfirmations: i.responderConfirmations,
      people: i.peopleAffected ?? 0,
      injured: i.injured ?? 0,
      critical: i.criticalMedical,
      trapped: i.trapped,
      vulnerable: i.vulnerable,
      isolated: i.isolated,
      isSos: i.isSos,
      hazardId: i.inHazardZone,
      hazardName: hazardName(i.inHazardZone),
      hazardSeverity: i.hazardSeverity,
      claims: i.conflict?.claims ?? {},
      lastResponderVerificationAt: ms(i.conflict?.lastResponderVerificationAt),
      recommendation: i.conflict?.recommendation ?? null,
      createdAt: ms(i.createdAt) ?? 0,
      lastReportAt: ms(i.lastReportAt) ?? 0,
      lastVerifiedAt: ms(i.lastVerifiedAt),
      acknowledgedAt: ms(i.acknowledgedAt),
      resolvedAt: ms(i.resolvedAt),
      closureId: i.roadClosureId,
      stale: i.stale,
    };
  }

  private toResource(r: ApiResource, crews: Map<string, ApiResponder>): WResource {
    const crew = r.responderId ? crews.get(r.responderId) : undefined;
    return {
      id: r.id,
      name: r.name,
      type: r.type,
      status: r.status,
      lat: r.lat,
      lng: r.lng,
      base: r.base ?? '',
      skills: r.skills ?? [],
      equipment: r.equipment ?? [],
      quantity: r.quantity ?? undefined,
      unit: r.unit ?? undefined,
      crew: r.crew ?? undefined,
      note: r.note ?? undefined,
      responder: crew?.callsign ?? null,
      humanOperated: crew?.humanOperated ?? false,
    };
  }

  private toReport(r: ApiReport): WReport {
    return {
      id: r.id,
      incidentId: r.incidentId,
      type: r.type,
      isSos: r.isSos,
      source: r.source,
      description: r.description ?? '',
      lat: r.lat,
      lng: r.lng,
      people: r.peopleAffected ?? 0,
      injured: r.injured ?? 0,
      critical: r.criticalMedical,
      trapped: r.trapped,
      vulnerable: r.vulnerable,
      isolated: !!r.extraction?.isolated,
      roadClaim: r.roadClaim,
      reporterLabel: r.reporterLabel ?? r.source,
      deviceId: r.deviceId,
      packetId: r.packetId,
      via: r.via,
      hopCount: r.hopCount,
      relayPath: r.relayPath ?? [],
      reportedAt: ms(r.reportedAt) ?? 0,
      receivedAt: ms(r.receivedAt) ?? 0,
      engine: r.extraction?.engine ?? 'server',
      clusterScore: r.clusterScore ?? 0,
    };
  }

  private applySimulation(sim: ApiSim): void {
    this.network = sim.network.state;
    this.gatewayAvailable = sim.network.gatewayAvailable;
    this.step = sim.step;
    this.story = sim.storyline.map((s) => ({ step: s.step, action: s.action, label: s.label }));
    this.devices = sim.devices.map((d) => ({ id: d.id, label: d.label, lat: d.lat, lng: d.lng, gateway: d.gateway }));
    this.peers = new Map(sim.devices.map((d) => [d.id, d.peers ?? []]));
    this.online = new Map(sim.devices.map((d) => [d.id, !!d.internet]));

    const trace: TraceEvent[] = [];
    for (const e of sim.events) {
      if (!e.packetId) continue;
      const base = { packetId: e.packetId, at: ms(e.at) ?? 0, tick: e.tick };
      switch (e.kind) {
        case 'CREATE':
          trace.push({ ...base, kind: 'CREATE', from: e.device });
          break;
        case 'HOP':
          trace.push({ ...base, kind: 'HOP', from: e.source, to: e.device, hop: e.hop, ttl: e.ttl });
          break;
        case 'DUPLICATE_DROPPED':
          trace.push({ ...base, kind: 'DUPLICATE_DROPPED', from: e.source, to: e.device });
          break;
        case 'UPLOAD': {
          trace.push({ ...base, kind: 'UPLOAD', from: e.device, hop: e.hops, incidentId: e.incidentId ?? null });
          const inc = e.incidentId ? this.incidents.get(e.incidentId) : undefined;
          if (inc) trace.push({ ...base, kind: 'TRIAGED', incidentId: inc.id, detail: `${inc.priority} (score ${inc.priorityScore})` });
          break;
        }
        case 'DUPLICATE_AT_SERVER':
          trace.push({ ...base, kind: 'DUPLICATE_AT_SERVER', from: e.device });
          break;
        case 'ACK_AT_ORIGIN':
          trace.push({ ...base, kind: 'ACK_AT_ORIGIN', to: e.device, detail: e.source ? 'ACK relayed back through the mesh' : 'direct upload' });
          break;
      }
    }
    this.trace = trace;
    this.packets = new Map(
      sim.packets.map((p) => {
        const path = p.deliveredPath ?? p.path;
        const lastHop = trace.filter((t) => t.packetId === p.id && t.kind === 'HOP' && t.to && path.includes(t.to)).sort((a, b) => (b.hop ?? 0) - (a.hop ?? 0))[0];
        return [
          p.id,
          {
            id: p.id,
            type: p.type,
            label: p.label,
            origin: p.origin,
            createdAt: ms(p.createdAt) ?? 0,
            status: p.status,
            path,
            hops: p.deliveredHops ?? p.maxHops,
            ttlAtUpload: p.deliveredBy && lastHop ? (lastHop.ttl ?? null) : null,
            uploadedBy: p.deliveredBy,
            deliveredAt: ms(p.deliveredAt),
            incidentId: p.incidentId,
            duplicatesAtServer: p.duplicatesAtServer,
            originAcked: p.originAcked,
          } satisfies PacketSummary,
        ];
      }),
    );
  }

  private toMetrics(m: ApiMetrics, sim: ApiSim): Metrics {
    return {
      openIncidents: m.incidents.open,
      p1: m.incidents.p1,
      p2: m.incidents.p2,
      p3: m.incidents.p3,
      unverified: m.incidents.unverified,
      disputed: m.incidents.disputed,
      respondersAvailable: m.resources.respondersAvailable,
      ambulancesAvailable: m.resources.ambulancesAvailable,
      sheltersOpen: m.shelters.open,
      shelterOccupancyPct: m.shelters.occupancyPct,
      queued: m.messages.queuedInField,
      carrying: sim.devices.reduce((n, d) => n + (d.carrying ?? 0), 0),
      delivered: m.messages.received,
      relayed: m.messages.relayed,
      avgHops: m.messages.averageRelayHops,
      duplicatesAtServer: m.messages.duplicatePacketsDropped,
      reportsMerged: m.messages.reportsMerged,
      dispatched: m.response.dispatched,
      avgAssignMin: m.response.averageAssignmentMin,
      offlineMin: Math.round(m.network.offlineSeconds / 60),
    };
  }
}
