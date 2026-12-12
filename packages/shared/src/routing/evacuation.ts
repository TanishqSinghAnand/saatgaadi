/**
 * Safe evacuation planning. "Safest" is not "nearest":
 *
 *   CURRENT LOCATION -> HAZARD EVALUATION -> CANDIDATE SHELTERS
 *   -> REMOVE FULL / UNSAFE / INACCESSIBLE SHELTERS -> SAFE ROUTE SEARCH -> BEST VALID ROUTE
 *
 * The score combines travel time, hazard exposure along the route and how full
 * the shelter will be on arrival. Every exclusion carries a human-readable reason.
 */
import { haversineM, pointInGeometry } from '../geo/geo';
import type { LatLng, Shelter } from '../types/domain';
import type { RoadGraph } from './graph';
import { planRoute, type HazardInput, type HazardModel, type RouteResult } from './router';

export interface EvacuationOptions {
  people?: number;
  needsAccessibility?: boolean;
  needsMedical?: boolean;
  maxRouted?: number;
}

export interface ShelterCandidate {
  shelter: Pick<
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
  >;
  straightLineM: number;
  eligible: boolean;
  excludedReason: string | null;
  route: RouteResult | null;
  score: number | null;
  remainingCapacity: number;
  scoreBreakdown: { travelMin: number; riskPenalty: number; capacityPenalty: number } | null;
}

export interface EvacuationPlan {
  origin: LatLng;
  originHazard: string | null;
  best: ShelterCandidate | null;
  candidates: ShelterCandidate[];
  steps: string[];
  generatedAt: string;
  engine: string;
}

export function planEvacuation(
  graph: RoadGraph,
  model: HazardModel,
  hazards: HazardInput[],
  origin: LatLng,
  shelters: ShelterCandidate['shelter'][],
  opts: EvacuationOptions = {},
  now: number = Date.now(),
): EvacuationPlan {
  const people = Math.max(1, opts.people ?? 1);
  const maxRouted = opts.maxRouted ?? 6;
  const steps: string[] = [];

  const originHazard = hazards.find((h) => pointInGeometry(origin.lat, origin.lng, h.polygon));
  steps.push(
    originHazard ? `You are inside: ${originHazard.name}` : 'You are not inside a mapped hazard zone',
  );

  const candidates: ShelterCandidate[] = shelters.map((s) => {
    const remaining = Math.max(0, s.capacity - s.currentOccupancy);
    const hz = hazards.find((h) => pointInGeometry(s.lat, s.lng, h.polygon));
    let reason: string | null = null;
    if (s.status === 'CLOSED') reason = 'Shelter closed';
    else if (s.status === 'UNSAFE') reason = 'Shelter marked unsafe';
    else if (hz) reason = `Inside hazard zone: ${hz.name}`;
    else if (s.status === 'FULL' || remaining === 0) reason = 'Shelter full';
    else if (remaining < people) reason = `Only ${remaining} places left (need ${people})`;
    else if (opts.needsAccessibility && !s.accessibility) reason = 'Not wheelchair accessible';
    else if (opts.needsMedical && !s.medicalSupport) reason = 'No medical support on site';
    return {
      shelter: s,
      straightLineM: Math.round(haversineM(origin.lat, origin.lng, s.lat, s.lng)),
      eligible: reason === null,
      excludedReason: reason,
      route: null,
      score: null,
      remainingCapacity: remaining,
      scoreBreakdown: null,
    };
  });
  const eligible = candidates.filter((c) => c.eligible).sort((a, b) => a.straightLineM - b.straightLineM);
  steps.push(
    `${shelters.length} shelters considered, ${shelters.length - eligible.length} excluded (full / unsafe / closed)`,
  );

  for (const c of eligible.slice(0, maxRouted)) {
    const route = planRoute(graph, model, {
      from: origin,
      to: { lat: c.shelter.lat, lng: c.shelter.lng },
      profile: 'evacuation',
    });
    c.route = route;
    if (!route.found) {
      c.eligible = false;
      c.excludedReason = 'No passable route (roads closed / impassable)';
      continue;
    }
    const travelMin = route.durationS / 60;
    const riskPenalty = (route.riskExposureM / 100) * route.maxRisk * 2;
    const occAfter = (c.shelter.currentOccupancy + people) / Math.max(1, c.shelter.capacity);
    const capacityPenalty = occAfter > 0.9 ? 8 : occAfter > 0.75 ? 3 : 0;
    c.score = Math.round((travelMin + riskPenalty + capacityPenalty) * 10) / 10;
    c.scoreBreakdown = {
      travelMin: Math.round(travelMin * 10) / 10,
      riskPenalty: Math.round(riskPenalty * 10) / 10,
      capacityPenalty,
    };
  }
  for (const c of eligible.slice(maxRouted)) {
    c.eligible = false;
    c.excludedReason = 'Further away than closer valid shelters';
  }
  const routed = candidates.filter((c) => c.eligible && c.score !== null).sort((a, b) => a.score! - b.score!);
  const best = routed[0] ?? null;
  steps.push(
    best
      ? `Best: ${best.shelter.name} - ${(best.route!.distanceM / 1000).toFixed(1)} km, ~${best.route!.etaMin} min ${best.route!.viaSummary}`
      : 'No safe shelter reachable - move to higher ground and send SOS',
  );
  candidates.sort((a, b) => (a.score ?? 1e9) - (b.score ?? 1e9) || a.straightLineM - b.straightLineM);
  return {
    origin,
    originHazard: originHazard?.name ?? null,
    best,
    candidates,
    steps,
    generatedAt: new Date(now).toISOString(),
    engine: 'evac-v1 (offline A*)',
  };
}
