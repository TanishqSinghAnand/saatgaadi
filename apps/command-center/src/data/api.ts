/**
 * Disaster OS API client: JWT session (sessionStorage, never in URLs), one automatic
 * refresh on 401, request timeouts, and the command-centre WebSocket channel with
 * reconnect backoff. The API base URL comes from VITE_API_URL; empty means same origin
 * (the Vite dev proxy or the nginx container forwards /api to the backend).
 */
const BASE = ((import.meta.env.VITE_API_URL as string | undefined) ?? '').replace(/\/$/, '');
const PREFIX = `${BASE}/api/v1`;
const SESSION_KEY = 'disaster-os.session';
const STAFF_ROLES = new Set(['COMMAND_CENTER', 'ADMIN']);

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
  }
}

export interface SessionUser {
  id: string;
  name: string;
  email: string;
  role: string;
}

interface Session {
  access: string;
  refresh: string;
  user: SessionUser;
}

interface TokenResponse {
  accessToken: string;
  refreshToken: string;
  user: SessionUser;
}

let session: Session | null = loadSession();
let onExpired: (() => void) | null = null;

function loadSession(): Session | null {
  try {
    const raw = sessionStorage.getItem(SESSION_KEY);
    return raw ? (JSON.parse(raw) as Session) : null;
  } catch {
    return null;
  }
}

function saveSession(s: Session | null): void {
  session = s;
  try {
    if (s) sessionStorage.setItem(SESSION_KEY, JSON.stringify(s));
    else sessionStorage.removeItem(SESSION_KEY);
  } catch {
    // storage unavailable (private mode): the session lives in memory only
  }
}

export const currentUser = (): SessionUser | null => session?.user ?? null;
export const onSessionExpired = (cb: () => void): void => {
  onExpired = cb;
};

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'DELETE';
  body?: unknown;
  timeoutMs?: number;
  auth?: boolean;
}

async function send(path: string, { method = 'GET', body, timeoutMs = 10_000, auth = true }: RequestOptions): Promise<Response> {
  const ctrl = new AbortController();
  const timer = window.setTimeout(() => ctrl.abort(), timeoutMs);
  const headers: Record<string, string> = { 'X-Client': 'command-centre' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (auth && session) headers.Authorization = `Bearer ${session.access}`;
  try {
    return await fetch(`${PREFIX}${path}`, { method, headers, signal: ctrl.signal, body: body === undefined ? undefined : JSON.stringify(body) });
  } catch (err) {
    throw new ApiError(0, 'NETWORK', (err as Error).name === 'AbortError' ? 'the API did not answer in time' : 'the API is unreachable');
  } finally {
    window.clearTimeout(timer);
  }
}

let refreshing: Promise<boolean> | null = null;

function refreshSession(): Promise<boolean> {
  const current = session;
  if (!current) return Promise.resolve(false);
  refreshing ??= (async () => {
    try {
      const res = await send('/auth/refresh', { method: 'POST', body: { refreshToken: current.refresh }, auth: false });
      if (!res.ok) return false;
      const t = (await res.json()) as TokenResponse;
      saveSession({ access: t.accessToken, refresh: t.refreshToken, user: t.user });
      return true;
    } catch {
      return false;
    }
  })().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

export async function api<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  let res = await send(path, opts);
  if (res.status === 401 && opts.auth !== false && session && (await refreshSession())) res = await send(path, opts);
  if (!res.ok) {
    let code = `HTTP_${res.status}`;
    let message = res.statusText || 'request failed';
    try {
      const j = (await res.json()) as { detail?: { code?: string; message?: string } };
      code = j.detail?.code ?? code;
      message = j.detail?.message ?? message;
    } catch {
      // non-JSON error body
    }
    if (res.status === 401 && opts.auth !== false) {
      saveSession(null);
      onExpired?.();
    }
    throw new ApiError(res.status, code, message);
  }
  return (res.status === 204 ? undefined : await res.json()) as T;
}

export async function login(email: string, password: string): Promise<SessionUser> {
  const t = await api<TokenResponse>('/auth/login', { method: 'POST', body: { email, password }, auth: false });
  if (!STAFF_ROLES.has(t.user.role)) throw new ApiError(403, 'FORBIDDEN', 'this dashboard is for command-centre staff; responders and citizens use the mobile app');
  saveSession({ access: t.accessToken, refresh: t.refreshToken, user: t.user });
  return t.user;
}

export function logout(): void {
  saveSession(null);
}

/** Is a backend reachable at all? (No auth; used to choose live vs local demo data.) */
export async function probeApi(timeoutMs = 2500): Promise<boolean> {
  const ctrl = new AbortController();
  const timer = window.setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const res = await fetch(`${BASE}/health`, { signal: ctrl.signal });
    return res.ok;
  } catch {
    return false;
  } finally {
    window.clearTimeout(timer);
  }
}

/**
 * Command-centre realtime channel. The token is sent as the first message (never in the
 * URL). Reconnects with exponential backoff; callers keep polling as the fallback.
 */
export function connectRealtime(onEvent: (type: string) => void, onState: (connected: boolean) => void): () => void {
  const url = BASE
    ? `${BASE.replace(/^http/, 'ws')}/api/v1/ws/command`
    : `${window.location.protocol === 'https:' ? 'wss' : 'ws'}://${window.location.host}/api/v1/ws/command`;
  let ws: WebSocket | null = null;
  let stopped = false;
  let attempt = 0;
  let retryTimer = 0;
  let pingTimer = 0;

  const open = () => {
    if (stopped || !session) return;
    ws = new WebSocket(url);
    ws.onopen = () => ws?.send(JSON.stringify({ type: 'AUTH', token: session?.access }));
    ws.onmessage = (m) => {
      try {
        const msg = JSON.parse(String(m.data)) as { type?: string };
        if (msg.type === 'READY') {
          attempt = 0;
          onState(true);
          pingTimer = window.setInterval(() => ws?.readyState === WebSocket.OPEN && ws.send('{"type":"PING"}'), 25_000);
        } else if (msg.type && msg.type !== 'PONG') onEvent(msg.type);
      } catch {
        // ignore malformed frames
      }
    };
    ws.onclose = (e) => {
      onState(false);
      window.clearInterval(pingTimer);
      if (stopped) return;
      // 4401 = token rejected: the next API call refreshes the session, then we retry.
      retryTimer = window.setTimeout(open, Math.min(30_000, 1000 * 2 ** attempt++ + (e.code === 4401 ? 2000 : 0)));
    };
  };
  open();
  return () => {
    stopped = true;
    window.clearTimeout(retryTimer);
    window.clearInterval(pingTimer);
    ws?.close();
  };
}
