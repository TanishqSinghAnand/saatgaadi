/**
 * Domain enumerations. Declared as `const` tuples so they can be used both as
 * TypeScript union types and for runtime validation (packet validation, forms).
 * The backend (services/api/app/models/enums.py) mirrors these values exactly.
 */

export const ROLES = ['CITIZEN', 'RESPONDER', 'COMMAND_CENTER', 'ADMIN'] as const;
export type Role = (typeof ROLES)[number];

/** Operational incident priority. */
export const PRIORITIES = ['P1', 'P2', 'P3'] as const;
export type Priority = (typeof PRIORITIES)[number];

/** Transport priority for packets: P0 control, P1 life-safety ... P4 media/analytics. */
export const MESSAGE_PRIORITIES = ['P0', 'P1', 'P2', 'P3', 'P4'] as const;
export type MessagePriority = (typeof MESSAGE_PRIORITIES)[number];

export const INCIDENT_TYPES = [
  'FLOOD',
  'FLOODED_ROAD',
  'FIRE',
  'ROAD_BLOCKAGE',
  'BUILDING_COLLAPSE',
  'PERSON_TRAPPED',
  'MEDICAL_EMERGENCY',
  'LANDSLIDE',
  'MISSING_PERSON',
  'INFRASTRUCTURE_DAMAGE',
  'POWER_OUTAGE',
  'WATER_SHORTAGE',
  'FOOD_SHORTAGE',
  'OTHER',
] as const;
export type IncidentType = (typeof INCIDENT_TYPES)[number];

/** Emergency categories offered on the SOS screen, mapped onto incident types. */
export const SOS_TYPES = [
  'MEDICAL',
  'FIRE',
  'FLOOD',
  'TRAPPED',
  'BUILDING_COLLAPSE',
  'LANDSLIDE',
  'OTHER',
] as const;
export type SosType = (typeof SOS_TYPES)[number];
export const SOS_TO_INCIDENT_TYPE: Record<SosType, IncidentType> = {
  MEDICAL: 'MEDICAL_EMERGENCY',
  FIRE: 'FIRE',
  FLOOD: 'FLOOD',
  TRAPPED: 'PERSON_TRAPPED',
  BUILDING_COLLAPSE: 'BUILDING_COLLAPSE',
  LANDSLIDE: 'LANDSLIDE',
  OTHER: 'OTHER',
};

export const INCIDENT_STATUSES = [
  'NEW',
  'TRIAGED',
  'ASSIGNED',
  'EN_ROUTE',
  'ON_SCENE',
  'RESOLVED',
  'CLOSED',
] as const;
export type IncidentStatus = (typeof INCIDENT_STATUSES)[number];

export const VERIFICATION_STATUSES = [
  'UNVERIFIED',
  'CORROBORATED',
  'RESPONDER_VERIFIED',
  'OFFICIAL',
  'DISPUTED',
  'FALSE_REPORT',
] as const;
export type VerificationStatus = (typeof VERIFICATION_STATUSES)[number];

/** Provenance badge shown in UIs (STALE is derived from freshness, not stored). */
export const SOURCE_BADGES = [
  'OFFICIAL',
  'RESPONDER_VERIFIED',
  'MULTIPLE_CORROBORATING',
  'CITIZEN_REPORT',
  'CONFLICTING',
  'STALE',
] as const;
export type SourceBadge = (typeof SOURCE_BADGES)[number];

export const REPORT_SOURCES = ['CITIZEN', 'RESPONDER', 'OFFICIAL', 'SENSOR', 'SIMULATION'] as const;
export type ReportSource = (typeof REPORT_SOURCES)[number];

export const CONFIDENCE_LEVELS = ['LOW', 'MEDIUM', 'HIGH'] as const;
export type ConfidenceLevel = (typeof CONFIDENCE_LEVELS)[number];

export const RESOURCE_TYPES = [
  'AMBULANCE',
  'BOAT',
  'RESCUE_TEAM',
  'FIRE_VEHICLE',
  'MEDICAL_KIT',
  'WATER',
  'FOOD',
  'GENERATOR',
  'BLANKET',
  'VOLUNTEER',
  'OTHER',
] as const;
export type ResourceType = (typeof RESOURCE_TYPES)[number];

export const RESOURCE_STATUSES = [
  'AVAILABLE',
  'RESERVED',
  'ASSIGNED',
  'EN_ROUTE',
  'ON_SCENE',
  'UNAVAILABLE',
] as const;
export type ResourceStatus = (typeof RESOURCE_STATUSES)[number];

/** Assignment (mission) lifecycle. Transitions are forward-only (see ASSIGNMENT_RANK). */
export const ASSIGNMENT_STATUSES = [
  'ASSIGNED',
  'ACCEPTED',
  'EN_ROUTE',
  'ON_SCENE',
  'RESOLVED',
  'DECLINED',
  'CANCELLED',
] as const;
export type AssignmentStatus = (typeof ASSIGNMENT_STATUSES)[number];
export const ASSIGNMENT_RANK: Record<AssignmentStatus, number> = {
  ASSIGNED: 1,
  ACCEPTED: 2,
  EN_ROUTE: 3,
  ON_SCENE: 4,
  RESOLVED: 5,
  DECLINED: 9,
  CANCELLED: 9,
};

export const RESPONDER_STATUSES = ['AVAILABLE', 'BUSY', 'OFF_DUTY'] as const;
export type ResponderStatus = (typeof RESPONDER_STATUSES)[number];

export const ALERT_SEVERITIES = ['EXTREME', 'SEVERE', 'MODERATE', 'MINOR', 'UNKNOWN'] as const;
export type AlertSeverity = (typeof ALERT_SEVERITIES)[number];
export const ALERT_URGENCIES = ['IMMEDIATE', 'EXPECTED', 'FUTURE', 'PAST', 'UNKNOWN'] as const;
export type AlertUrgency = (typeof ALERT_URGENCIES)[number];
export const ALERT_CERTAINTIES = ['OBSERVED', 'LIKELY', 'POSSIBLE', 'UNLIKELY', 'UNKNOWN'] as const;
export type AlertCertainty = (typeof ALERT_CERTAINTIES)[number];
export const ALERT_STATUSES = ['ACTIVE', 'UPDATED', 'EXPIRED', 'CANCELLED'] as const;
export type AlertStatus = (typeof ALERT_STATUSES)[number];
export const HAZARD_TYPES = [
  'FLOOD',
  'FIRE',
  'EARTHQUAKE',
  'LANDSLIDE',
  'STORM',
  'HEATWAVE',
  'CHEMICAL',
  'OTHER',
] as const;
export type HazardType = (typeof HAZARD_TYPES)[number];

export const SUPPLY_LEVELS = ['NONE', 'LOW', 'MEDIUM', 'HIGH'] as const;
export type SupplyLevel = (typeof SUPPLY_LEVELS)[number];
export const SHELTER_STATUSES = ['OPEN', 'FULL', 'CLOSED', 'UNSAFE'] as const;
export type ShelterStatus = (typeof SHELTER_STATUSES)[number];

export const ROAD_CLOSURE_STATUSES = ['CLOSED', 'UNCERTAIN', 'OPEN'] as const;
export type RoadClosureStatus = (typeof ROAD_CLOSURE_STATUSES)[number];
export const ROAD_CLAIMS = ['BLOCKED', 'OPEN'] as const;
export type RoadClaim = (typeof ROAD_CLAIMS)[number];

export const NEED_TYPES = [
  'WATER',
  'FOOD',
  'MEDICINE',
  'BABY_SUPPLIES',
  'BLOOD',
  'POWER',
  'SHELTER',
  'MEDICAL_ASSISTANCE',
  'OTHER',
] as const;
export type NeedType = (typeof NEED_TYPES)[number];
export const NEED_STATUSES = ['OPEN', 'PARTIAL', 'FULFILLED', 'CANCELLED'] as const;
export type NeedStatus = (typeof NEED_STATUSES)[number];

export const MISSING_STATUSES = [
  'MISSING',
  'SIGHTING_REPORTED',
  'POSSIBLE_MATCH',
  'VERIFIED',
  'RESOLVED',
] as const;
export type MissingStatus = (typeof MISSING_STATUSES)[number];
export const SIGHTING_STATUSES = ['REPORTED', 'POSSIBLE_MATCH', 'VERIFIED', 'REJECTED'] as const;
export type SightingStatus = (typeof SIGHTING_STATUSES)[number];

export const SAFETY_STATUSES = ['SAFE', 'NEEDS_HELP', 'UNKNOWN'] as const;
export type SafetyStatus = (typeof SAFETY_STATUSES)[number];

/** Field network state controlled by the failure simulator. */
export const FIELD_NETWORK_STATES = ['ONLINE', 'DEGRADED', 'OFFLINE'] as const;
export type FieldNetworkState = (typeof FIELD_NETWORK_STATES)[number];

/** Connectivity mode as experienced by a client. */
export const CONNECTIVITY_MODES = ['ONLINE', 'DEGRADED', 'P2P_OFFLINE', 'FULL_OFFLINE'] as const;
export type ConnectivityMode = (typeof CONNECTIVITY_MODES)[number];

export const PACKET_TYPES = [
  'SOS',
  'INCIDENT_REPORT',
  'RESPONDER_STATUS',
  'SHELTER_CHECKIN',
  'RESOURCE_UPDATE',
  'MISSING_PERSON',
  'SIGHTING',
  'SAFETY_CHECKIN',
  'NEED_REPORT',
  'MESSAGE',
  'ALERT',
  'ACK',
] as const;
export type PacketType = (typeof PACKET_TYPES)[number];

export const PACKET_STATUSES = ['CREATED', 'STORED', 'RELAYING', 'DELIVERED', 'ACKNOWLEDGED'] as const;
export type PacketStatus = (typeof PACKET_STATUSES)[number];

export const RELAY_TRANSPORTS = ['ORIGIN', 'NEARBY', 'SIMULATED_MESH', 'INTERNET', 'SMS'] as const;
export type RelayTransport = (typeof RELAY_TRANSPORTS)[number];

export const PUSH_RESULT_STATUSES = [
  'ACCEPTED',
  'ACCEPTED_LATE',
  'DUPLICATE',
  'REJECTED',
  'EXPIRED',
] as const;
export type PushResultStatus = (typeof PUSH_RESULT_STATUSES)[number];

export const INCIDENT_EVENT_TYPES = [
  'INCIDENT_CREATED',
  'REPORTED',
  'RELAYED',
  'RECEIVED',
  'REPORT_ADDED',
  'TRIAGED',
  'PRIORITY_CHANGED',
  'PRIORITY_CONFIRMED',
  'VERIFIED',
  'VERIFICATION_CHANGED',
  'CONFLICT_DETECTED',
  'RESOURCE_ASSIGNED',
  'ASSIGNMENT_DECLINED',
  'RESPONDER_ACCEPTED',
  'RESPONDER_EN_ROUTE',
  'RESPONDER_ON_SCENE',
  'RESOLVED',
  'REOPENED',
  'NOTE',
  'STALE_UPDATE_IGNORED',
] as const;
export type IncidentEventType = (typeof INCIDENT_EVENT_TYPES)[number];

export const REALTIME_EVENT_TYPES = [
  'INCIDENT_CREATED',
  'INCIDENT_UPDATED',
  'INCIDENT_VERIFIED',
  'RESOURCE_ASSIGNED',
  'RESOURCE_STATUS_UPDATED',
  'RESPONDER_STATUS_UPDATED',
  'ALERT_CREATED',
  'ALERT_UPDATED',
  'SHELTER_UPDATED',
  'SYNC_COMPLETED',
  'NETWORK_STATE_CHANGED',
  'ROAD_CLOSURE_UPDATED',
  'MISSING_PERSON_UPDATED',
  'NEED_UPDATED',
  'SIMULATION_UPDATED',
  'DEMO_RESET',
] as const;
export type RealtimeEventType = (typeof REALTIME_EVENT_TYPES)[number];

export const LANGUAGES = ['en', 'hi', 'pa'] as const;
export type Language = (typeof LANGUAGES)[number];

export function isOneOf<T extends string>(values: readonly T[], v: unknown): v is T {
  return typeof v === 'string' && (values as readonly string[]).includes(v);
}
