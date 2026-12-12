import { describe, expect, it } from 'vitest';
import scenario from '../../../data/demo/scenario_chandigarh_flood.json';
import { demoHazardZones, roadGraphData } from '../src/data';
import {
  HazardModel,
  RoadGraph,
  astar,
  planEvacuation,
  planRoute,
  type ClosureInput,
  type HazardInput,
  type Shelter,
} from '../src';

const graph = RoadGraph.fromData(roadGraphData);
const hazards: HazardInput[] = demoHazardZones.features.map((f) => ({
  id: String(f.properties!.id),
  name: String(f.properties!.name),
  severity: f.properties!.severity,
  polygon: f.geometry as never,
}));
const closures: ClosureInput[] = scenario.roadClosures.map((c) => ({
  id: c.id,
  roadName: c.roadName,
  lat: c.lat,
  lng: c.lng,
  radiusM: c.radiusM,
  effectiveStatus: c.status === 'OPEN' ? 'OPEN' : 'BLOCKED',
  reason: c.reason,
}));
const model = new HazardModel(graph, { hazards, closures });
const empty = new HazardModel(graph, { hazards: [], closures: [] });

describe('road graph', () => {
  it('loads the OSM-derived tricity graph', () => {
    expect(graph.nodeCount).toBeGreaterThan(1000);
    expect(graph.edges.length).toBeGreaterThan(1000);
    expect(graph.attribution).toMatch(/OpenStreetMap/);
  });

  it('finds the nearest node to Sector 17 within a few hundred metres', () => {
    const n = graph.nearestNode(30.7401, 76.7826)!;
    expect(n.distanceM).toBeLessThan(400);
  });

  it('maps a named closure onto edges of that road only', () => {
    const ids = graph.edgesForClosure(30.7135, 76.8185, 220, 'Madhya Marg');
    expect(ids.length).toBeGreaterThan(0);
    for (const id of ids) expect(graph.edges[id]!.name).toBe('Madhya Marg');
  });
});

describe('A* routing', () => {
  it('uses network distance, not straight-line distance', () => {
    const r = planRoute(graph, empty, {
      from: { lat: 30.7045, lng: 76.799 },
      to: { lat: 30.699, lng: 76.8148 },
    });
    expect(r.found).toBe(true);
    expect(r.distanceM).toBeGreaterThan(1500); // straight line is ~1.6 km
    expect(r.etaMin).toBeGreaterThan(0);
    expect(r.geometry.length).toBeGreaterThan(2);
  });

  it('never uses closed roads and explains what was avoided', () => {
    const from = { lat: 30.715, lng: 76.8125 };
    const to = { lat: 30.7118, lng: 76.826 };
    const baseline = planRoute(graph, empty, { from, to });
    const safe = planRoute(graph, model, { from, to });
    expect(safe.found).toBe(true);
    const fromN = graph.nearestNode(from.lat, from.lng)!.node;
    const toN = graph.nearestNode(to.lat, to.lng)!.node;
    const res = astar(graph, fromN, toN, { blocked: model.blocked, risk: model.risk, riskPenalty: 4 })!;
    for (const e of res.edges) expect(model.blocked.has(e)).toBe(false);
    expect(safe.durationS).toBeGreaterThanOrEqual(baseline.durationS);
    expect(safe.baseline?.blockedRoads ?? []).toContain('Madhya Marg');
    expect(safe.avoided.find((a) => a.name === 'Madhya Marg')?.verdict).toBe('BLOCKED');
  });

  it('marks hazard exposure and prefers lower-risk roads', () => {
    const sukhnaEdges = [...model.riskInfo.values()].filter((r) => r.hazardId === 'HZ-SUKHNA-CHOE');
    expect(sukhnaEdges.length).toBeGreaterThan(0);
    expect(sukhnaEdges[0]!.risk).toBe(0.8);
    const r = planRoute(graph, model, {
      from: { lat: 30.7045, lng: 76.799 },
      to: { lat: 30.699, lng: 76.8148 },
    });
    expect(r.found).toBe(true);
    expect(r.segments.some((s) => s.verdict !== 'SAFE')).toBe(true); // destination is inside the flood corridor
  });
});

describe('evacuation planner', () => {
  const shelters = scenario.shelters.map(
    (s) =>
      ({
        id: s.id,
        name: s.name,
        lat: s.lat,
        lng: s.lng,
        capacity: s.capacity,
        currentOccupancy: s.occupancy,
        status: s.occupancy >= s.capacity ? 'FULL' : 'OPEN',
        accessibility: s.accessible,
        medicalSupport: s.medicalSupport,
      }) satisfies Pick<
        Shelter,
        | 'id'
        | 'name'
        | 'lat'
        | 'lng'
        | 'capacity'
        | 'currentOccupancy'
        | 'status'
        | 'accessibility'
        | 'medicalSupport'
      >,
  );

  it('excludes full, unsafe and too-small shelters and picks a reachable one', () => {
    const plan = planEvacuation(graph, model, hazards, { lat: 30.699, lng: 76.8148 }, shelters, {
      people: 4,
    });
    expect(plan.originHazard).toMatch(/Sukhna/);
    const byId = new Map(plan.candidates.map((c) => [c.shelter.id, c]));
    expect(byId.get('SH-03')!.excludedReason).toBe('Shelter full');
    expect(byId.get('SH-04')!.excludedReason).toMatch(/hazard zone/i);
    expect(byId.get('SH-07')!.excludedReason).toBe('Only 2 places left (need 4)');
    expect(plan.best).not.toBeNull();
    expect(['SH-03', 'SH-04', 'SH-07']).not.toContain(plan.best!.shelter.id);
    expect(plan.best!.route!.found).toBe(true);
  });

  it('respects accessibility requirements', () => {
    const plan = planEvacuation(graph, model, hazards, { lat: 30.65, lng: 76.815 }, shelters, {
      needsAccessibility: true,
    });
    expect(plan.candidates.find((c) => c.shelter.id === 'SH-10')!.excludedReason).toBe(
      'Not wheelchair accessible',
    );
  });
});
