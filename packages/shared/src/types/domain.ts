/**
 * Domain model shared by the command center and the mobile app. Field names are
 * the camelCase JSON representation produced by the FastAPI backend.
 * All timestamps are ISO-8601 strings in UTC.
 */
import type {
  AlertCertainty,
  AlertSeverity,
  AlertStatus,
  AlertUrgency,
  AssignmentStatus,
  ConfidenceLevel,
  FieldNetworkState,
  HazardType,
  IncidentEventType,
  IncidentStatus,
  IncidentType,
  MessagePriority,
  MissingStatus,
  NeedStatus,
  NeedType,
  PacketStatus,
  PacketType,
  Priority,
  PushResultStatus,
  RelayTransport,
  ReportSource,
  ResourceStatus,
  ResourceType,
  ResponderStatus,
  RoadClaim,
  RoadClosureStatus,
  Role,
  SafetyStatus,
  ShelterStatus,
  SightingStatus,
  SupplyLevel,
  VerificationStatus,
} from './enums';

export interface LatLng {
  lat: number;
  lng: number;
}

/** GeoJSON-style polygon ring(s): [[[lng, lat], ...]] */
export type PolygonCoords = number[][][];

export interface User {
  id: string;
  email: string;
  name: string;
  role: Role;
  responderId?: string | null;
  language?: string;
  isDemo?: boolean;
}

export interface TriageFactor {
  code: string;
  label: string;
  points: number;
}

export interface TriageResult {
  priority: Priority;
  score: number;
  factors: TriageFactor[];
  engine: string;
}

export interface Provenance {
  source: ReportSource;
  badge: string;
  verificationStatus: VerificationStatus;
  confidence: number;
  confidenceLevel: ConfidenceLevel;
  reportCount: number;
  responderConfirmations: number;
  officialConfirmations: number;
  lastVerifiedAt: string | null;
}

export interface ConflictSummary {
  claims: Partial<Record<RoadClaim, number>>;
  lastResponderVerificationAt: string | null;
  recommendation: string;
}

export interface Incident {
  id: string;
  type: IncidentType;
  title: string;
  description: string | null;
  lat: number;
  lng: number;
  area: string | null;
  priority: Priority;
  priorityScore: number;
  priorityFactors: TriageFactor[];
  suggestedPriority: Priority;
  priorityConfirmed: boolean;
  priorityConfirmedBy: string | null;
  status: IncidentStatus;
  source: ReportSource;
  verificationStatus: VerificationStatus;
  confidence: number;
  confidenceLevel: ConfidenceLevel;
  reportCount: number;
  responderConfirmations: number;
  peopleAffected: number;
  injured: number;
  criticalMedical: boolean;
  trapped: boolean;
  vulnerable: boolean;
  inHazardZone: string | null;
  conflict: ConflictSummary | null;
  createdAt: string;
  updatedAt: string;
  lastVerifiedAt: string | null;
  lastReportAt: string;
  acknowledgedAt: string | null;
  resolvedAt: string | null;
  version: number;
  isDemo: boolean;
  assignments?: Assignment[];
}

export interface IncidentReport {
  id: string;
  incidentId: string | null;
  type: IncidentType;
  isSos: boolean;
  source: ReportSource;
  description: string | null;
  lat: number;
  lng: number;
  severity: number | null;
  peopleAffected: number;
  injured: number;
  criticalMedical: boolean;
  trapped: boolean;
  vulnerable: boolean;
  roadClaim: RoadClaim | null;
  reporterUserId: string | null;
  reporterLabel: string | null;
  deviceId: string | null;
  packetId: string | null;
  via: RelayTransport;
  hopCount: number;
  reportedAt: string;
  receivedAt: string;
  language: string | null;
  mediaIds: string[];
  extraction: AiExtraction | null;
  clusterScore: number | null;
  originVerified: boolean;
}

export interface IncidentEvent {
  id: string;
  incidentId: string;
  type: IncidentEventType;
  actorLabel: string | null;
  data: Record<string, unknown>;
  occurredAt: string;
  recordedAt: string;
}

export interface Assignment {
  id: string;
  incidentId: string;
  resourceId: string;
  resourceName: string;
  resourceType: ResourceType;
  responderId: string | null;
  status: AssignmentStatus;
  recommended: boolean;
  score: number | null;
  distanceKm: number | null;
  etaMin: number | null;
  assignedBy: string | null;
  assignedAt: string;
  acceptedAt: string | null;
  enRouteAt: string | null;
  onSceneAt: string | null;
  resolvedAt: string | null;
  updatedAt: string;
  version: number;
}

export interface Alert {
  id: string;
  title: string;
  description: string;
  source: string;
  hazard: HazardType;
  severity: AlertSeverity;
  urgency: AlertUrgency;
  certainty: AlertCertainty;
  effectiveAt: string;
  expiresAt: string | null;
  areaDesc: string;
  polygon: PolygonCoords | null;
  instructions: string;
  avoidRoads: string[];
  recommendedShelterId: string | null;
  status: AlertStatus;
  isSimulated: boolean;
  version: number;
  createdAt: string;
  updatedAt: string;
  translations?: Record<string, { title: string; instructions: string }>;
}

export interface Responder {
  id: string;
  callsign: string;
  unitType: ResourceType;
  userId: string | null;
  resourceId: string | null;
  status: ResponderStatus;
  lat: number | null;
  lng: number | null;
  skills: string[];
  lastSeenAt: string | null;
  currentAssignmentId: string | null;
}

export interface Resource {
  id: string;
  name: string;
  type: ResourceType;
  status: ResourceStatus;
  lat: number;
  lng: number;
  base: string | null;
  skills: string[];
  equipment: string[];
  quantity: number | null;
  unit: string | null;
  crew: number | null;
  responderId: string | null;
  currentAssignmentId: string | null;
  currentIncidentId: string | null;
  note: string | null;
  updatedAt: string;
  version: number;
}

export interface Shelter {
  id: string;
  name: string;
  lat: number;
  lng: number;
  capacity: number;
  currentOccupancy: number;
  waterLevel: SupplyLevel;
  foodLevel: SupplyLevel;
  medicalKitLevel: SupplyLevel;
  accessibility: boolean;
  medicalSupport: boolean;
  status: ShelterStatus;
  inHazardZone: string | null;
  updatedAt: string;
  version: number;
}

export interface Hazard {
  id: string;
  name: string;
  hazardType: HazardType;
  severity: AlertSeverity;
  description: string | null;
  polygon: PolygonCoords;
  active: boolean;
  updatedAt: string;
}

export interface RoadClosure {
  id: string;
  roadName: string;
  lat: number;
  lng: number;
  radiusM: number;
  status: RoadClosureStatus;
  /** Status used for routing: UNCERTAIN closures are treated as blocked until verified. */
  effectiveStatus: 'BLOCKED' | 'OPEN';
  reason: string;
  source: ReportSource;
  reportedAt: string;
  verifiedAt: string | null;
  verifiedBy: string | null;
  incidentId: string | null;
  claims: Partial<Record<RoadClaim, number>>;
  edgeIds: number[];
  updatedAt: string;
}

export interface Facility {
  id: string;
  kind: 'hospital' | 'fire_station' | 'police';
  name: string;
  lat: number;
  lng: number;
  area?: string;
  bedsAvailable?: number | null;
  trauma?: boolean | null;
}

export interface MissingPerson {
  id: string;
  name: string;
  age: number | null;
  gender: string | null;
  /** Coarse area for citizens; exact coordinates only for responders/command/reporter. */
  area: string | null;
  lastKnownLat: number | null;
  lastKnownLng: number | null;
  lastSeenAt: string | null;
  clothing: string | null;
  description: string | null;
  photoMediaId: string | null;
  status: MissingStatus;
  resolution: string | null;
  contact: string | null;
  reporterUserId: string | null;
  sightings?: Sighting[];
  sightingCount: number;
  restricted: boolean;
  updatedAt: string;
}

export interface Sighting {
  id: string;
  missingPersonId: string;
  lat: number | null;
  lng: number | null;
  area: string | null;
  seenAt: string;
  description: string | null;
  status: SightingStatus;
  verifiedBy: string | null;
  createdAt: string;
}

export interface FamilyMember {
  contactId: string;
  userId: string | null;
  name: string;
  relation: string | null;
  accepted: boolean;
  status: SafetyStatus;
  /** Sector/locality only - exact positions are never shared with family. */
  area: string | null;
  updatedAt: string | null;
}

export interface Need {
  id: string;
  type: NeedType;
  quantity: number;
  fulfilledQuantity: number;
  unit: string;
  lat: number;
  lng: number;
  area: string | null;
  shelterId: string | null;
  status: NeedStatus;
  note: string | null;
  createdAt: string;
  updatedAt: string;
}

/** Relay hop recorded inside every packet. */
export interface RelayHop {
  deviceId: string;
  at: string;
  transport: RelayTransport;
}

/**
 * Store-and-forward packet. `checksum` covers every field except the relay
 * bookkeeping (ttl, hopCount, relayPath, lastKnownStatus, checksum, signature).
 */
export interface MessagePacket {
  protocol: 1;
  id: string;
  type: PacketType;
  sourceDeviceId: string;
  sourceUserId: string | null;
  createdAt: string;
  updatedAt: string;
  expiresAt: string;
  latitude: number | null;
  longitude: number | null;
  priority: MessagePriority;
  version: number;
  payload: Record<string, unknown>;
  checksum: string;
  signature: string | null;
  ttl: number;
  hopCount: number;
  relayPath: RelayHop[];
  lastKnownStatus: PacketStatus;
}

export interface PushResult {
  packetId: string;
  status: PushResultStatus;
  reason?: string | null;
  incidentId?: string | null;
  reportId?: string | null;
  ackedAt: string;
}

export interface SyncPushResponse {
  results: PushResult[];
  serverTime: string;
  fieldNetwork: FieldNetworkState;
}

export interface SyncResult {
  pushed: number;
  accepted: number;
  duplicates: number;
  rejected: number;
  pulledAt: string | null;
  cursor: string | null;
  error: string | null;
}

export interface NetworkState {
  fieldNetwork: FieldNetworkState;
  gatewayAvailable: boolean;
  internet: 'UP' | 'DEGRADED' | 'DOWN';
  cellular: 'UP' | 'DEGRADED' | 'DOWN';
  p2p: 'ACTIVE' | 'IDLE';
  connectedPeers: number;
  queuedPackets: number;
  syncedPackets: number;
  relayedPackets: number;
  lastGatewayContactAt: string | null;
  lastSyncAt: string | null;
  changedAt: string;
}

export interface AiExtraction {
  engine: string;
  type: IncidentType;
  secondaryTypes: IncidentType[];
  peopleAffected: number | null;
  injured: number | null;
  criticalMedical: boolean;
  trapped: boolean;
  vulnerable: boolean;
  isolated: boolean;
  roadClaim: RoadClaim | null;
  locationHint: string | null;
  language: string;
  suggestedPriority: Priority;
  reasons: string[];
  confidence: number;
}
