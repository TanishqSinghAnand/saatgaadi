import { describe, expect, it } from 'vitest';
import {
  deriveConnectivity,
  dictionaryTranslate,
  explainTriage,
  extractIncident,
  freshness,
  t,
  triage,
} from '../src';

describe('rule-based incident extraction', () => {
  it('parses the reference English report', () => {
    const r = extractIncident(
      'I am near Sector 43, water is inside the basement and four people are trapped; one person is badly injured.',
      { isSos: false },
    );
    expect(r.type).toBe('PERSON_TRAPPED');
    expect(r.secondaryTypes).toContain('FLOOD');
    expect(r.peopleAffected).toBe(4);
    expect(r.injured).toBe(1);
    expect(r.criticalMedical).toBe(true);
    expect(r.trapped).toBe(true);
    expect(r.suggestedPriority).toBe('P1');
    expect(r.locationHint).toBe('Sector 43');
    expect(r.engine).toMatch(/^rules:/);
    expect(r.reasons.length).toBeGreaterThan(2);
  });

  it('parses Hindi and romanised Hindi', () => {
    const hi = extractIncident('सेक्टर 26 में बाढ़, चार लोग फंसे हैं, एक घायल');
    expect(hi.language).toBe('hi');
    expect(hi.type).toBe('PERSON_TRAPPED');
    expect(hi.peopleAffected).toBe(4);
    expect(hi.injured).toBe(1);
    expect(hi.locationHint).toBe('Sector 26');
    const hinglish = extractIncident('paani ghus gaya ghar mein, 3 log phans gaye');
    expect(hinglish.type).toBe('PERSON_TRAPPED');
    expect(hinglish.peopleAffected).toBe(3);
  });

  it('parses Punjabi', () => {
    const pa = extractIncident('ਹੜ੍ਹ ਆ ਗਿਆ, ਪੰਜ ਲੋਕ ਫਸੇ ਹੋਏ ਹਨ');
    expect(pa.language).toBe('pa');
    expect(pa.type).toBe('PERSON_TRAPPED');
    expect(pa.peopleAffected).toBe(5);
  });

  it('extracts conflicting road claims', () => {
    expect(extractIncident('Purv Marg bridge flooded, road blocked').roadClaim).toBe('BLOCKED');
    expect(extractIncident('road is open, I just crossed Purv Marg').roadClaim).toBe('OPEN');
    expect(extractIncident('still blocked at the Purv Marg choe bridge').roadClaim).toBe('BLOCKED');
  });

  it('falls back to OTHER with low confidence', () => {
    const r = extractIncident('hello is anyone there');
    expect(r.type).toBe('OTHER');
    expect(r.confidence).toBeLessThan(0.3);
  });
});

describe('triage', () => {
  const now = Date.parse('2026-09-30T08:00:00Z');
  it('rates trapped people with a critical injury in a severe flood zone as P1 and explains why', () => {
    const r = triage({
      type: 'PERSON_TRAPPED',
      isSos: true,
      peopleAffected: 4,
      injured: 1,
      criticalMedical: true,
      trapped: true,
      hazardSeverity: 'SEVERE',
      reportedAt: now,
      now,
    });
    expect(r.priority).toBe('P1');
    const codes = r.factors.map((f) => f.code);
    expect(codes).toEqual(
      expect.arrayContaining(['CRITICAL_INJURY', 'TRAPPED', 'SOS', 'IN_HAZARD_ZONE', 'FRESH']),
    );
    expect(explainTriage(r)[0]).toBe('+ critical injury reported');
  });

  it('rates a power outage as P3 and penalises stale unverified reports', () => {
    expect(triage({ type: 'POWER_OUTAGE', now, reportedAt: now }).priority).toBe('P3');
    const stale = triage({ type: 'FLOOD', reportedAt: now - 7 * 3600_000, now, verification: 'UNVERIFIED' });
    expect(stale.factors.find((f) => f.code === 'STALE')!.points).toBeLessThan(0);
  });

  it('is deterministic', () => {
    const input = { type: 'FIRE' as const, injured: 3, peopleAffected: 12, now, reportedAt: now };
    expect(triage(input)).toEqual(triage(input));
  });
});

describe('translation fallback', () => {
  it('translates demo vocabulary and reports its coverage', () => {
    const r = dictionaryTranslate('Flood warning: move to shelter', 'hi');
    expect(r.text).toContain('बाढ़ चेतावनी');
    expect(r.text).toContain('आश्रय स्थल पर जाएं');
    expect(r.engine).toBe('dictionary-v1');
    expect(r.coverage).toBeGreaterThan(0.5);
  });
});

describe('connectivity model', () => {
  const now = 1_000_000;
  it('derives the four connectivity states from observed requests', () => {
    expect(deriveConnectivity([{ ok: true, latencyMs: 120, at: now - 1000 }], 0, now).mode).toBe('ONLINE');
    expect(
      deriveConnectivity(
        [
          { ok: false, latencyMs: null, at: now - 20_000 },
          { ok: true, latencyMs: 300, at: now - 1000 },
        ],
        0,
        now,
      ).mode,
    ).toBe('DEGRADED');
    expect(deriveConnectivity([{ ok: true, latencyMs: 4000, at: now - 1000 }], 0, now).mode).toBe('DEGRADED');
    const p2p = deriveConnectivity([{ ok: false, latencyMs: null, at: now - 1000, simulated: true }], 4, now);
    expect(p2p.mode).toBe('P2P_OFFLINE');
    expect(p2p.label).toBe('OFFLINE — 4 PEERS');
    expect(p2p.simulatedOutage).toBe(true);
    expect(deriveConnectivity([], 0, now).label).toBe('OFFLINE — QUEUED LOCALLY');
  });
});

describe('freshness + i18n', () => {
  const now = Date.parse('2026-09-30T08:00:00Z');
  it('labels fresh, aging and stale data explicitly', () => {
    expect(freshness(now - 30_000, now).label).toBe('UPDATED 30 SEC AGO');
    expect(freshness(now - 12 * 60_000, now)).toMatchObject({ level: 'AGING', label: 'UPDATED 12 MIN AGO' });
    expect(freshness(now - 47 * 60_000, now)).toMatchObject({
      level: 'STALE',
      label: 'STALE — UPDATED 47 MIN AGO',
    });
    expect(freshness(null, now).level).toBe('UNKNOWN');
  });
  it('falls back to English and interpolates', () => {
    expect(t('hi', 'imSafe')).toBe('मैं सुरक्षित हूँ');
    expect(t('pa', 'gpsAttached')).toBe('GPS location attached');
    expect(t('en', 'offlinePeers', { n: 4 })).toBe('OFFLINE — 4 PEERS');
  });
});
