/**
 * App state. On start-up the command centre probes the API: if it answers, staff sign in and
 * work on LIVE data (LiveWorld, every action audited server-side); if not, it runs on
 * LOCAL DEMO DATA (DemoWorld, the same engines in the browser) and says so in the top bar.
 * In live mode the WebSocket channel triggers refreshes and 10 s polling is the fallback;
 * when the API stops answering, the last data stays on screen and is marked stale.
 */
import type { RouteResult } from '@disaster-os/shared';
import { create } from 'zustand';
import {
  ApiError,
  connectRealtime,
  currentUser,
  login as apiLogin,
  logout as apiLogout,
  onSessionExpired,
  probeApi,
  type SessionUser,
} from '../data/api';
import { LiveWorld } from '../data/live';
import type { DataMode, Metrics, WorldView } from '../data/types';
import { DemoWorld, type FieldNetwork, type Priority } from '../demo/world';

export type View = 'overview' | 'relay' | 'mobile';
export type Phase = 'booting' | 'login' | 'ready';
type MissionStatus = 'ACCEPTED' | 'EN_ROUTE' | 'ON_SCENE' | 'RESOLVED';

export interface RouteOverlay {
  incidentId: string | null;
  label: string;
  route: RouteResult;
}

interface AppState {
  phase: Phase;
  mode: DataMode;
  world: WorldView;
  user: SessionUser | null;
  /** live mode: false once the API stops answering (data on screen is the last good copy) */
  inSync: boolean;
  realtime: boolean;
  version: number;
  view: View;
  selectedId: string | null;
  selectedPacketId: string | null;
  routeOverlay: RouteOverlay | null;
  metrics: Metrics | null;
  lastSyncAt: number;
  busy: boolean;
  toast: string | null;
  boot: () => Promise<void>;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
  startDemo: (reason?: string) => void;
  setView: (v: View) => void;
  select: (id: string | null) => void;
  selectPacket: (id: string | null) => void;
  refresh: () => Promise<void>;
  advance: () => Promise<void>;
  runTo: (step: number) => Promise<void>;
  tick: () => Promise<void>;
  setNetwork: (s: FieldNetwork, gateway?: boolean) => Promise<void>;
  confirmPriority: (id: string, p: Priority) => Promise<void>;
  assign: (incidentId: string, resourceIds: string[]) => Promise<void>;
  showRoute: (resourceId: string, incidentId: string) => Promise<void>;
  showPlannedRoute: (label: string, route: RouteResult, incidentId?: string | null) => void;
  clearRoute: () => void;
  setMissionStatus: (assignmentId: string, status: MissionStatus) => Promise<void>;
  resetDemo: () => Promise<void>;
  flash: (msg: string) => void;
}

const viewFromHash = (): View => {
  const h = window.location.hash.replace('#/', '');
  return h === 'relay' || h === 'mobile' ? h : 'overview';
};
const errText = (e: unknown) =>
  e instanceof ApiError ? e.message : e instanceof Error ? e.message : String(e);

let stopRealtime: (() => void) | null = null;
let refreshTimer = 0;

export const useApp = create<AppState>((set, get) => {
  const isLive = () => get().world instanceof LiveWorld;
  const live = () => get().world as LiveWorld;
  const demo = () => get().world as DemoWorld;

  /** Run an action against the active data source, then refresh; failures are shown, not thrown. */
  const act = async (fn: () => Promise<unknown> | unknown, done?: string | ((r: unknown) => string)) => {
    set({ busy: true });
    try {
      const r = await fn();
      await get().refresh();
      if (done) get().flash(typeof done === 'string' ? done : done(r));
    } catch (e) {
      get().flash(`Not done: ${errText(e)}`);
    } finally {
      set({ busy: false });
    }
  };

  const startLive = async () => {
    stopRealtime?.();
    set({
      world: new LiveWorld(),
      mode: 'live',
      user: currentUser(),
      phase: 'ready',
      selectedId: null,
      selectedPacketId: null,
      routeOverlay: null,
      metrics: null,
    });
    await get().refresh();
    stopRealtime = connectRealtime(
      () => {
        // Bursts of events (e.g. a radio round) collapse into one refresh.
        window.clearTimeout(refreshTimer);
        refreshTimer = window.setTimeout(() => void get().refresh(), 300);
      },
      (connected) => set({ realtime: connected }),
    );
  };

  onSessionExpired(() => {
    stopRealtime?.();
    set({ phase: 'login', user: null, realtime: false });
    get().flash('Your session expired - please sign in again');
  });

  return {
    phase: 'booting',
    mode: 'demo',
    world: new DemoWorld(),
    user: null,
    inSync: true,
    realtime: false,
    version: 0,
    view: viewFromHash(),
    selectedId: null,
    selectedPacketId: null,
    routeOverlay: null,
    metrics: null,
    lastSyncAt: Date.now(),
    busy: false,
    toast: null,

    boot: async () => {
      if (new URLSearchParams(window.location.search).has('demo')) return get().startDemo();
      if (!(await probeApi())) return get().startDemo('No backend reachable - running on LOCAL DEMO DATA');
      if (currentUser()) {
        try {
          await startLive();
          return;
        } catch {
          // stored session no longer valid - fall through to the login screen
        }
      }
      set({ phase: 'login' });
    },
    login: async (email, password) => {
      await apiLogin(email, password);
      await startLive();
    },
    logout: () => {
      stopRealtime?.();
      apiLogout();
      set({ phase: 'login', user: null, realtime: false });
    },
    startDemo: (reason) => {
      stopRealtime?.();
      set({
        world: new DemoWorld(),
        mode: 'demo',
        phase: 'ready',
        inSync: true,
        realtime: false,
        selectedId: null,
        selectedPacketId: null,
        routeOverlay: null,
      });
      void get().refresh();
      if (reason) get().flash(reason);
    },

    setView: (view) => {
      window.location.hash = `#/${view === 'overview' ? '' : view}`;
      set({ view });
    },
    select: (selectedId) => {
      set({ selectedId, routeOverlay: null });
      if (selectedId && isLive()) {
        live()
          .loadDetail(selectedId)
          .then(() => set((s) => ({ version: s.version + 1 })))
          .catch((e) => get().flash(`Could not load ${selectedId}: ${errText(e)}`));
      }
    },
    selectPacket: (selectedPacketId) => set({ selectedPacketId }),

    refresh: async () => {
      const w = get().world;
      if (w instanceof LiveWorld) {
        try {
          await w.refresh();
          const sel = get().selectedId;
          if (sel) await w.loadDetail(sel);
          set({ inSync: true, lastSyncAt: Date.now() });
        } catch (e) {
          if (e instanceof ApiError && e.status === 401) return;
          set({ inSync: false });
        }
      } else {
        set({ lastSyncAt: Date.now() });
      }
      const metrics = await w.metrics();
      set((s) => ({ metrics, version: s.version + 1 }));
    },

    advance: () =>
      act(
        () => (isLive() ? live().advance() : demo().advance()),
        (label) => String(label),
      ),
    runTo: async (step) => {
      if (!isLive()) {
        await demo().runTo(step);
        return get().refresh();
      }
      while (live().step < step) {
        const before = live().step;
        await act(() => live().advance());
        if (live().step === before) break; // the API refused or is down; the toast says why
      }
    },
    tick: () => act(() => (isLive() ? live().radioTick() : demo().radioTick())),
    setNetwork: (state, gateway) =>
      act(
        () =>
          isLive()
            ? live().setNetwork(state, gateway ?? state === 'ONLINE')
            : demo().setNetwork(state, gateway),
        `Field network set to ${state}`,
      ),
    confirmPriority: (id, p) =>
      act(
        () => (isLive() ? live().confirmPriority(id, p) : demo().confirmPriority(id, p)),
        `${id} confirmed as ${p}`,
      ),
    assign: (incidentId, resourceIds) =>
      act(async () => {
        if (isLive()) await live().assign(incidentId, resourceIds);
        else for (const r of resourceIds) demo().assign(incidentId, r);
      }, `Dispatched ${resourceIds.length} unit(s) to ${incidentId}`),
    showRoute: async (resourceId, incidentId) => {
      const w = get().world;
      const res = w.resources.find((r) => r.id === resourceId);
      const inc = w.incidents.get(incidentId);
      if (!res || !inc) return;
      const route = w instanceof LiveWorld ? await w.planRoute(res, inc) : w.route(res, inc);
      set({ routeOverlay: { incidentId, label: `${res.name} -> ${inc.id}`, route } });
    },
    showPlannedRoute: (label, route, incidentId = null) =>
      set({ routeOverlay: { incidentId, label, route } }),
    clearRoute: () => set({ routeOverlay: null }),
    setMissionStatus: (assignmentId, status) =>
      act(
        () =>
          isLive()
            ? live().setAssignmentStatus(assignmentId, status)
            : demo().setAssignmentStatus(assignmentId, status, 'Rescue Team 07 (responder app)'),
        `Mission ${status.replace('_', ' ').toLowerCase()}`,
      ),
    resetDemo: async () => {
      if (isLive()) {
        set({ selectedId: null, selectedPacketId: null, routeOverlay: null });
        return act(
          () => live().resetDemo(),
          'Server demo data reset to the seeded Chandigarh flood scenario',
        );
      }
      set({ world: new DemoWorld(), selectedId: null, selectedPacketId: null, routeOverlay: null });
      await get().refresh();
      get().flash('Demo reset to the seeded Chandigarh flood scenario');
    },
    flash: (toast) => {
      set({ toast });
      window.setTimeout(() => {
        if (get().toast === toast) set({ toast: null });
      }, 3500);
    },
  };
});

window.addEventListener('hashchange', () => useApp.setState({ view: viewFromHash() }));

/** Hooks for scripted demos and screenshot capture (scripts/screenshots.mjs); work in both modes. */
declare global {
  interface Window {
    __demo?: {
      runTo: (step: number) => Promise<void>;
      select: (id: string | null) => void;
      selectPacket: (id: string | null) => void;
      showRoute: (resourceId: string, incidentId: string) => Promise<void>;
      setNetwork: (s: FieldNetwork, gateway?: boolean) => Promise<void>;
      assign: (incidentId: string, resourceIds: string[]) => Promise<void>;
      confirm: (id: string, p: Priority) => Promise<void>;
      mission: (assignmentId: string, status: MissionStatus) => Promise<void>;
      world: () => WorldView;
      tick: () => Promise<void>;
    };
  }
}
window.__demo = {
  runTo: (n) => useApp.getState().runTo(n),
  select: (id) => useApp.getState().select(id),
  selectPacket: (id) => useApp.getState().selectPacket(id),
  showRoute: (r, i) => useApp.getState().showRoute(r, i),
  setNetwork: (s, g) => useApp.getState().setNetwork(s, g),
  assign: (i, r) => useApp.getState().assign(i, r),
  confirm: (i, p) => useApp.getState().confirmPriority(i, p),
  mission: (a, s) => useApp.getState().setMissionStatus(a, s),
  world: () => useApp.getState().world,
  tick: () => useApp.getState().tick(),
};
