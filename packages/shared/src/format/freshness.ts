/** Data freshness labels: never present stale data as live. */

export type FreshnessLevel = 'FRESH' | 'AGING' | 'STALE' | 'UNKNOWN';

export interface Freshness {
  level: FreshnessLevel;
  ageS: number | null;
  label: string;
  short: string;
}

export interface FreshnessThresholds {
  /** Records newer than this are FRESH. */
  freshS: number;
  /** Records older than this are STALE. */
  staleS: number;
}

export const OPERATIONAL_FRESHNESS: FreshnessThresholds = { freshS: 5 * 60, staleS: 30 * 60 };
export const REPORT_FRESHNESS: FreshnessThresholds = { freshS: 15 * 60, staleS: 6 * 3600 };

export function formatAge(ageS: number): string {
  if (ageS < 5) return 'JUST NOW';
  if (ageS < 60) return `${Math.floor(ageS)} SEC AGO`;
  if (ageS < 3600) return `${Math.floor(ageS / 60)} MIN AGO`;
  if (ageS < 86400) {
    const h = Math.floor(ageS / 3600);
    const m = Math.floor((ageS % 3600) / 60);
    return m ? `${h} H ${m} MIN AGO` : `${h} H AGO`;
  }
  return `${Math.floor(ageS / 86400)} D AGO`;
}

export function freshness(
  timestamp: string | number | null | undefined,
  now: number = Date.now(),
  t: FreshnessThresholds = OPERATIONAL_FRESHNESS,
): Freshness {
  if (timestamp == null) return { level: 'UNKNOWN', ageS: null, label: 'NEVER UPDATED', short: 'never' };
  const ts = typeof timestamp === 'number' ? timestamp : Date.parse(timestamp);
  if (Number.isNaN(ts)) return { level: 'UNKNOWN', ageS: null, label: 'UNKNOWN TIME', short: '?' };
  const ageS = Math.max(0, (now - ts) / 1000);
  const age = formatAge(ageS);
  if (ageS < t.freshS) return { level: 'FRESH', ageS, label: `UPDATED ${age}`, short: age.toLowerCase() };
  if (ageS < t.staleS) return { level: 'AGING', ageS, label: `UPDATED ${age}`, short: age.toLowerCase() };
  return { level: 'STALE', ageS, label: `STALE — UPDATED ${age}`, short: age.toLowerCase() };
}

export function clockTime(iso: string | number, locale = 'en-IN'): string {
  const d = new Date(iso);
  return d.toLocaleTimeString(locale, { hour: '2-digit', minute: '2-digit', hour12: false });
}
