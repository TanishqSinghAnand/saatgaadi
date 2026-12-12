import { freshness } from '@disaster-os/shared';

export const hhmm = (t: number) =>
  new Date(t).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
export const hhmmss = (t: number) =>
  new Date(t).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', second: '2-digit' });

export function ago(t: number | null, now: number): string {
  if (t == null) return 'never';
  return freshness(t, now).short;
}

export const BADGE: Record<string, { text: string; cls: string }> = {
  OFFICIAL: { text: 'OFFICIAL', cls: 'ok' },
  RESPONDER_VERIFIED: { text: 'RESPONDER VERIFIED', cls: 'ok' },
  CORROBORATED: { text: 'MULTIPLE CORROBORATING REPORTS', cls: 'info' },
  UNVERIFIED: { text: 'CITIZEN REPORT', cls: '' },
  DISPUTED: { text: 'CONFLICTING', cls: 'warn' },
};

export const confidenceLabel = (c: number) => (c >= 0.75 ? 'HIGH' : c >= 0.45 ? 'MEDIUM' : 'LOW');
