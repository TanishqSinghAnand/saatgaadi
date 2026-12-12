/**
 * Client-side connectivity model. Connectivity is *observed* (probe and request
 * outcomes), never assumed: a device is ONLINE only if recent requests succeeded.
 */
import type { ConnectivityMode } from '../types/enums';

export interface ConnectivitySample {
  ok: boolean;
  latencyMs: number | null;
  at: number;
  /** Failure caused by the server-side failure simulator (HTTP 503 SIMULATED_OUTAGE). */
  simulated?: boolean;
}

export interface ConnectivityState {
  mode: ConnectivityMode;
  label: string;
  indicator: 'green' | 'yellow' | 'orange' | 'red';
  peers: number;
  lastOkAt: number | null;
  simulatedOutage: boolean;
}

export const SLOW_RESPONSE_MS = 2500;
const WINDOW_MS = 60_000;

export function deriveConnectivity(
  samples: ConnectivitySample[],
  peers: number,
  now: number = Date.now(),
): ConnectivityState {
  const recent = samples.filter((s) => now - s.at <= WINDOW_MS).sort((a, b) => a.at - b.at);
  const last = recent[recent.length - 1] ?? samples[samples.length - 1];
  const lastOk = [...samples].reverse().find((s) => s.ok);
  const anyOkRecently = recent.some((s) => s.ok);
  const anyFailRecently = recent.some((s) => !s.ok);
  const slow = recent.some((s) => s.ok && (s.latencyMs ?? 0) > SLOW_RESPONSE_MS);
  const simulatedOutage = Boolean(last && !last.ok && last.simulated);

  let mode: ConnectivityMode;
  if (last?.ok) mode = anyFailRecently || slow ? 'DEGRADED' : 'ONLINE';
  else if (last && anyOkRecently) mode = 'DEGRADED';
  else mode = peers > 0 ? 'P2P_OFFLINE' : 'FULL_OFFLINE';
  return { mode, ...connectivityLabel(mode, peers), peers, lastOkAt: lastOk?.at ?? null, simulatedOutage };
}

export function connectivityLabel(
  mode: ConnectivityMode,
  peers: number,
): Pick<ConnectivityState, 'label' | 'indicator'> {
  switch (mode) {
    case 'ONLINE':
      return { label: 'ONLINE', indicator: 'green' };
    case 'DEGRADED':
      return { label: 'LIMITED CONNECTIVITY', indicator: 'yellow' };
    case 'P2P_OFFLINE':
      return { label: `OFFLINE — ${peers} PEER${peers === 1 ? '' : 'S'}`, indicator: 'orange' };
    default:
      return { label: 'OFFLINE — QUEUED LOCALLY', indicator: 'red' };
  }
}

export const INDICATOR_EMOJI = { green: '🟢', yellow: '🟡', orange: '🟠', red: '🔴' } as const;
