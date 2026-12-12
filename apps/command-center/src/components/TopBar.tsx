import { useApp, type View } from '../state/store';
import { ago } from '../lib/format';

const NET = {
  ONLINE: { color: 'var(--ok)', label: 'ONLINE' },
  DEGRADED: { color: 'var(--warn)', label: 'DEGRADED' },
  OFFLINE: { color: 'var(--bad)', label: 'OFFLINE' },
};

export function TopBar() {
  const { metrics: m, world, view, setView, lastSyncAt, mode, inSync, realtime, user, logout } = useApp();
  const now = Date.now();
  const net = NET[world.network];
  const tabs: [View, string][] = [
    ['overview', 'Operations'],
    ['relay', 'Relay & Mesh'],
    ['mobile', 'Mobile App'],
  ];
  return (
    <header className="topbar">
      <div className="brand">
        <b>DISASTER OS</b>
        <span>COMMAND CENTRE · CHANDIGARH TRICITY</span>
      </div>
      <div className="stat">
        <span className="k">Active incidents</span>
        <span className="v">{m?.openIncidents ?? '–'}</span>
      </div>
      <div className="stat">
        <span className="k">P1 critical</span>
        <span className="v red">{m?.p1 ?? '–'}</span>
      </div>
      <div className="stat">
        <span className="k">Units available</span>
        <span className="v">{m?.respondersAvailable ?? '–'}</span>
      </div>
      <div className="stat">
        <span className="k">Ambulances</span>
        <span className="v">{m?.ambulancesAvailable ?? '–'}</span>
      </div>
      <div className="stat">
        <span className="k">Shelters open</span>
        <span className="v">
          {m?.sheltersOpen ?? '–'}
          <span className="muted" style={{ fontSize: 12, fontWeight: 500 }}>
            {' '}
            · {m?.shelterOccupancyPct ?? 0}% full
          </span>
        </span>
      </div>
      <div className="stat">
        <span className="k">Field network</span>
        <span className="v" style={{ color: net.color, fontSize: 15 }}>
          <span className="state-dot" style={{ background: net.color }} />
          {net.label}
          {world.network !== 'ONLINE' && (
            <span style={{ fontSize: 11, color: 'var(--muted)' }}>
              {' '}
              · gateway {world.gatewayAvailable ? 'up' : 'down'}
            </span>
          )}
        </span>
      </div>
      <div className="stat">
        <span className="k">Sync · queued / relayed / delivered</span>
        <span className="v" style={{ fontSize: 15 }}>
          {m?.queued ?? 0} / {m?.relayed ?? 0} / {m?.delivered ?? 0}
        </span>
      </div>
      <div className="stat grow">
        <span className="k">Data source</span>
        <span style={{ marginTop: 2 }}>
          {mode === 'demo' ? (
            <span className="demo-badge">LOCAL DEMO DATA</span>
          ) : inSync ? (
            <span className="live-badge" data-testid="source-live">
              LIVE · API
            </span>
          ) : (
            <span className="stale-badge" data-testid="source-stale">
              STALE · API UNREACHABLE
            </span>
          )}
        </span>
        <span className="faint" style={{ fontSize: 10.5, marginTop: 3, whiteSpace: 'nowrap' }}>
          {mode === 'live' && !inSync
            ? `LAST GOOD SYNC ${ago(lastSyncAt, now).toUpperCase()}`
            : `${mode === 'demo' ? 'shared engine' : realtime ? 'realtime' : 'polling'} · LAST SYNC ${ago(lastSyncAt, now).toUpperCase()}`}
        </span>
      </div>
      <nav className="nav">
        {tabs.map(([v, label]) => (
          <button key={v} className={view === v ? 'on' : ''} onClick={() => setView(v)}>
            {label}
          </button>
        ))}
        {mode === 'live' && user && (
          <button title={`Signed in as ${user.name} (${user.role})`} onClick={logout}>
            Sign out
          </button>
        )}
      </nav>
    </header>
  );
}
