/**
 * Store-and-forward relay engine (protocol v1).
 *
 * The engine is transport-agnostic: the mobile app plugs in SQLite + Google Nearby
 * Connections + the HTTP sync API; tests plug in in-memory stores and a virtual
 * mesh. The rules implemented here are documented in docs/p2p-protocol.md:
 *
 *   1. receive  -> validate (schema, checksum, size, expiry)
 *   2.          -> drop if packet id already seen (dedup; prevents loops)
 *   3.          -> persist a relay copy: ttl-1, hopCount+1, relayPath += this device
 *   4. flush    -> if uplink available: upload due packets, highest priority first
 *   5.          -> on server ack: mark DELIVERED and flood an ACK packet back
 *   6.          -> otherwise forward to connected peers not already on the path
 *                  (only while ttl > 0, never media/P4 over the mesh)
 *   7.          -> failed uploads retry with exponential backoff until expiry
 */
import {
  DEFAULT_PACKET_PRIORITY,
  PRIORITY_ORDER,
  comparePackets,
  createPacket,
  relayCopy,
  validatePacket,
  type CreatePacketInput,
} from '../protocol/packet';
import type { MessagePacket, PushResult } from '../types/domain';
import type { RelayTransport } from '../types/enums';
import { backoffDelay } from './backoff';
import {
  ACTIVE_OUTBOX_STATUSES,
  DEFAULT_RELAY_CONFIG,
  type AckEntry,
  type FlushReport,
  type OutboxItem,
  type OutboxStats,
  type PeerTransport,
  type ReceiveOutcome,
  type RelayConfig,
  type RelayStore,
  type Uplink,
} from './types';

export interface RelayEngineDeps {
  deviceId: string;
  userId?: string | null;
  deviceKey?: string | null;
  store: RelayStore;
  transport?: PeerTransport | null;
  uplink?: Uplink | null;
  clock?: () => number;
  config?: Partial<RelayConfig>;
  /** Called after every persisted change so UIs can refresh. */
  onChange?: (item: OutboxItem) => void;
}

const DELIVERED_STATUSES = new Set(['ACCEPTED', 'ACCEPTED_LATE', 'DUPLICATE']);

export class RelayEngine {
  readonly deviceId: string;
  private userId: string | null;
  private deviceKey: string | null;
  private readonly store: RelayStore;
  private transport: PeerTransport | null;
  private uplink: Uplink | null;
  private readonly clock: () => number;
  private config: RelayConfig;
  private readonly onChange?: (item: OutboxItem) => void;
  private flushing: Promise<FlushReport> | null = null;

  constructor(deps: RelayEngineDeps) {
    this.deviceId = deps.deviceId;
    this.userId = deps.userId ?? null;
    this.deviceKey = deps.deviceKey ?? null;
    this.store = deps.store;
    this.transport = deps.transport ?? null;
    this.uplink = deps.uplink ?? null;
    this.clock = deps.clock ?? (() => Date.now());
    this.config = { ...DEFAULT_RELAY_CONFIG, ...deps.config };
    this.onChange = deps.onChange;
  }

  setIdentity(userId: string | null, deviceKey: string | null): void {
    this.userId = userId;
    this.deviceKey = deviceKey;
  }
  setTransport(t: PeerTransport | null): void {
    this.transport = t;
  }
  setUplink(u: Uplink | null): void {
    this.uplink = u;
  }
  setConfig(c: Partial<RelayConfig>): void {
    this.config = { ...this.config, ...c };
  }
  getConfig(): RelayConfig {
    return this.config;
  }

  private async save(item: OutboxItem): Promise<OutboxItem> {
    item.updatedAt = this.clock();
    await this.store.put(item);
    this.onChange?.(item);
    return item;
  }

  private newItem(
    packet: MessagePacket,
    origin: OutboxItem['origin'],
    receivedFrom: string | null,
  ): OutboxItem {
    const now = this.clock();
    return {
      id: packet.id,
      packet,
      origin,
      status: 'QUEUED',
      attempts: 0,
      nextAttemptAt: now,
      lastAttemptAt: null,
      lastError: null,
      sentToPeers: receivedFrom ? [receivedFrom] : [],
      receivedFrom,
      deliveredAt: null,
      deliveredVia: null,
      serverStatus: null,
      incidentId: null,
      reportId: null,
      acknowledgedAt: null,
      createdAt: now,
      updatedAt: now,
    };
  }

  /**
   * Create a packet on this device. It is persisted (STORED LOCALLY) before any
   * network activity, so an emergency message survives app restarts and outages.
   */
  async createLocal(input: Omit<CreatePacketInput, 'deviceId' | 'deviceKey' | 'now'>): Promise<OutboxItem> {
    const now = this.clock();
    const packet = createPacket({
      ...input,
      userId: input.userId ?? this.userId,
      deviceId: this.deviceId,
      deviceKey: this.deviceKey,
      now,
    });
    packet.lastKnownStatus = 'STORED';
    await this.store.markSeen(packet.id, now);
    return this.save(this.newItem(packet, 'LOCAL', null));
  }

  /** Handle a payload received from a nearby peer. Never throws on bad input. */
  async receive(
    raw: unknown,
    fromDeviceId: string,
    transport: RelayTransport = 'NEARBY',
  ): Promise<ReceiveOutcome> {
    const now = this.clock();
    const v = validatePacket(raw, now);
    if (!v.ok) {
      if (v.code === 'EXPIRED') {
        const id = typeof raw === 'string' ? safeId(raw) : ((raw as { id?: string })?.id ?? null);
        return { outcome: 'EXPIRED', packetId: id };
      }
      return { outcome: 'INVALID', code: v.code, message: v.message };
    }
    const packet = v.packet;
    if (await this.store.hasSeen(packet.id)) return { outcome: 'DUPLICATE', packetId: packet.id };
    await this.store.markSeen(packet.id, now);

    const copy = relayCopy(packet, this.deviceId, transport, now);
    const item = this.newItem(copy, 'RELAY', fromDeviceId);

    if (packet.type === 'ACK') {
      const acks = Array.isArray(packet.payload.acks) ? (packet.payload.acks as AckEntry[]) : [];
      const applied = await this.applyAcks(acks, 'RELAY');
      // Keep flooding the ACK so the origin device learns about delivery.
      const saved = copy.ttl > 0 ? await this.save(item) : null;
      return { outcome: 'ACK_APPLIED', applied, item: saved };
    }
    return { outcome: 'ACCEPTED', item: await this.save(item) };
  }

  /**
   * Mark packets as delivered. Unknown ids are recorded as "seen" so a late copy
   * arriving from a slow peer is treated as a duplicate instead of being relayed again.
   */
  async applyAcks(acks: AckEntry[], via: 'INTERNET' | 'RELAY'): Promise<number> {
    const now = this.clock();
    let applied = 0;
    for (const ack of acks) {
      if (!ack || typeof ack.packetId !== 'string') continue;
      const item = await this.store.get(ack.packetId);
      if (!item) {
        await this.store.markSeen(ack.packetId, now);
        continue;
      }
      if (item.status === 'DELIVERED' || item.status === 'ACKNOWLEDGED') continue;
      if (!DELIVERED_STATUSES.has(ack.status)) {
        if (ack.status === 'REJECTED') {
          item.status = 'FAILED';
          item.lastError = 'rejected by server';
          item.serverStatus = 'REJECTED';
          await this.save(item);
          applied++;
        }
        continue;
      }
      item.status = 'DELIVERED';
      item.serverStatus = ack.status;
      item.deliveredAt = Date.parse(ack.ackedAt) || now;
      item.deliveredVia = via;
      item.incidentId = ack.incidentId ?? item.incidentId;
      item.reportId = ack.reportId ?? item.reportId;
      item.packet = { ...item.packet, lastKnownStatus: 'DELIVERED' };
      await this.save(item);
      applied++;
    }
    return applied;
  }

  /** Operator-level acknowledgement learnt from a sync pull. */
  async markAcknowledged(packetId: string, at: number, incidentId?: string | null): Promise<boolean> {
    const item = await this.store.get(packetId);
    if (!item || item.status === 'ACKNOWLEDGED') return false;
    item.status = 'ACKNOWLEDGED';
    item.acknowledgedAt = at;
    item.deliveredAt = item.deliveredAt ?? at;
    item.incidentId = incidentId ?? item.incidentId;
    item.packet = { ...item.packet, lastKnownStatus: 'ACKNOWLEDGED' };
    await this.save(item);
    return true;
  }

  /** Serialise concurrent flushes (timers, connectivity changes, UI actions). */
  flush(): Promise<FlushReport> {
    if (!this.flushing) {
      this.flushing = this.doFlush().finally(() => {
        this.flushing = null;
      });
    }
    return this.flushing;
  }

  private async doFlush(): Promise<FlushReport> {
    const now = this.clock();
    const report: FlushReport = {
      uplinkAttempted: false,
      uplinkOk: false,
      uplinkError: null,
      uploaded: 0,
      delivered: 0,
      rejected: 0,
      forwarded: 0,
      expired: 0,
      ackPacketId: null,
    };
    let active = await this.store.list(ACTIVE_OUTBOX_STATUSES);

    // Expiry: stop retrying anything past its expiresAt.
    for (const item of active) {
      if (Date.parse(item.packet.expiresAt) < now) {
        item.status = 'EXPIRED';
        item.lastError = 'expired before delivery';
        await this.save(item);
        report.expired++;
      }
    }
    active = active.filter((i) => i.status !== 'EXPIRED');

    // 1) Uplink (this device may be the gateway for packets it carries).
    if (this.uplink?.isAvailable()) {
      const due = active
        .filter((i) => i.packet.type !== 'ACK' && i.nextAttemptAt <= now)
        .filter((i) => !(this.config.lowPower && i.packet.priority === 'P4'))
        .sort((a, b) => comparePackets(a.packet, b.packet))
        .slice(0, this.config.maxBatch);
      if (due.length > 0) {
        report.uplinkAttempted = true;
        try {
          const results = await this.uplink.push(due.map((i) => stripForUpload(i.packet)));
          report.uplinkOk = true;
          report.uploaded = due.length;
          const byId = new Map<string, PushResult>(results.map((r) => [r.packetId, r]));
          const ackEntries: AckEntry[] = [];
          for (const item of due) {
            item.attempts++;
            item.lastAttemptAt = now;
            const r = byId.get(item.id);
            if (!r) {
              item.lastError = 'no result returned for packet';
              item.nextAttemptAt = now + this.delay(item);
              await this.save(item);
              continue;
            }
            item.serverStatus = r.status;
            if (DELIVERED_STATUSES.has(r.status)) {
              item.status = 'DELIVERED';
              item.deliveredAt = Date.parse(r.ackedAt) || now;
              item.deliveredVia = 'INTERNET';
              item.incidentId = r.incidentId ?? null;
              item.reportId = r.reportId ?? null;
              item.lastError = null;
              item.packet = { ...item.packet, lastKnownStatus: 'DELIVERED' };
              report.delivered++;
              if (item.origin === 'RELAY' || item.sentToPeers.length > 0) {
                ackEntries.push({
                  packetId: item.id,
                  status: r.status,
                  incidentId: r.incidentId ?? null,
                  reportId: r.reportId ?? null,
                  ackedAt: r.ackedAt,
                });
              }
            } else if (r.status === 'EXPIRED') {
              item.status = 'EXPIRED';
              item.lastError = r.reason ?? 'server reported packet expired';
            } else {
              item.status = 'FAILED';
              item.lastError = r.reason ?? 'rejected by server';
              report.rejected++;
            }
            await this.save(item);
          }
          if (ackEntries.length > 0) {
            const ack = await this.createLocal({
              type: 'ACK',
              payload: { acks: ackEntries },
              priority: 'P0',
            });
            report.ackPacketId = ack.id;
          }
        } catch (err) {
          report.uplinkError = describeError(err);
          for (const item of due) {
            item.attempts++;
            item.lastAttemptAt = now;
            item.lastError = report.uplinkError;
            item.nextAttemptAt = now + this.delay(item);
            await this.save(item);
          }
        }
      }
    }

    // 2) Peer forwarding for everything still undelivered (plus ACK floods).
    const peers = this.transport?.connectedPeers() ?? [];
    if (peers.length > 0) {
      const pending = (await this.store.list(ACTIVE_OUTBOX_STATUSES))
        .filter((i) => i.packet.ttl > 0)
        .filter((i) => PRIORITY_ORDER[i.packet.priority] <= PRIORITY_ORDER[this.config.meshMaxPriority])
        .sort((a, b) => comparePackets(a.packet, b.packet));
      for (const item of pending) {
        const onPath = new Set(item.packet.relayPath.map((h) => h.deviceId));
        let changed = false;
        for (const peer of peers) {
          if (item.sentToPeers.includes(peer.deviceId) || onPath.has(peer.deviceId)) continue;
          try {
            await this.transport!.send(peer.endpointId, JSON.stringify(item.packet));
            item.sentToPeers = [...item.sentToPeers, peer.deviceId];
            changed = true;
            report.forwarded++;
          } catch (err) {
            item.lastError = `peer ${peer.deviceId}: ${describeError(err)}`;
          }
        }
        if (changed) {
          if (item.packet.type === 'ACK') {
            // ACKs are fire-and-forget floods; keep them in QUEUED so new peers still get them.
          } else {
            item.status = 'RELAYED';
            item.packet = { ...item.packet, lastKnownStatus: 'RELAYING' };
          }
          await this.save(item);
        }
      }
    }
    return report;
  }

  private delay(item: OutboxItem): number {
    return backoffDelay(item.attempts, {
      baseMs: this.config.backoffBaseMs,
      maxMs: this.config.backoffMaxMs,
      priority: item.packet.priority,
      lowPower: this.config.lowPower,
      lowPowerMultiplier: this.config.lowPowerMultiplier,
      seed: item.id,
    });
  }

  /** Force an immediate retry of queued items (e.g. connectivity just came back). */
  async retryNow(): Promise<void> {
    const now = this.clock();
    for (const item of await this.store.list(ACTIVE_OUTBOX_STATUSES)) {
      if (item.nextAttemptAt > now) {
        item.nextAttemptAt = now;
        await this.save(item);
      }
    }
  }

  async stats(): Promise<OutboxStats> {
    const all = await this.store.list();
    const s: OutboxStats = {
      queued: 0,
      relaying: 0,
      synced: 0,
      acknowledged: 0,
      failed: 0,
      expired: 0,
      carryingForOthers: 0,
      relayedForOthers: 0,
      gatewayUploads: 0,
      ackPackets: 0,
      oldestQueuedAt: null,
    };
    for (const i of all) {
      if (i.packet.type === 'ACK') {
        s.ackPackets++;
        continue;
      }
      if (i.origin === 'RELAY') {
        s.relayedForOthers++;
        if (i.status === 'QUEUED' || i.status === 'RELAYED') s.carryingForOthers++;
        if (i.status === 'DELIVERED' && i.deliveredVia === 'INTERNET') s.gatewayUploads++;
        continue;
      }
      switch (i.status) {
        case 'QUEUED':
          s.queued++;
          s.oldestQueuedAt = Math.min(s.oldestQueuedAt ?? i.createdAt, i.createdAt);
          break;
        case 'RELAYED':
          s.relaying++;
          s.oldestQueuedAt = Math.min(s.oldestQueuedAt ?? i.createdAt, i.createdAt);
          break;
        case 'DELIVERED':
          s.synced++;
          break;
        case 'ACKNOWLEDGED':
          s.synced++;
          s.acknowledged++;
          break;
        case 'FAILED':
          s.failed++;
          break;
        case 'EXPIRED':
          s.expired++;
          break;
      }
    }
    return s;
  }
}

/** The relay path is informative for the server; nothing to strip today, kept as an explicit hook. */
function stripForUpload(p: MessagePacket): MessagePacket {
  return p;
}

function safeId(raw: string): string | null {
  try {
    const v = JSON.parse(raw) as { id?: unknown };
    return typeof v.id === 'string' ? v.id : null;
  } catch {
    return null;
  }
}

export function describeError(err: unknown): string {
  if (err instanceof Error) return err.message;
  return String(err);
}

/** Map a local outbox item onto the user-facing SOS delivery states. */
export function displayStatus(
  item: Pick<OutboxItem, 'status'>,
): 'STORED LOCALLY' | 'RELAYING' | 'DELIVERED' | 'ACKNOWLEDGED' | 'FAILED' | 'EXPIRED' {
  switch (item.status) {
    case 'QUEUED':
      return 'STORED LOCALLY';
    case 'RELAYED':
      return 'RELAYING';
    default:
      return item.status;
  }
}

export { DEFAULT_PACKET_PRIORITY };
