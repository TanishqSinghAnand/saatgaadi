import type { MessagePriority } from '../types/enums';

/** Deterministic 0..1 value from a string (stable jitter, reproducible in tests and demos). */
export function stableUnit(seed: string): number {
  let h = 2166136261;
  for (let i = 0; i < seed.length; i++) {
    h ^= seed.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return (h >>> 0) / 0xffffffff;
}

export interface BackoffOptions {
  baseMs: number;
  maxMs: number;
  priority: MessagePriority;
  lowPower: boolean;
  lowPowerMultiplier: number;
  seed: string;
}

/**
 * Exponential backoff with +/-20% deterministic jitter.
 * attempt 1 -> base, 2 -> 2*base, 3 -> 4*base ... capped at maxMs.
 * In low-power mode non-critical packets (P2+) back off `lowPowerMultiplier` times longer.
 */
export function backoffDelay(attempt: number, o: BackoffOptions): number {
  const exp = Math.min(o.maxMs, o.baseMs * 2 ** Math.max(0, attempt - 1));
  const critical = o.priority === 'P0' || o.priority === 'P1';
  const scaled =
    o.lowPower && !critical ? Math.min(o.maxMs * o.lowPowerMultiplier, exp * o.lowPowerMultiplier) : exp;
  const jitter = 0.8 + 0.4 * stableUnit(`${o.seed}:${attempt}`);
  return Math.round(scaled * jitter);
}
