// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { api, login } from './api';
import { LiveWorld } from './live';

const T0 = '2026-10-01T09:00:00Z';
const at = (s: number) => new Date(Date.parse(T0) + s * 1000).toISOString();

const incident = (over: Record<string, unknown>) => ({
  id: 'INC-0001',
  type: 'PERSON_TRAPPED',
  title: 'SOS: People trapped - Daria',
  lat: 30.699,
  lng: 76.8148,
  area: 'Daria',
  priority: 'P1',
  suggestedPriority: 'P1',
  priorityConfirmed: false,
  priorityScore: 172,
  priorityFactors: [{ code: 'TRAPPED', label: 'people trapped', points: 40 }],
  status: 'NEW',
  verificationStatus: 'CORROBORATED',
  confidence: 0.47,
  reportCount: 2,
  responderConfirmations: 0,
  peopleAffected: 4,
  injured: 1,
  criticalMedical: true,
  trapped: true,
  vulnerable: false,
  isolated: false,
  isSos: true,
  inHazardZone: 'HZ-SUKHNA',
  hazardSeverity: 'SEVERE',
  conflict: null,
  roadClosureId: null,
  stale: false,
  createdAt: at(0),
  lastReportAt: at(60),
  lastVerifiedAt: null,
  acknowledgedAt: null,
  resolvedAt: null,
  assignments: [],
  ...over,
});

const FIXTURES: Record<string, unknown> = {
  '/incidents?status=all&limit=500': {
    serverTime: at(600),
    items: [
      incident({}),
      incident({
        id: 'INC-0002',
        type: 'FLOODED_ROAD',
        title: 'Purv Marg bridge',
        isSos: false,
        priority: 'P2',
        verificationStatus: 'DISPUTED',
        conflict: { claims: { BLOCKED: 7, OPEN: 2 }, recommendation: 'TREAT AS BLOCKED UNTIL VERIFIED', lastResponderVerificationAt: null },
        assignments: [{ id: 'ASG-1', incidentId: 'INC-0002', resourceId: 'AMB-04', status: 'EN_ROUTE', etaMin: 9, distanceKm: 3.1, assignedAt: at(120), route: null }],
      }),
    ],
  },
  '/resources': [
    { id: 'AMB-04', name: 'Ambulance 04', type: 'AMBULANCE', status: 'EN_ROUTE', lat: 30.7, lng: 76.8, base: 'GMCH', skills: ['ALS'], equipment: [], quantity: null, unit: null, crew: 2, note: null, responderId: 'RSP-AMB04' },
    { id: 'BOAT-02', name: 'Boat 02', type: 'BOAT', status: 'AVAILABLE', lat: 30.71, lng: 76.81, base: 'Lake', skills: ['FLOOD_CERTIFIED'], equipment: [], quantity: null, unit: null, crew: 4, note: null, responderId: null },
  ],
  '/responders': [{ id: 'RSP-AMB04', callsign: 'Ambulance 04 crew', humanOperated: false }],
  '/shelters': [
    { id: 'SH-01', name: 'Community Centre', lat: 30.72, lng: 76.78, capacity: 250, currentOccupancy: 96, waterLevel: 'HIGH', foodLevel: 'MEDIUM', medicalKitLevel: 'LOW', accessibility: true, medicalSupport: false, inHazardZone: null },
    { id: 'SH-09', name: 'Stadium camp', lat: 30.69, lng: 76.86, capacity: 400, currentOccupancy: 60, waterLevel: 'LOW', foodLevel: 'LOW', medicalKitLevel: 'LOW', accessibility: false, medicalSupport: false, inHazardZone: 'HZ-SUKHNA' },
  ],
  '/road-closures': [
    { id: 'RC-PURV', roadName: 'Purv Marg', lat: 30.722, lng: 76.818, radiusM: 200, status: 'UNCERTAIN', reason: 'bridge', source: 'CITIZEN', reportedAt: at(30), verifiedAt: null, incidentId: 'INC-0002', edgeIds: [1, 2] },
  ],
  '/alerts': [],
  '/hazards': [{ id: 'HZ-SUKHNA', name: 'Sukhna Choe corridor (DEMO)', severity: 'SEVERE', description: 'demo', geometry: { type: 'Polygon', coordinates: [[[76.80, 30.68], [76.83, 30.68], [76.83, 30.72], [76.80, 30.72], [76.80, 30.68]]] } }],
  '/facilities': [
    { id: 'HSP-1', kind: 'hospital', name: 'PGIMER', lat: 30.76, lng: 76.77, bedsAvailable: 42, trauma: true },
    { id: 'SCH-1', kind: 'school', name: 'School', lat: 30.7, lng: 76.7, bedsAvailable: null, trauma: null },
  ],
  '/simulation/state': {
    network: { state: 'OFFLINE', gatewayAvailable: true },
    step: 11,
    storyline: [{ step: 1, action: 'ISSUE_ALERT', label: 'Flood warning', done: true }],
    devices: [
      { id: 'SIM-A', label: 'Citizen A phone (sim)', lat: 30.699, lng: 76.8148, gateway: false, internet: false, peers: ['SIM-B'], carrying: 0 },
      { id: 'SIM-B', label: 'Phone B (sim)', lat: 30.7003, lng: 76.8163, gateway: false, internet: false, peers: ['SIM-A', 'SIM-GW'], carrying: 1 },
      { id: 'SIM-GW', label: 'Gateway (sim)', lat: 30.702, lng: 76.82, gateway: true, internet: true, peers: ['SIM-B'], carrying: 1 },
    ],
    packets: [
      {
        id: 'SOS-1',
        type: 'SOS',
        label: 'Citizen A SOS',
        origin: 'SIM-A',
        status: 'DELIVERED',
        path: ['SIM-A', 'SIM-B', 'SIM-GW'],
        maxHops: 2,
        createdAt: at(100),
        incidentId: 'INC-0001',
        deliveredAt: at(300),
        deliveredBy: 'SIM-GW',
        deliveredHops: 2,
        deliveredPath: ['SIM-A', 'SIM-B', 'SIM-GW'],
        duplicatesAtServer: 1,
        originAcked: false,
      },
    ],
    events: [
      { at: at(100), kind: 'CREATE', tick: 1, device: 'SIM-A', packetId: 'SOS-1' },
      { at: at(140), kind: 'HOP', tick: 2, device: 'SIM-B', source: 'SIM-A', packetId: 'SOS-1', hop: 1, ttl: 7 },
      { at: at(180), kind: 'HOP', tick: 3, device: 'SIM-GW', source: 'SIM-B', packetId: 'SOS-1', hop: 2, ttl: 6 },
      { at: at(300), kind: 'UPLOAD', tick: 4, device: 'SIM-GW', packetId: 'SOS-1', hops: 2, incidentId: 'INC-0001' },
      { at: at(320), kind: 'ALERT_DELIVERED', tick: 4, devices: 3 },
    ],
  },
  '/metrics': {
    incidents: { open: 2, p1: 1, p2: 1, p3: 0, unverified: 0, disputed: 1 },
    messages: { received: 1, relayed: 1, averageRelayHops: 2, duplicatePacketsDropped: 1, reportsMerged: 3, queuedInField: 0 },
    resources: { respondersAvailable: 9, ambulancesAvailable: 3 },
    response: { dispatched: 1, averageAssignmentMin: 4.5 },
    shelters: { open: 1, occupancyPct: 24 },
    network: { offlineSeconds: 390 },
  },
  '/incidents/INC-0001': {
    reports: [
      { id: 'R2', incidentId: 'INC-0001', type: 'PERSON_TRAPPED', isSos: true, source: 'CITIZEN', description: 'SOS', lat: 30.699, lng: 76.8148, peopleAffected: 4, injured: 1, criticalMedical: true, trapped: true, vulnerable: false, roadClaim: null, reporterLabel: 'Citizen A', deviceId: 'SIM-A', packetId: 'SOS-1', via: 'SIMULATED_MESH', hopCount: 2, relayPath: [], reportedAt: at(100), receivedAt: at(300), extraction: { engine: 'rules:lexicon-v1' }, clusterScore: 0.82 },
      { id: 'R1', incidentId: 'INC-0001', type: 'PERSON_TRAPPED', isSos: false, source: 'CITIZEN', description: 'people trapped', lat: 30.6988, lng: 76.8142, peopleAffected: 3, injured: 0, criticalMedical: false, trapped: true, vulnerable: false, roadClaim: null, reporterLabel: 'Neighbour', deviceId: null, packetId: null, via: 'INTERNET', hopCount: 0, relayPath: [], reportedAt: at(10), receivedAt: at(10), extraction: null, clusterScore: 0 },
    ],
    timeline: [
      { type: 'TRIAGED', actorLabel: 'triage engine', occurredAt: at(300), data: {} },
      { type: 'REPORTED', actorLabel: 'Neighbour', occurredAt: at(10), data: {} },
    ],
  },
  '/incidents/INC-0001/recommendations': {
    needs: [
      {
        type: 'BOAT',
        reason: 'people in a flood zone need water rescue',
        candidates: [
          { resource: { id: 'BOAT-02' }, eligible: true, score: 85, etaMin: 5, distanceKm: 1, travelMode: 'water', travelNote: 'water estimate', avoidedRoads: [], skillsMatched: ['FLOOD_CERTIFIED'], skillsMissing: [] },
        ],
      },
      {
        type: 'AMBULANCE',
        reason: 'critical medical care',
        candidates: [
          { resource: { id: 'AMB-04' }, eligible: true, score: 53, etaMin: 13, distanceKm: 3.4, travelMode: 'road', travelNote: 'via Purv Marg', avoidedRoads: ['Madhya Marg'], skillsMatched: ['ALS'], skillsMissing: [] },
          { resource: { id: 'AMB-09' }, eligible: false, score: 0, etaMin: 0, distanceKm: 0, travelMode: 'road', travelNote: '', avoidedRoads: [], skillsMatched: [], skillsMissing: [] },
        ],
      },
    ],
  },
};

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });

describe('LiveWorld', () => {
  beforeEach(() => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string) => {
        const path = url.replace(/^.*\/api\/v1/, '');
        return path in FIXTURES ? json(FIXTURES[path]) : json({ detail: { code: 'NOT_FOUND', message: path } }, 404);
      }),
    );
  });
  afterEach(() => vi.unstubAllGlobals());

  it('maps server data onto the screen models', async () => {
    const w = new LiveWorld();
    await w.refresh();
    const inc = w.incidents.get('INC-0001')!;
    expect(inc.hazardName).toBe('Sukhna Choe corridor (DEMO)');
    expect(inc.people).toBe(4);
    expect(inc.critical).toBe(true);
    const purv = w.incidents.get('INC-0002')!;
    expect(purv.claims).toEqual({ BLOCKED: 7, OPEN: 2 });
    expect(purv.recommendation).toBe('TREAT AS BLOCKED UNTIL VERIFIED');
    expect(w.assignments).toHaveLength(1);
    expect(w.resources.find((r) => r.id === 'AMB-04')?.responder).toBe('Ambulance 04 crew');
    expect(w.shelters.find((s) => s.id === 'SH-09')?.hazardName).toBe('Sukhna Choe corridor (DEMO)');
    expect(w.hospitals.map((h) => h.name)).toEqual(['PGIMER']);
    expect(w.network).toBe('OFFLINE');
    expect(w.step).toBe(11);
    expect(w.now()).toBeGreaterThan(Date.parse(at(599)) - 5_000);
    const m = await w.metrics();
    expect(m).toMatchObject({ openIncidents: 2, carrying: 2, relayed: 1, offlineMin: 7 });
  });

  it('rebuilds the relay trace: hops, TTL at upload and the triage result', async () => {
    const w = new LiveWorld();
    await w.refresh();
    const pkt = w.packets.get('SOS-1')!;
    expect(pkt).toMatchObject({ hops: 2, ttlAtUpload: 6, uploadedBy: 'SIM-GW', duplicatesAtServer: 1 });
    expect(pkt.path).toEqual(['SIM-A', 'SIM-B', 'SIM-GW']);
    expect(w.trace.map((t) => t.kind)).toEqual(['CREATE', 'HOP', 'HOP', 'UPLOAD', 'TRIAGED']);
    expect(w.trace.find((t) => t.kind === 'TRIAGED')?.detail).toBe('P1 (score 172)');
    expect(w.peersOf('SIM-B')).toEqual(['SIM-A', 'SIM-GW']);
    expect(w.hasInternet({ id: 'SIM-GW' })).toBe(true);
    expect(w.hasInternet({ id: 'SIM-A' })).toBe(false);
  });

  it('loads incident detail and keeps only eligible, correctly routable suggestions', async () => {
    const w = new LiveWorld();
    await w.refresh();
    await w.loadDetail('INC-0001');
    expect(w.reportsOf('INC-0001').map((r) => r.id)).toEqual(['R1', 'R2']);
    expect(w.timeline('INC-0001').map((e) => e.type)).toEqual(['REPORTED', 'TRIAGED']);
    const recs = w.recommend(w.incidents.get('INC-0001')!);
    expect(recs.map((n) => [n.type, n.candidates.map((c) => [c.resource.id, c.routable])])).toEqual([
      ['BOAT', [['BOAT-02', false]]],
      ['AMBULANCE', [['AMB-04', true]]],
    ]);
    expect(recs[1]!.candidates[0]!.avoided).toEqual(['Madhya Marg']);
  });
});

describe('api client', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    sessionStorage.clear();
  });

  it('refreshes an expired access token once and retries', async () => {
    const calls: string[] = [];
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, init?: RequestInit) => {
        const path = url.replace(/^.*\/api\/v1/, '');
        const authz = new Headers(init?.headers).get('Authorization');
        calls.push(`${path} ${authz ?? '-'}`);
        if (path === '/auth/login') return json({ accessToken: 'old', refreshToken: 'r1', user: { id: 'u', name: 'Op', email: 'op@x.in', role: 'COMMAND_CENTER' } });
        if (path === '/auth/refresh') return json({ accessToken: 'new', refreshToken: 'r2', user: { id: 'u', name: 'Op', email: 'op@x.in', role: 'COMMAND_CENTER' } });
        return authz === 'Bearer new' ? json({ ok: true }) : json({ detail: { code: 'TOKEN_EXPIRED', message: 'expired' } }, 401);
      }),
    );
    await login('op@x.in', 'secret-pass');
    await expect(api('/metrics')).resolves.toEqual({ ok: true });
    expect(calls).toEqual(['/auth/login -', '/metrics Bearer old', '/auth/refresh -', '/metrics Bearer new']);
  });

  it('rejects non-staff accounts on the command centre', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => json({ accessToken: 'a', refreshToken: 'r', user: { id: 'c', name: 'Citizen', email: 'c@x.in', role: 'CITIZEN' } })),
    );
    await expect(login('c@x.in', 'secret-pass')).rejects.toMatchObject({ status: 403 });
  });
});
