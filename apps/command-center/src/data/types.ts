/**
 * What the screens read. Both data sources implement it: the in-browser DemoWorld
 * (LOCAL DEMO DATA, works with no backend) and LiveWorld (the Disaster OS API).
 */
import type { HazardModel, RoadGraph, RouteResult } from '@disaster-os/shared';
import type {
  FieldNetwork,
  PacketSummary,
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

export type DataMode = 'demo' | 'live';

export interface DeviceView {
  id: string;
  label: string;
  lat: number;
  lng: number;
  gateway: boolean;
}

export interface Hospital {
  id: string;
  name: string;
  lat: number;
  lng: number;
  beds: number;
  trauma: boolean;
}

export interface Candidate {
  resource: WResource;
  etaMin: number;
  distanceKm: number;
  /** false for boats (water estimate) - there is no road route to draw */
  routable: boolean;
  travel: string;
  skillsMatched: string[];
  skillsMissing: string[];
  avoided: string[];
  score: number;
}

export interface NeedRecommendation {
  type: string;
  reason: string;
  candidates: Candidate[];
}

export interface StoryStep {
  step: number;
  action: string;
  label: string;
}

export interface Metrics {
  openIncidents: number;
  p1: number;
  p2: number;
  p3: number;
  unverified: number;
  disputed: number;
  respondersAvailable: number;
  ambulancesAvailable: number;
  sheltersOpen: number;
  shelterOccupancyPct: number;
  queued: number;
  carrying: number;
  delivered: number;
  relayed: number;
  avgHops: number;
  duplicatesAtServer: number;
  reportsMerged: number;
  dispatched: number;
  avgAssignMin: number | null;
  offlineMin: number;
}

export interface WorldView {
  readonly mode: DataMode;
  readonly graph: RoadGraph;
  readonly network: FieldNetwork;
  readonly gatewayAvailable: boolean;
  readonly step: number;
  readonly incidents: Map<string, WIncident>;
  readonly assignments: WAssignment[];
  readonly resources: WResource[];
  readonly shelters: WShelter[];
  readonly closures: WClosure[];
  readonly hazards: WHazard[];
  readonly alerts: WAlert[];
  readonly hospitals: Hospital[];
  readonly devices: DeviceView[];
  readonly packets: Map<string, PacketSummary>;
  readonly trace: TraceEvent[];
  now(): number;
  peersOf(id: string): string[];
  hasInternet(d: { id: string; gateway: boolean }): boolean;
  timeline(incidentId: string): WEvent[];
  reportsOf(incidentId: string): WReport[];
  recommend(inc: WIncident): NeedRecommendation[];
  model(): HazardModel;
  route(from: { lat: number; lng: number }, to: { lat: number; lng: number }, profile?: 'responder' | 'evacuation'): RouteResult;
  storyline(): StoryStep[];
  metrics(): Promise<Metrics>;
}
