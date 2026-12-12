import { beforeEach, describe, expect, it } from 'vitest';
import {
  MemoryRelayStore,
  RelayEngine,
  backoffDelay,
  createPacket,
  displayStatus,
  validatePacket,
  type MessagePacket,
  type PeerTransport,
  type PushResult,
  type Uplink,
} from '../src';

/** Fake server with idempotent ingestion keyed by packet id. */
class FakeServer {
  received = new Map<string, MessagePacket>();
  pushes: string[][] = [];
  push(packets: MessagePacket[], now: number): PushResult[] {
    this.pushes.push(packets.map((p) => p.id));
    return packets.map((p) => {
      const v = validatePacket(p, null);
      if (!v.ok)
        return { packetId: p.id, status: 'REJECTED', reason: v.code, ackedAt: new Date(now).toISOString() };
      const dup = this.received.has(p.id);
      if (!dup) this.received.set(p.id, p);
      return {
        packetId: p.id,
        status: dup ? 'DUPLICATE' : 'ACCEPTED',
        incidentId: 'INC-0001',
        reportId: `R-${p.id}`,
        ackedAt: new Date(now).toISOString(),
      };
    });
  }
}

/** Virtual mesh: devices + undirected radio links + per-device internet flag. */
class Mesh {
  clock = Date.parse('2026-09-30T08:00:00Z');
  server = new FakeServer();
  devices = new Map<string, RelayEngine>();
  links = new Map<string, Set<string>>();
  internet = new Map<string, boolean>();
  failNextPush = new Set<string>();
  sent: { from: string; to: string; id: string }[] = [];

  add(id: string, online = false) {
    const store = new MemoryRelayStore();
    this.links.set(id, new Set());
    this.internet.set(id, online);
    const transport: PeerTransport = {
      connectedPeers: () =>
        [...(this.links.get(id) ?? [])].map((d) => ({ endpointId: `ep-${d}`, deviceId: d })),
      send: async (endpointId, data) => {
        const to = endpointId.slice(3);
        this.sent.push({ from: id, to, id: JSON.parse(data).id });
        await this.devices.get(to)!.receive(data, id, 'NEARBY');
      },
    };
    const uplink: Uplink = {
      isAvailable: () => this.internet.get(id) === true,
      push: async (packets) => {
        if (this.failNextPush.delete(id)) throw new Error('connection refused');
        return this.server.push(packets, this.clock);
      },
    };
    const engine = new RelayEngine({ deviceId: id, store, transport, uplink, clock: () => this.clock });
    this.devices.set(id, engine);
    return engine;
  }
  link(a: string, b: string) {
    this.links.get(a)!.add(b);
    this.links.get(b)!.add(a);
  }
  unlink(a: string, b: string) {
    this.links.get(a)!.delete(b);
    this.links.get(b)!.delete(a);
  }
  dev(id: string) {
    return this.devices.get(id)!;
  }
  /** Flush every device once (one "radio round"). */
  async round() {
    for (const e of this.devices.values()) await e.flush();
  }
}

let mesh: Mesh;
beforeEach(() => {
  mesh = new Mesh();
});

describe('offline queue', () => {
  it('stores an SOS locally before any network activity and survives failed uploads', async () => {
    const a = mesh.add('A', false);
    const item = await a.createLocal({
      type: 'SOS',
      payload: { people: 4 },
      latitude: 30.7,
      longitude: 76.8,
    });
    expect(item.status).toBe('QUEUED');
    expect(displayStatus(item)).toBe('STORED LOCALLY');
    expect(item.packet.lastKnownStatus).toBe('STORED');
    const r = await a.flush();
    expect(r.uplinkAttempted).toBe(false);
    expect((await a.stats()).queued).toBe(1);
  });

  it('retries with exponential backoff and never marks delivered without an ack', async () => {
    const a = mesh.add('A', true);
    const item = await a.createLocal({ type: 'SOS', payload: {} });
    mesh.failNextPush.add('A');
    const r1 = await a.flush();
    expect(r1.uplinkError).toBe('connection refused');
    const after = await a.stats();
    expect(after.synced).toBe(0);
    expect(after.queued).toBe(1);
    // not due yet -> no attempt
    mesh.clock += 500;
    expect((await a.flush()).uplinkAttempted).toBe(false);
    mesh.clock += 5_000;
    const r3 = await a.flush();
    expect(r3.uplinkOk).toBe(true);
    expect(r3.delivered).toBe(1);
    const s = await a.stats();
    expect(s.synced).toBe(1);
    expect(mesh.server.received.has(item.id)).toBe(true);
  });

  it('backoff grows exponentially, is capped, and low-power only slows non-critical traffic', () => {
    const o = {
      baseMs: 2000,
      maxMs: 300_000,
      lowPower: false,
      lowPowerMultiplier: 3,
      seed: 'x',
      priority: 'P3' as const,
    };
    const d1 = backoffDelay(1, o);
    const d3 = backoffDelay(3, o);
    expect(d1).toBeGreaterThanOrEqual(1600);
    expect(d1).toBeLessThanOrEqual(2400);
    expect(d3).toBeGreaterThan(d1 * 2.5);
    expect(backoffDelay(30, o)).toBeLessThanOrEqual(300_000 * 1.2);
    expect(backoffDelay(2, { ...o, lowPower: true })).toBeGreaterThan(backoffDelay(2, o) * 2);
    expect(backoffDelay(2, { ...o, lowPower: true, priority: 'P1' })).toBe(
      backoffDelay(2, { ...o, priority: 'P1' }),
    );
  });

  it('uploads highest priority first when bandwidth is constrained', async () => {
    const a = mesh.add('A', true);
    a.setConfig({ maxBatch: 2 });
    await a.createLocal({ type: 'NEED_REPORT', payload: {} }); // P3
    mesh.clock += 1;
    await a.createLocal({ type: 'RESPONDER_STATUS', payload: {} }); // P2
    mesh.clock += 1;
    const sos = await a.createLocal({ type: 'SOS', payload: {} }); // P1
    await a.flush();
    expect(mesh.server.pushes[0]![0]).toBe(sos.id);
    expect(mesh.server.pushes[0]).toHaveLength(2);
  });

  it('defers media (P4) in low-power mode but still sends SOS', async () => {
    const a = mesh.add('A', true);
    a.setConfig({ lowPower: true });
    await a.createLocal({ type: 'MESSAGE', payload: { media: 'photo.jpg' }, priority: 'P4' });
    await a.createLocal({ type: 'SOS', payload: {} });
    await a.flush();
    expect(mesh.server.received.size).toBe(1);
    expect((await a.stats()).queued).toBe(1);
  });

  it('expires packets after their expiry and stops retrying', async () => {
    const a = mesh.add('A', false);
    const item = await a.createLocal({ type: 'NEED_REPORT', payload: {} });
    mesh.clock = Date.parse(item.packet.expiresAt) + 1;
    const r = await a.flush();
    expect(r.expired).toBe(1);
    expect((await a.stats()).expired).toBe(1);
  });
});

describe('store-and-forward relay', () => {
  it('relays A -> B -> C -> gateway, uploads once the gateway reconnects, and acks flow back', async () => {
    mesh.add('A');
    mesh.add('B');
    mesh.add('C');
    mesh.add('GW');
    mesh.link('A', 'B');
    mesh.link('B', 'C');
    mesh.link('C', 'GW');

    const sos = await mesh.dev('A').createLocal({ type: 'SOS', payload: { people: 4, injured: 1 } });
    for (let i = 0; i < 4; i++) await mesh.round();

    // Every device holds a copy, nobody has internet, nothing is marked delivered.
    const gwItem = (await mesh.dev('GW').stats()).carryingForOthers;
    expect(gwItem).toBe(1);
    expect(mesh.server.received.size).toBe(0);
    const aStats = await mesh.dev('A').stats();
    expect(aStats.relaying).toBe(1);
    expect(aStats.synced).toBe(0);

    // Gateway gets backhaul -> uploads the relayed SOS with its full path.
    mesh.internet.set('GW', true);
    const r = await mesh.dev('GW').flush();
    expect(r.delivered).toBe(1);
    const atServer = mesh.server.received.get(sos.id)!;
    expect(atServer.hopCount).toBe(3);
    expect(atServer.ttl).toBe(5);
    expect(atServer.relayPath.map((h) => h.deviceId)).toEqual(['A', 'B', 'C', 'GW']);
    expect(r.ackPacketId).not.toBeNull();

    // ACK floods back to the origin.
    for (let i = 0; i < 4; i++) await mesh.round();
    const a = await mesh.dev('A').stats();
    expect(a.synced).toBe(1);
    expect(a.relaying).toBe(0);
    // Intermediate relays stopped carrying it.
    expect((await mesh.dev('B').stats()).carryingForOthers).toBe(0);
  });

  it('deduplicates copies arriving over multiple paths and never loops', async () => {
    for (const d of ['A', 'B', 'C', 'D']) mesh.add(d);
    // Diamond + back-edge: A-B, A-C, B-D, C-D, B-C
    mesh.link('A', 'B');
    mesh.link('A', 'C');
    mesh.link('B', 'D');
    mesh.link('C', 'D');
    mesh.link('B', 'C');
    const sos = await mesh.dev('A').createLocal({ type: 'SOS', payload: {} });
    for (let i = 0; i < 6; i++) await mesh.round();
    const forwards = mesh.sent.filter((s) => s.id === sos.id);
    // Each directed transfer happens at most once, and never back to a device already on the path.
    const keys = forwards.map((f) => `${f.from}>${f.to}`);
    expect(new Set(keys).size).toBe(keys.length);
    expect(forwards.some((f) => f.to === 'A')).toBe(false);
    expect((await mesh.dev('D').stats()).relayedForOthers).toBe(1);
    // Re-sending the same packet is reported as a duplicate.
    const outcome = await mesh.dev('D').receive(JSON.stringify(sos.packet), 'B');
    expect(outcome.outcome).toBe('DUPLICATE');
  });

  it('stops forwarding when TTL is exhausted', async () => {
    const ids = ['A', 'B', 'C', 'D', 'E'];
    ids.forEach((d) => mesh.add(d));
    for (let i = 0; i + 1 < ids.length; i++) mesh.link(ids[i]!, ids[i + 1]!);
    await mesh.dev('A').createLocal({ type: 'NEED_REPORT', payload: {}, ttl: 2 });
    for (let i = 0; i < 6; i++) await mesh.round();
    expect((await mesh.dev('B').stats()).relayedForOthers).toBe(1);
    expect((await mesh.dev('C').stats()).relayedForOthers).toBe(1); // arrived with ttl 0
    expect((await mesh.dev('D').stats()).relayedForOthers).toBe(0);
  });

  it('rejects corrupted packets from peers without storing them', async () => {
    const b = mesh.add('B');
    const p = createPacket({ type: 'SOS', deviceId: 'A', payload: { people: 2 } });
    const bad = JSON.stringify({ ...p, payload: { people: 20 } });
    const out = await b.receive(bad, 'A');
    expect(out).toMatchObject({ outcome: 'INVALID', code: 'INVALID_CHECKSUM' });
    expect((await b.stats()).relayedForOthers).toBe(0);
    expect(await b.receive('garbage', 'A')).toMatchObject({ outcome: 'INVALID' });
  });

  it('does not forward media (P4) over the mesh', async () => {
    mesh.add('A');
    mesh.add('B');
    mesh.link('A', 'B');
    await mesh.dev('A').createLocal({ type: 'MESSAGE', payload: { media: 'x' }, priority: 'P4' });
    await mesh.round();
    expect(mesh.sent).toHaveLength(0);
  });

  it('server-side duplicates (two gateways uploading the same SOS) are acked idempotently', async () => {
    mesh.add('A');
    mesh.add('G1', true);
    mesh.add('G2', true);
    mesh.link('A', 'G1');
    mesh.link('A', 'G2');
    mesh.internet.set('G1', false);
    mesh.internet.set('G2', false);
    const sos = await mesh.dev('A').createLocal({ type: 'SOS', payload: {} });
    await mesh.round();
    mesh.internet.set('G1', true);
    mesh.internet.set('G2', true);
    await mesh.dev('G1').flush();
    await mesh.dev('G2').flush();
    expect(mesh.server.received.size).toBe(1);
    const g2 = await mesh.dev('G2').stats();
    expect(g2.gatewayUploads).toBe(1); // DUPLICATE still counts as delivered
    expect(mesh.server.pushes.flat().filter((id) => id === sos.id)).toHaveLength(2);
  });

  it('an ACK that arrives before the packet suppresses the late copy', async () => {
    const b = mesh.add('B');
    const p = createPacket({ type: 'SOS', deviceId: 'A', payload: {} });
    await b.applyAcks([{ packetId: p.id, status: 'ACCEPTED', ackedAt: new Date().toISOString() }], 'RELAY');
    const out = await b.receive(JSON.stringify(p), 'A');
    expect(out.outcome).toBe('DUPLICATE');
  });

  it('operator acknowledgement moves the SOS to ACKNOWLEDGED', async () => {
    const a = mesh.add('A', true);
    const sos = await a.createLocal({ type: 'SOS', payload: {} });
    await a.flush();
    expect(await a.markAcknowledged(sos.id, mesh.clock, 'INC-0001')).toBe(true);
    const s = await a.stats();
    expect(s.acknowledged).toBe(1);
  });
});
