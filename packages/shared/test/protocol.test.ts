import { createHash, createHmac } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import {
  canonicalJson,
  computeChecksum,
  createPacket,
  hmacSha256Hex,
  relayCopy,
  sha256Hex,
  signChecksum,
  validatePacket,
  type MessagePacket,
} from '../src';

describe('sha256 / hmac', () => {
  it('matches known vectors', () => {
    expect(sha256Hex('')).toBe('e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855');
    expect(sha256Hex('abc')).toBe('ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad');
    // RFC 4231 test case 2
    expect(hmacSha256Hex('Jefe', 'what do ya want for nothing?')).toBe(
      '5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843',
    );
  });

  it('agrees with node:crypto on multilingual and long input', () => {
    const samples = [
      'पानी भर गया है',
      'ਲੋਕ ਫਸੇ ਹੋਏ ਹਨ',
      '🚨 SOS',
      'x'.repeat(1000),
      'a'.repeat(55),
      'b'.repeat(64),
    ];
    for (const s of samples) {
      expect(sha256Hex(s)).toBe(createHash('sha256').update(s, 'utf8').digest('hex'));
      expect(hmacSha256Hex('device-key-123', s)).toBe(
        createHmac('sha256', 'device-key-123').update(s, 'utf8').digest('hex'),
      );
    }
    const longKey = 'k'.repeat(100);
    expect(hmacSha256Hex(longKey, 'msg')).toBe(createHmac('sha256', longKey).update('msg').digest('hex'));
  });
});

describe('canonical json', () => {
  it('sorts keys recursively and drops undefined', () => {
    expect(canonicalJson({ b: 1, a: { d: [1, 'x', null], c: true }, u: undefined })).toBe(
      '{"a":{"c":true,"d":[1,"x",null]},"b":1}',
    );
  });
  it('rejects non-finite numbers', () => {
    expect(() => canonicalJson({ a: Number.NaN })).toThrow();
  });
});

describe('packets', () => {
  const now = Date.parse('2026-09-30T08:00:00Z');
  const base = () =>
    createPacket({
      type: 'SOS',
      deviceId: 'device-A',
      userId: 'user-1',
      payload: { emergencyType: 'TRAPPED', people: 4, injured: 1, note: 'पानी अंदर है' },
      latitude: 30.699012345,
      longitude: 76.81481234,
      now,
      id: 'SOS-deviceA-test-0001',
    });

  it('creates a valid P1 packet with TTL, expiry and origin hop', () => {
    const p = base();
    expect(p.priority).toBe('P1');
    expect(p.ttl).toBe(8);
    expect(p.hopCount).toBe(0);
    expect(p.latitude).toBe(30.699012);
    expect(p.relayPath).toEqual([
      { deviceId: 'device-A', at: '2026-09-30T08:00:00.000Z', transport: 'ORIGIN' },
    ]);
    expect(Date.parse(p.expiresAt) - now).toBe(72 * 3600_000);
    const v = validatePacket(JSON.stringify(p), now);
    expect(v.ok).toBe(true);
  });

  it('detects tampering via checksum', () => {
    const p = base();
    const tampered = { ...p, payload: { ...p.payload, people: 40 } };
    const v = validatePacket(tampered, now);
    expect(v).toMatchObject({ ok: false, code: 'INVALID_CHECKSUM' });
  });

  it('relay bookkeeping does not change the checksum', () => {
    const p = base();
    const hop = relayCopy(p, 'device-B', 'NEARBY', now + 1000);
    expect(hop.ttl).toBe(7);
    expect(hop.hopCount).toBe(1);
    expect(hop.relayPath.map((h) => h.deviceId)).toEqual(['device-A', 'device-B']);
    expect(computeChecksum(hop)).toBe(p.checksum);
    expect(validatePacket(hop, now).ok).toBe(true);
  });

  it('rejects expired, malformed, out-of-range and oversized packets', () => {
    const p = base();
    expect(validatePacket(p, Date.parse(p.expiresAt) + 1)).toMatchObject({ ok: false, code: 'EXPIRED' });
    expect(validatePacket(p, null).ok).toBe(true);
    expect(validatePacket('{not json', now)).toMatchObject({ ok: false, code: 'INVALID_JSON' });
    expect(validatePacket({ ...p, latitude: 123 }, now)).toMatchObject({ ok: false, code: 'INVALID_SCHEMA' });
    expect(validatePacket({ ...p, ttl: -1 }, now)).toMatchObject({ ok: false, code: 'INVALID_SCHEMA' });
    expect(validatePacket({ ...p, protocol: 2 }, now)).toMatchObject({
      ok: false,
      code: 'UNSUPPORTED_PROTOCOL',
    });
    const huge = createPacket({
      type: 'MESSAGE',
      deviceId: 'device-A',
      payload: { text: 'x'.repeat(20000) },
      now,
    });
    expect(validatePacket(JSON.stringify(huge), now)).toMatchObject({ ok: false, code: 'TOO_LARGE' });
  });

  it('signs checksums with the device key (HMAC)', () => {
    const p = createPacket({ type: 'SOS', deviceId: 'device-A', payload: {}, now, deviceKey: 'secret-key' });
    expect(p.signature).toBe(signChecksum('secret-key', p.checksum));
    expect(p.signature).toBe(createHmac('sha256', 'secret-key').update(p.checksum).digest('hex'));
  });
});

describe('cross-language golden vector', () => {
  // The same file is verified by services/api/tests/test_protocol.py so the phone
  // and the server provably compute identical checksums.
  const vectors = JSON.parse(
    readFileSync(new URL('../test-vectors/packets.json', import.meta.url), 'utf8'),
  ) as {
    packets: {
      packet: MessagePacket;
      canonical: string;
      checksum: string;
      deviceKey: string;
      signature: string;
    }[];
  };
  it('reproduces canonical form, checksum and signature', () => {
    expect(vectors.packets.length).toBeGreaterThan(0);
    for (const v of vectors.packets) {
      const {
        protocol,
        id,
        type,
        sourceDeviceId,
        sourceUserId,
        createdAt,
        updatedAt,
        expiresAt,
        latitude,
        longitude,
        priority,
        version,
        payload,
      } = v.packet;
      expect(
        canonicalJson({
          protocol,
          id,
          type,
          sourceDeviceId,
          sourceUserId,
          createdAt,
          updatedAt,
          expiresAt,
          latitude,
          longitude,
          priority,
          version,
          payload,
        }),
      ).toBe(v.canonical);
      expect(computeChecksum(v.packet)).toBe(v.checksum);
      expect(signChecksum(v.deviceKey, v.checksum)).toBe(v.signature);
      expect(validatePacket(v.packet, null).ok).toBe(true);
    }
  });
});
