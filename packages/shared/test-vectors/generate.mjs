// Regenerates packets.json using node:crypto as an independent reference
// implementation (NOT the code under test). Run: node test-vectors/generate.mjs
import { createHash, createHmac } from 'node:crypto';
import { writeFileSync } from 'node:fs';

function canonical(v) {
  if (v === null) return 'null';
  if (Array.isArray(v)) return `[${v.map(canonical).join(',')}]`;
  if (typeof v === 'object') {
    return `{${Object.keys(v)
      .filter((k) => v[k] !== undefined)
      .sort()
      .map((k) => `${JSON.stringify(k)}:${canonical(v[k])}`)
      .join(',')}}`;
  }
  return JSON.stringify(v);
}

const packets = [
  {
    protocol: 1,
    id: 'SOS-devA01-mg1abc00-x7k2',
    type: 'SOS',
    sourceDeviceId: 'device-A01',
    sourceUserId: 'usr-citizen-a',
    createdAt: '2026-09-30T08:00:00.000Z',
    updatedAt: '2026-09-30T08:00:00.000Z',
    expiresAt: '2026-10-03T08:00:00.000Z',
    latitude: 30.699,
    longitude: 76.8148,
    priority: 'P1',
    version: 1,
    payload: {
      emergencyType: 'TRAPPED',
      people: 4,
      injured: 1,
      critical: true,
      description: 'Water is inside the house and four people are trapped; one person is badly injured.',
      descriptionHi: 'घर में पानी भर गया है, चार लोग फंसे हैं',
      descriptionPa: 'ਚਾਰ ਲੋਕ ਫਸੇ ਹੋਏ ਹਨ',
      tags: ['flood', 'rooftop'],
      ratio: 0.5,
      nested: { z: null, a: -12.25, m: [1, 2.5, 'x'] },
    },
    ttl: 8,
    hopCount: 0,
    relayPath: [{ deviceId: 'device-A01', at: '2026-09-30T08:00:00.000Z', transport: 'ORIGIN' }],
    lastKnownStatus: 'STORED',
  },
  {
    protocol: 1,
    id: 'RSP-devR07-mg1abc01-a1b2',
    type: 'RESPONDER_STATUS',
    sourceDeviceId: 'device-R07',
    sourceUserId: null,
    createdAt: '2026-09-30T08:10:00.000Z',
    updatedAt: '2026-09-30T08:10:00.000Z',
    expiresAt: '2026-10-01T08:10:00.000Z',
    latitude: null,
    longitude: null,
    priority: 'P2',
    version: 3,
    payload: { assignmentId: 'ASG-0001', status: 'EN_ROUTE', note: '' },
    ttl: 4,
    hopCount: 2,
    relayPath: [
      { deviceId: 'device-R07', at: '2026-09-30T08:10:00.000Z', transport: 'ORIGIN' },
      { deviceId: 'device-B', at: '2026-09-30T08:10:05.000Z', transport: 'NEARBY' },
      { deviceId: 'device-C', at: '2026-09-30T08:10:09.000Z', transport: 'NEARBY' },
    ],
    lastKnownStatus: 'RELAYING',
  },
];

const out = packets.map((p) => {
  const { ttl, hopCount, relayPath, lastKnownStatus, ...body } = p;
  void ttl, hopCount, relayPath, lastKnownStatus;
  const c = canonical(body);
  const checksum = createHash('sha256').update(c, 'utf8').digest('hex');
  const deviceKey = `key-for-${p.sourceDeviceId}`;
  const signature = createHmac('sha256', deviceKey).update(checksum, 'utf8').digest('hex');
  return { packet: { ...p, checksum, signature }, canonical: c, checksum, deviceKey, signature };
});
writeFileSync(new URL('./packets.json', import.meta.url), JSON.stringify({ generatedBy: 'test-vectors/generate.mjs', packets: out }, null, 2) + '\n');
console.log(`wrote ${out.length} vectors`);
