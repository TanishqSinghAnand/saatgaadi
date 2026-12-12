/**
 * Store-and-forward packet construction and validation (protocol v1).
 * See docs/p2p-protocol.md for the wire format and relay rules.
 */
import type { MessagePacket, RelayHop } from '../types/domain';
import type { PacketStatus, RelayTransport } from '../types/enums';
import {
  MESSAGE_PRIORITIES,
  PACKET_STATUSES,
  PACKET_TYPES,
  RELAY_TRANSPORTS,
  isOneOf,
  type MessagePriority,
  type PacketType,
} from '../types/enums';
import { canonicalJson } from './canonical';
import { hmacSha256Hex, sha256Hex, utf8Encode } from './sha256';

export const PROTOCOL_VERSION = 1 as const;
/** Hard ceiling for a serialized packet (Nearby BYTES payloads are limited to 32 KiB). */
export const MAX_PACKET_BYTES = 16 * 1024;
export const MAX_TTL = 16;
export const MAX_RELAY_PATH = 32;

export const DEFAULT_TTL: Record<MessagePriority, number> = { P0: 10, P1: 8, P2: 6, P3: 4, P4: 2 };
/** How long relays keep retrying a packet before giving up. */
export const DEFAULT_EXPIRY_MS: Record<MessagePriority, number> = {
  P0: 6 * 3600_000,
  P1: 72 * 3600_000,
  P2: 24 * 3600_000,
  P3: 12 * 3600_000,
  P4: 6 * 3600_000,
};
export const DEFAULT_PACKET_PRIORITY: Record<PacketType, MessagePriority> = {
  SOS: 'P1',
  ALERT: 'P1',
  INCIDENT_REPORT: 'P3',
  RESPONDER_STATUS: 'P2',
  RESOURCE_UPDATE: 'P2',
  MISSING_PERSON: 'P2',
  SIGHTING: 'P2',
  SAFETY_CHECKIN: 'P2',
  MESSAGE: 'P2',
  SHELTER_CHECKIN: 'P3',
  NEED_REPORT: 'P3',
  ACK: 'P0',
};
const ID_PREFIX: Record<PacketType, string> = {
  SOS: 'SOS',
  INCIDENT_REPORT: 'RPT',
  RESPONDER_STATUS: 'RSP',
  SHELTER_CHECKIN: 'SHC',
  RESOURCE_UPDATE: 'RES',
  MISSING_PERSON: 'MPR',
  SIGHTING: 'SGT',
  SAFETY_CHECKIN: 'SAF',
  NEED_REPORT: 'NED',
  MESSAGE: 'MSG',
  ALERT: 'ALT',
  ACK: 'ACK',
};
const ID_RE = /^[A-Z]{2,4}-[A-Za-z0-9_.:-]{4,96}$/;

let idCounter = 0;
export function newPacketId(type: PacketType, deviceId: string, now: number = Date.now()): string {
  idCounter = (idCounter + 1) % 1296;
  const dev = deviceId.replace(/[^A-Za-z0-9]/g, '').slice(-6) || 'dev';
  const rand = Math.floor(Math.random() * 36 ** 4)
    .toString(36)
    .padStart(4, '0');
  return `${ID_PREFIX[type]}-${dev}-${now.toString(36)}${idCounter.toString(36).padStart(2, '0')}-${rand}`;
}

/** Fields covered by the checksum - everything except relay bookkeeping. */
export function checksumBody(
  p: Omit<MessagePacket, 'checksum' | 'signature' | 'ttl' | 'hopCount' | 'relayPath' | 'lastKnownStatus'>,
) {
  return {
    protocol: p.protocol,
    id: p.id,
    type: p.type,
    sourceDeviceId: p.sourceDeviceId,
    sourceUserId: p.sourceUserId,
    createdAt: p.createdAt,
    updatedAt: p.updatedAt,
    expiresAt: p.expiresAt,
    latitude: p.latitude,
    longitude: p.longitude,
    priority: p.priority,
    version: p.version,
    payload: p.payload,
  };
}

export function computeChecksum(p: Parameters<typeof checksumBody>[0]): string {
  return sha256Hex(canonicalJson(checksumBody(p)));
}

export function signChecksum(deviceKey: string, checksum: string): string {
  return hmacSha256Hex(deviceKey, checksum);
}

export interface CreatePacketInput {
  type: PacketType;
  deviceId: string;
  userId?: string | null;
  payload: Record<string, unknown>;
  priority?: MessagePriority;
  latitude?: number | null;
  longitude?: number | null;
  version?: number;
  ttl?: number;
  now?: number;
  id?: string;
  /** Device key issued by the server at registration; enables origin verification through relays. */
  deviceKey?: string | null;
}

const round6 = (v: number | null | undefined) => (v == null ? null : Math.round(v * 1e6) / 1e6);

export function createPacket(input: CreatePacketInput): MessagePacket {
  const now = input.now ?? Date.now();
  const priority = input.priority ?? DEFAULT_PACKET_PRIORITY[input.type];
  const iso = new Date(now).toISOString();
  const base = {
    protocol: PROTOCOL_VERSION,
    id: input.id ?? newPacketId(input.type, input.deviceId, now),
    type: input.type,
    sourceDeviceId: input.deviceId,
    sourceUserId: input.userId ?? null,
    createdAt: iso,
    updatedAt: iso,
    expiresAt: new Date(now + DEFAULT_EXPIRY_MS[priority]).toISOString(),
    latitude: round6(input.latitude),
    longitude: round6(input.longitude),
    priority,
    version: input.version ?? 1,
    payload: input.payload,
  };
  const checksum = computeChecksum(base);
  return {
    ...base,
    checksum,
    signature: input.deviceKey ? signChecksum(input.deviceKey, checksum) : null,
    ttl: Math.min(input.ttl ?? DEFAULT_TTL[priority], MAX_TTL),
    hopCount: 0,
    relayPath: [{ deviceId: input.deviceId, at: iso, transport: 'ORIGIN' }],
    lastKnownStatus: 'CREATED',
  };
}

export function packetByteSize(p: MessagePacket): number {
  return utf8Encode(JSON.stringify(p)).length;
}

export type PacketValidationCode =
  'INVALID_JSON' | 'INVALID_SCHEMA' | 'UNSUPPORTED_PROTOCOL' | 'INVALID_CHECKSUM' | 'TOO_LARGE' | 'EXPIRED';

export type PacketValidation =
  { ok: true; packet: MessagePacket } | { ok: false; code: PacketValidationCode; message: string };

const fail = (code: PacketValidationCode, message: string): PacketValidation => ({
  ok: false,
  code,
  message,
});
const isIso = (v: unknown): v is string => typeof v === 'string' && !Number.isNaN(Date.parse(v));
const isInt = (v: unknown, min: number, max: number): v is number =>
  typeof v === 'number' && Number.isInteger(v) && v >= min && v <= max;

/**
 * Validate an untrusted packet (from a peer or the network). Relays must call this
 * before persisting anything. `now` enables the expiry check; pass `null` to skip it
 * (the server accepts late packets and flags them instead of dropping evidence).
 */
export function validatePacket(input: unknown, now: number | null = Date.now()): PacketValidation {
  let obj: unknown = input;
  if (typeof input === 'string') {
    if (utf8Encode(input).length > MAX_PACKET_BYTES) return fail('TOO_LARGE', 'packet exceeds size limit');
    try {
      obj = JSON.parse(input);
    } catch {
      return fail('INVALID_JSON', 'packet is not valid JSON');
    }
  }
  if (!obj || typeof obj !== 'object' || Array.isArray(obj))
    return fail('INVALID_SCHEMA', 'packet must be an object');
  const p = obj as Record<string, unknown>;
  if (p.protocol !== PROTOCOL_VERSION)
    return fail('UNSUPPORTED_PROTOCOL', `unsupported protocol ${String(p.protocol)}`);
  if (typeof p.id !== 'string' || !ID_RE.test(p.id)) return fail('INVALID_SCHEMA', 'invalid id');
  if (!isOneOf(PACKET_TYPES, p.type)) return fail('INVALID_SCHEMA', 'invalid type');
  if (typeof p.sourceDeviceId !== 'string' || p.sourceDeviceId.length < 1 || p.sourceDeviceId.length > 128)
    return fail('INVALID_SCHEMA', 'invalid sourceDeviceId');
  if (p.sourceUserId !== null && typeof p.sourceUserId !== 'string')
    return fail('INVALID_SCHEMA', 'invalid sourceUserId');
  if (!isIso(p.createdAt) || !isIso(p.updatedAt) || !isIso(p.expiresAt))
    return fail('INVALID_SCHEMA', 'invalid timestamps');
  if (p.latitude !== null && !(typeof p.latitude === 'number' && p.latitude >= -90 && p.latitude <= 90))
    return fail('INVALID_SCHEMA', 'latitude out of range');
  if (p.longitude !== null && !(typeof p.longitude === 'number' && p.longitude >= -180 && p.longitude <= 180))
    return fail('INVALID_SCHEMA', 'longitude out of range');
  if (!isOneOf(MESSAGE_PRIORITIES, p.priority)) return fail('INVALID_SCHEMA', 'invalid priority');
  if (!isInt(p.version, 1, 1_000_000)) return fail('INVALID_SCHEMA', 'invalid version');
  if (!p.payload || typeof p.payload !== 'object' || Array.isArray(p.payload))
    return fail('INVALID_SCHEMA', 'invalid payload');
  if (typeof p.checksum !== 'string' || !/^[0-9a-f]{64}$/.test(p.checksum))
    return fail('INVALID_SCHEMA', 'invalid checksum');
  if (p.signature !== null && (typeof p.signature !== 'string' || !/^[0-9a-f]{64}$/.test(p.signature)))
    return fail('INVALID_SCHEMA', 'invalid signature');
  if (!isInt(p.ttl, 0, MAX_TTL)) return fail('INVALID_SCHEMA', 'invalid ttl');
  if (!isInt(p.hopCount, 0, MAX_RELAY_PATH)) return fail('INVALID_SCHEMA', 'invalid hopCount');
  if (!Array.isArray(p.relayPath) || p.relayPath.length === 0 || p.relayPath.length > MAX_RELAY_PATH)
    return fail('INVALID_SCHEMA', 'invalid relayPath');
  for (const hop of p.relayPath as unknown[]) {
    const h = hop as Record<string, unknown>;
    if (!h || typeof h.deviceId !== 'string' || !isIso(h.at) || !isOneOf(RELAY_TRANSPORTS, h.transport))
      return fail('INVALID_SCHEMA', 'invalid relay hop');
  }
  if (!isOneOf(PACKET_STATUSES, p.lastKnownStatus)) return fail('INVALID_SCHEMA', 'invalid lastKnownStatus');
  const packet = p as unknown as MessagePacket;
  if (packetByteSize(packet) > MAX_PACKET_BYTES) return fail('TOO_LARGE', 'packet exceeds size limit');
  if (computeChecksum(packet) !== packet.checksum)
    return fail('INVALID_CHECKSUM', 'checksum mismatch (corrupted or tampered)');
  if (now !== null && Date.parse(packet.expiresAt) < now) return fail('EXPIRED', 'packet expired');
  return { ok: true, packet };
}

/**
 * Produce the copy a relay stores after accepting a packet: TTL decremented,
 * hop count incremented and this device appended to the relay path.
 */
export function relayCopy(
  packet: MessagePacket,
  relayDeviceId: string,
  transport: RelayTransport,
  now: number = Date.now(),
): MessagePacket {
  const hop: RelayHop = { deviceId: relayDeviceId, at: new Date(now).toISOString(), transport };
  return {
    ...packet,
    ttl: Math.max(0, packet.ttl - 1),
    hopCount: packet.hopCount + 1,
    relayPath: [...packet.relayPath, hop].slice(-MAX_RELAY_PATH),
    lastKnownStatus: 'RELAYING' satisfies PacketStatus,
  };
}

export const PRIORITY_ORDER: Record<MessagePriority, number> = { P0: 0, P1: 1, P2: 2, P3: 3, P4: 4 };

/** Sort comparator: highest transport priority first, then oldest first. */
export function comparePackets(a: MessagePacket, b: MessagePacket): number {
  return (
    PRIORITY_ORDER[a.priority] - PRIORITY_ORDER[b.priority] ||
    Date.parse(a.createdAt) - Date.parse(b.createdAt)
  );
}
