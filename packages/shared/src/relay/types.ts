import type { MessagePacket, PushResult } from '../types/domain';
import type { MessagePriority, PushResultStatus, RelayTransport } from '../types/enums';

/**
 * Local lifecycle of a packet held by a device.
 *  QUEUED        stored locally, not yet handed to anyone
 *  RELAYED       handed to >= 1 nearby peer, no server acknowledgement yet
 *  DELIVERED     the server acknowledged receipt (directly or via an ACK relayed back)
 *  ACKNOWLEDGED  an operator acknowledged the resulting incident (from sync pull)
 *  FAILED        permanently rejected by the server (invalid) - never retried
 *  EXPIRED       passed its expiry without delivery - retries stopped
 */
export type OutboxStatus = 'QUEUED' | 'RELAYED' | 'DELIVERED' | 'ACKNOWLEDGED' | 'FAILED' | 'EXPIRED';
export const ACTIVE_OUTBOX_STATUSES: OutboxStatus[] = ['QUEUED', 'RELAYED'];

export interface OutboxItem {
  id: string;
  packet: MessagePacket;
  /** LOCAL = created on this device; RELAY = carried on behalf of another device. */
  origin: 'LOCAL' | 'RELAY';
  status: OutboxStatus;
  attempts: number;
  nextAttemptAt: number;
  lastAttemptAt: number | null;
  lastError: string | null;
  /** Stable device ids this packet has been forwarded to (never re-sent to them). */
  sentToPeers: string[];
  receivedFrom: string | null;
  deliveredAt: number | null;
  /** INTERNET = this device uploaded it; RELAY = learnt of delivery from an ACK packet. */
  deliveredVia: 'INTERNET' | 'RELAY' | null;
  serverStatus: PushResultStatus | null;
  incidentId: string | null;
  reportId: string | null;
  acknowledgedAt: number | null;
  createdAt: number;
  updatedAt: number;
}

export interface RelayStore {
  hasSeen(packetId: string): Promise<boolean>;
  markSeen(packetId: string, at: number): Promise<void>;
  get(packetId: string): Promise<OutboxItem | null>;
  put(item: OutboxItem): Promise<void>;
  list(statuses?: OutboxStatus[]): Promise<OutboxItem[]>;
  /** Optional housekeeping: forget seen ids older than `before` (epoch ms). */
  pruneSeen?(before: number): Promise<void>;
}

export interface PeerInfo {
  /** Transport-level endpoint id (Nearby endpointId); may change across reconnects. */
  endpointId: string;
  /** Stable application device id learnt from the endpoint name / handshake. */
  deviceId: string;
}

export interface PeerTransport {
  connectedPeers(): PeerInfo[];
  send(endpointId: string, data: string): Promise<void>;
}

export interface Uplink {
  /** Cheap check - whether an upload attempt is worth making right now. */
  isAvailable(): boolean;
  /** Push a batch. Must throw on transport failure (timeout, refused, 5xx, simulated outage). */
  push(packets: MessagePacket[]): Promise<PushResult[]>;
}

export interface RelayConfig {
  backoffBaseMs: number;
  backoffMaxMs: number;
  maxBatch: number;
  lowPower: boolean;
  /** Multiplier applied to retry delays of non-critical packets in low-power mode. */
  lowPowerMultiplier: number;
  /** P4 (media / analytics) never travels over the mesh. */
  meshMaxPriority: MessagePriority;
}

export const DEFAULT_RELAY_CONFIG: RelayConfig = {
  backoffBaseMs: 2_000,
  backoffMaxMs: 5 * 60_000,
  maxBatch: 25,
  lowPower: false,
  lowPowerMultiplier: 3,
  meshMaxPriority: 'P3',
};

export type ReceiveOutcome =
  | { outcome: 'ACCEPTED'; item: OutboxItem }
  | { outcome: 'ACK_APPLIED'; applied: number; item: OutboxItem | null }
  | { outcome: 'DUPLICATE'; packetId: string }
  | { outcome: 'INVALID'; code: string; message: string }
  | { outcome: 'EXPIRED'; packetId: string | null };

export interface FlushReport {
  uplinkAttempted: boolean;
  uplinkOk: boolean;
  uplinkError: string | null;
  uploaded: number;
  delivered: number;
  rejected: number;
  forwarded: number;
  expired: number;
  ackPacketId: string | null;
}

export interface OutboxStats {
  queued: number;
  relaying: number;
  synced: number;
  acknowledged: number;
  failed: number;
  expired: number;
  carryingForOthers: number;
  relayedForOthers: number;
  gatewayUploads: number;
  ackPackets: number;
  oldestQueuedAt: number | null;
}

export interface AckEntry {
  packetId: string;
  status: PushResultStatus;
  incidentId?: string | null;
  reportId?: string | null;
  ackedAt: string;
}

export type RelayTransportName = RelayTransport;
