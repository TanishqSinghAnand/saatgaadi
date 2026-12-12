import type { RealtimeEventType } from './enums';

/** Envelope for every WebSocket message pushed by the backend. */
export interface RealtimeEvent<T = Record<string, unknown>> {
  type: RealtimeEventType;
  /** Monotonic per-process sequence; clients use gaps to trigger a resync. */
  seq: number;
  ts: string;
  data: T;
}

/** Client -> server WebSocket control messages. */
export type RealtimeClientMessage = { type: 'AUTH'; token: string } | { type: 'PING' };

export const WS_CLOSE_UNAUTHORIZED = 4401;
export const WS_CLOSE_FORBIDDEN = 4403;
