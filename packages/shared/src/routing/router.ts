/**
 * Hazard-aware routing on the offline road graph plus a provider abstraction so
 * the apps can prefer an online routing service and fall back to local A*.
 */
import { pointInGeometry, type GeoJsonPolygonLike } from '../geo/geo';
import type { LatLng, PolygonCoords } from '../types/domain';
import type { AlertSeverity } from '../types/enums';
import { astar, type AStarResult, type EdgeCostModel } from './astar';
import type { GraphEdge, RoadGraph } from './graph';

export const SEVERITY_RISK: Record<AlertSeverity, number> = {
  EXTREME: 1,
  SEVERE: 0.8,
  MODERATE: 0.45,
  MINOR: 0.2,
  UNKNOWN: 0.3,
};

export interface HazardInput {
  id: string;
  name: string;
  severity: AlertSeverity;
  polygon: PolygonCoords | GeoJsonPolygonLike;
}

export interface ClosureInput {
  id: string;
  roadName: string;
  lat: number;
  lng: number;
  radiusM: number;
  /** BLOCKED closures (incl. UNCERTAIN treated-as-blocked) are impassable. */
  effectiveStatus: 'BLOCKED' | 'OPEN';
  edgeIds?: number[];
  reason?: string;
}

export interface RoutingContext {
  hazards: HazardInput[];
  closures: ClosureInput[];
}

export interface EdgeRisk {
  risk: number;
  hazardId: string;
  hazardName: string;
}

export type RoadVerdict = 'BLOCKED' | 'HIGH RISK' | 'CAUTION' | 'SAFE';

export interface RouteSegment {
  name: string;
  distanceM: number;
  risk: number;
  verdict: RoadVerdict;
  hazardName: string | null;
}

export interface RoadAssessment {
  name: string;
  verdict: RoadVerdict;
  note: string;
}

export interface RouteResult {
  provider: string;
  found: boolean;
  distanceM: number;
  durationS: number;
  etaMin: number;
  /** GeoJSON LineString coordinates [lng, lat] */
  geometry: number[][];
  segments: RouteSegment[];
  roads: RoadAssessment[];
  avoided: RoadAssessment[];
  maxRisk: number;
  riskExposureM: number;
  viaSummary: string;
  warnings: string[];
  graphVersion: string;
  snap: { fromM: number; toM: number };
  /** The unconstrained fastest route, when it differs (for "why not the fastest road?"). */
  baseline: { distanceM: number; durationS: number; blockedRoads: string[]; riskyRoads: string[] } | null;
}

export interface RouteRequest {
  from: LatLng;
  to: LatLng;
  /** 'evacuation' refuses EXTREME hazard edges entirely; 'responder' allows them at high cost. */
  profile?: 'responder' | 'evacuation';
  speedFactor?: number;
}

export interface RoutingProvider {
  readonly name: string;
  route(req: RouteRequest): Promise<RouteResult>;
}

/** Precomputes edge closures and risks for a routing context; cache per context version. */
export class HazardModel {
  readonly blocked = new Set<number>();
  readonly risk = new Map<number, number>();
  readonly riskInfo = new Map<number, EdgeRisk>();
  readonly closureByEdge = new Map<number, ClosureInput>();

  constructor(
    readonly graph: RoadGraph,
    ctx: RoutingContext,
  ) {
    for (const c of ctx.closures) {
      if (c.effectiveStatus !== 'BLOCKED') continue;
      const ids =
        c.edgeIds && c.edgeIds.length > 0
          ? c.edgeIds
          : graph.edgesForClosure(c.lat, c.lng, c.radiusM, c.roadName);
      for (const id of ids) {
        this.blocked.add(id);
        this.closureByEdge.set(id, c);
      }
    }
    if (ctx.hazards.length === 0) return;
    // Bounding boxes first so we only run point-in-polygon on candidate edges.
    const boxes = ctx.hazards.map((hz) => ({ hz, bbox: bboxOf(hz.polygon) }));
    for (const e of graph.edges) {
      let best: EdgeRisk | null = null;
      for (const { hz, bbox } of boxes) {
        if (!edgeTouchesBox(e, bbox)) continue;
        if (edgeInside(e, hz.polygon)) {
          const r = SEVERITY_RISK[hz.severity] ?? 0.3;
          if (!best || r > best.risk) best = { risk: r, hazardId: hz.id, hazardName: hz.name };
        }
      }
      if (best) {
        this.risk.set(e.id, best.risk);
        this.riskInfo.set(e.id, best);
      }
    }
  }

  /** Reason of the closure blocking any edge of the named road, if any. */
  closureByEdgeName(name: string): string | null {
    for (const [eid, c] of this.closureByEdge)
      if (this.graph.edges[eid]?.name === name) return c.reason ?? 'closed';
    return null;
  }
}

function bboxOf(poly: PolygonCoords | GeoJsonPolygonLike): [number, number, number, number] {
  let s = 90,
    w = 180,
    n = -90,
    e = -180;
  const visit = (c: unknown): void => {
    if (Array.isArray(c) && typeof c[0] === 'number') {
      const [lng, lat] = c as number[];
      s = Math.min(s, lat!);
      n = Math.max(n, lat!);
      w = Math.min(w, lng!);
      e = Math.max(e, lng!);
    } else if (Array.isArray(c)) c.forEach(visit);
  };
  visit(Array.isArray(poly) ? poly : poly.coordinates);
  return [s, w, n, e];
}

function edgeTouchesBox(edge: GraphEdge, [s, w, n, e]: [number, number, number, number]): boolean {
  return edge.points.some(([lat, lng]) => lat >= s && lat <= n && lng >= w && lng <= e);
}

/** An edge is exposed if any vertex or segment midpoint lies inside the hazard. */
function edgeInside(edge: GraphEdge, poly: PolygonCoords | GeoJsonPolygonLike): boolean {
  const pts = edge.points;
  for (let k = 0; k < pts.length; k++) {
    const [lat, lng] = pts[k]!;
    if (pointInGeometry(lat, lng, poly)) return true;
    if (k + 1 < pts.length) {
      const [lat2, lng2] = pts[k + 1]!;
      if (pointInGeometry((lat + lat2) / 2, (lng + lng2) / 2, poly)) return true;
    }
  }
  return false;
}

export function verdictForRisk(risk: number): RoadVerdict {
  if (risk >= 0.6) return 'HIGH RISK';
  if (risk > 0) return 'CAUTION';
  return 'SAFE';
}

const RISK_PENALTY = 4;

function costModel(
  model: HazardModel,
  profile: RouteRequest['profile'],
  speedFactor?: number,
): EdgeCostModel {
  return {
    blocked: model.blocked,
    risk: model.risk,
    riskPenalty: RISK_PENALTY,
    impassableRisk: profile === 'evacuation' ? 0.95 : undefined,
    speedFactor,
  };
}

/**
 * Plan a route. Computes both the unconstrained fastest route (baseline) and
 * the hazard-aware route so the UI can explain which roads were avoided and why.
 */
export function planRoute(
  graph: RoadGraph,
  model: HazardModel,
  req: RouteRequest,
  provider = 'offline-astar',
): RouteResult {
  const warnings: string[] = [];
  const from = graph.nearestNode(req.from.lat, req.from.lng);
  const to = graph.nearestNode(req.to.lat, req.to.lng);
  const empty: RouteResult = {
    provider,
    found: false,
    distanceM: 0,
    durationS: 0,
    etaMin: 0,
    geometry: [],
    segments: [],
    roads: [],
    avoided: [],
    maxRisk: 0,
    riskExposureM: 0,
    viaSummary: '',
    warnings,
    graphVersion: graph.version,
    snap: { fromM: from?.distanceM ?? 0, toM: to?.distanceM ?? 0 },
    baseline: null,
  };
  if (!from || !to) {
    warnings.push('Location is outside the offline road network.');
    return empty;
  }
  if (from.distanceM > 1500)
    warnings.push(`Start is ${Math.round(from.distanceM)} m from the nearest mapped road.`);
  if (to.distanceM > 1500)
    warnings.push(`Destination is ${Math.round(to.distanceM)} m from the nearest mapped road.`);

  const safe = astar(graph, from.node, to.node, costModel(model, req.profile, req.speedFactor));
  const baseline = astar(graph, from.node, to.node, {
    blocked: new Set(),
    risk: new Map(),
    riskPenalty: 0,
    speedFactor: req.speedFactor,
  });
  if (!safe) {
    warnings.push('No passable route: every connection is closed or inside an impassable hazard.');
    return { ...empty, baseline: baseline ? summariseBaseline(graph, model, baseline) : null };
  }

  const segments = buildSegments(graph, model, safe);
  const geometry = buildGeometry(graph, safe, req);
  const maxRisk = segments.reduce((m, s) => Math.max(m, s.risk), 0);
  const riskExposureM = segments.filter((s) => s.risk > 0).reduce((sum, s) => sum + s.distanceM, 0);
  const walkS = ((from.distanceM + to.distanceM) / 1000 / 4.5) * 3600; // off-network legs at walking pace
  const durationS = safe.timeS + walkS;

  const baselineSummary = baseline ? summariseBaseline(graph, model, baseline) : null;
  const differs = baseline && baseline.edges.join(',') !== safe.edges.join(',');

  const roadMap = new Map<string, RoadAssessment>();
  for (const s of segments) {
    const prev = roadMap.get(s.name);
    if (!prev || rank(s.verdict) > rank(prev.verdict))
      roadMap.set(s.name, {
        name: s.name,
        verdict: s.verdict,
        note: s.hazardName ? `passes ${s.hazardName}` : 'no known hazards',
      });
  }
  const avoided: RoadAssessment[] = [];
  if (baselineSummary && differs) {
    for (const name of baselineSummary.blockedRoads)
      avoided.push({ name, verdict: 'BLOCKED', note: model.closureByEdgeName(name) ?? 'closed' });
    for (const name of baselineSummary.riskyRoads)
      if (!roadMap.has(name) && !baselineSummary.blockedRoads.includes(name))
        avoided.push({ name, verdict: 'HIGH RISK', note: 'inside an active hazard zone' });
  }
  if (maxRisk >= 0.6) warnings.push('Route passes through a high-risk hazard zone - proceed with caution.');

  const mainRoads = [...new Set(segments.filter((s) => s.distanceM > 150).map((s) => s.name))].slice(0, 4);
  return {
    provider,
    found: true,
    distanceM: Math.round(safe.distanceM),
    durationS: Math.round(durationS),
    etaMin: Math.max(1, Math.round(durationS / 60)),
    geometry,
    segments,
    roads: [...roadMap.values()],
    avoided,
    maxRisk,
    riskExposureM: Math.round(riskExposureM),
    viaSummary: mainRoads.length ? `via ${mainRoads.join(', ')}` : 'local roads',
    warnings,
    graphVersion: graph.version,
    snap: { fromM: Math.round(from.distanceM), toM: Math.round(to.distanceM) },
    baseline: differs ? baselineSummary : null,
  };
}

const rank = (v: RoadVerdict) => ({ SAFE: 0, CAUTION: 1, 'HIGH RISK': 2, BLOCKED: 3 })[v];

function summariseBaseline(graph: RoadGraph, model: HazardModel, r: AStarResult) {
  const blocked = new Set<string>();
  const risky = new Set<string>();
  for (const eid of r.edges) {
    const e = graph.edges[eid]!;
    if (model.blocked.has(eid)) blocked.add(e.name);
    else if ((model.risk.get(eid) ?? 0) >= 0.6) risky.add(e.name);
  }
  return {
    distanceM: Math.round(r.distanceM),
    durationS: Math.round(r.timeS),
    blockedRoads: [...blocked],
    riskyRoads: [...risky],
  };
}

function buildSegments(graph: RoadGraph, model: HazardModel, r: AStarResult): RouteSegment[] {
  const out: RouteSegment[] = [];
  for (const eid of r.edges) {
    const e = graph.edges[eid]!;
    const info = model.riskInfo.get(eid);
    const risk = info?.risk ?? 0;
    const last = out[out.length - 1];
    if (last && last.name === e.name && last.risk === risk) {
      last.distanceM += e.lengthM;
    } else {
      out.push({
        name: e.name,
        distanceM: e.lengthM,
        risk,
        verdict: verdictForRisk(risk),
        hazardName: info?.hazardName ?? null,
      });
    }
  }
  return out.map((s) => ({ ...s, distanceM: Math.round(s.distanceM) }));
}

function buildGeometry(graph: RoadGraph, r: AStarResult, req: RouteRequest): number[][] {
  const coords: number[][] = [[req.from.lng, req.from.lat]];
  let cur = r.nodes[0]!;
  for (const eid of r.edges) {
    const e = graph.edges[eid]!;
    const pts = e.a === cur ? e.points : [...e.points].reverse();
    for (const [lat, lng] of pts) {
      const last = coords[coords.length - 1]!;
      if (last[0] !== lng || last[1] !== lat) coords.push([lng, lat]);
    }
    cur = e.a === cur ? e.b : e.a;
  }
  coords.push([req.to.lng, req.to.lat]);
  return coords;
}

/** Local A* provider: works with zero connectivity. */
export class OfflineGraphRoutingProvider implements RoutingProvider {
  readonly name = 'offline-astar';
  constructor(
    private readonly graph: RoadGraph,
    private readonly getModel: () => HazardModel,
  ) {}
  async route(req: RouteRequest): Promise<RouteResult> {
    return planRoute(this.graph, this.getModel(), req, this.name);
  }
}

/** Try providers in order; the first successful result wins, failures are recorded as warnings. */
export class FallbackRoutingProvider implements RoutingProvider {
  readonly name = 'fallback';
  constructor(private readonly providers: RoutingProvider[]) {}
  async route(req: RouteRequest): Promise<RouteResult> {
    const errors: string[] = [];
    for (const p of this.providers) {
      try {
        const r = await p.route(req);
        if (r.found || p === this.providers[this.providers.length - 1]) {
          return { ...r, warnings: [...errors, ...r.warnings] };
        }
        errors.push(`${p.name}: no route`);
      } catch (err) {
        errors.push(
          `${p.name} unavailable (${err instanceof Error ? err.message : String(err)}) - used offline routing`,
        );
      }
    }
    throw new Error(`all routing providers failed: ${errors.join('; ')}`);
  }
}
