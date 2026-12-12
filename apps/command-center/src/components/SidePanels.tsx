import { useApp } from '../state/store';
import type { FieldNetwork } from '../demo/world';
import { ago } from '../lib/format';

export function NetworkHealth() {
  const { world, metrics: m } = useApp();
  const internet = world.network === 'ONLINE' ? 'UP' : world.network === 'DEGRADED' ? 'DEGRADED' : 'DOWN';
  const cellular = world.network === 'ONLINE' ? 'UP' : world.network === 'DEGRADED' ? 'DEGRADED' : 'DOWN';
  const peers = world.devices.reduce((n, d) => n + world.peersOf(d.id).length, 0) / 2;
  const color = (s: string) =>
    s === 'UP' || s === 'ACTIVE' ? 'var(--ok)' : s === 'DEGRADED' ? 'var(--warn)' : 'var(--bad)';
  const lastUpload = [...world.packets.values()]
    .filter((p) => p.deliveredAt)
    .sort((a, b) => b.deliveredAt! - a.deliveredAt!)[0];
  return (
    <div className="panel" data-testid="network-panel">
      <h3>
        NETWORK HEALTH <span className="chip violet">SIMULATED FIELD</span>
      </h3>
      <div className="kv">
        <span className="k">Internet</span>
        <span className="v" style={{ color: color(internet) }}>
          {internet}
        </span>
        <span className="k">Cellular</span>
        <span className="v" style={{ color: color(cellular) }}>
          {cellular}
        </span>
        <span className="k">P2P mesh</span>
        <span className="v" style={{ color: 'var(--ok)' }}>
          ACTIVE
        </span>
        <span className="k">Gateway</span>
        <span className="v" style={{ color: world.gatewayAvailable ? 'var(--ok)' : 'var(--bad)' }}>
          {world.gatewayAvailable ? 'AVAILABLE' : 'UNAVAILABLE'}
        </span>
        <span className="k">Peer links</span>
        <span className="v">{peers}</span>
        <span className="k">Queued packets</span>
        <span className="v">{m?.queued ?? 0}</span>
        <span className="k">Carried for others</span>
        <span className="v">{m?.carrying ?? 0}</span>
        <span className="k">Delivered via relay</span>
        <span className="v">
          {m?.relayed ?? 0} <span className="faint">(avg {m?.avgHops ?? 0} hops)</span>
        </span>
        <span className="k">Duplicates dropped at server</span>
        <span className="v">{m?.duplicatesAtServer ?? 0}</span>
        <span className="k">Last gateway upload</span>
        <span className="v">{lastUpload ? ago(lastUpload.deliveredAt, world.now()) : 'none yet'}</span>
        <span className="k">Offline duration</span>
        <span className="v">{m?.offlineMin ?? 0} min</span>
      </div>
    </div>
  );
}

export function SimulatorPanel() {
  const { world, busy, advance, setNetwork, tick, resetDemo } = useApp();
  const steps = world.storyline();
  const set = (s: FieldNetwork) =>
    setNetwork(s, s === 'ONLINE' ? true : world.gatewayAvailable && s !== 'OFFLINE');
  return (
    <div className="panel" data-testid="simulator-panel">
      <h3>
        DISASTER SIMULATION <span className="chip warn">DEMO</span>
      </h3>
      <div className="muted" style={{ marginBottom: 6 }}>
        Scenario: <b style={{ color: 'var(--text)' }}>Chandigarh Flood</b>
      </div>
      <div className="seg" style={{ marginBottom: 6 }}>
        {(['ONLINE', 'DEGRADED', 'OFFLINE'] as const).map((s) => (
          <button key={s} className={`${s}${world.network === s ? ` on ${s}` : ''}`} onClick={() => set(s)}>
            {s}
          </button>
        ))}
      </div>
      <label
        style={{
          display: 'flex',
          gap: 6,
          alignItems: 'center',
          fontSize: 12,
          color: 'var(--muted)',
          marginBottom: 8,
        }}
      >
        <input
          type="checkbox"
          checked={world.gatewayAvailable}
          onChange={(e) => setNetwork(world.network, e.target.checked)}
        />
        Gateway backhaul available (satellite van)
      </label>
      <div style={{ display: 'flex', gap: 6 }}>
        <button className="btn primary" style={{ flex: 1 }} disabled={busy} onClick={() => advance()}>
          {world.step < steps.length ? `ADVANCE · STEP ${world.step + 1}/${steps.length}` : 'RADIO ROUND'}
        </button>
        <button className="btn" onClick={() => tick()}>
          Tick
        </button>
        <button className="btn danger" onClick={() => resetDemo()}>
          Reset
        </button>
      </div>
      <ol className="steps">
        {steps.map((s, i) => (
          <li key={s.step} className={i < world.step ? 'done' : i === world.step ? 'next' : ''}>
            <span>{i < world.step ? '✓' : s.step}</span>
            <span>{s.label}</span>
          </li>
        ))}
      </ol>
    </div>
  );
}

export function ResourcesPanel() {
  const { world } = useApp();
  const types = ['AMBULANCE', 'BOAT', 'RESCUE_TEAM', 'FIRE_VEHICLE'];
  return (
    <div className="panel">
      <h3>RESPONDERS & RESOURCES</h3>
      <table className="tbl">
        <thead>
          <tr>
            <th>Unit</th>
            <th>Status</th>
            <th>Base</th>
          </tr>
        </thead>
        <tbody>
          {world.resources
            .filter((r) => types.includes(r.type))
            .map((r) => (
              <tr key={r.id}>
                <td>
                  {r.name}
                  {r.humanOperated && <span className="faint"> · app</span>}
                </td>
                <td>
                  <span
                    className={`chip ${r.status === 'AVAILABLE' ? 'ok' : r.status === 'UNAVAILABLE' ? 'bad' : 'info'}`}
                  >
                    {r.status.replace('_', ' ')}
                  </span>
                </td>
                <td className="muted" style={{ fontSize: 11 }}>
                  {r.base}
                </td>
              </tr>
            ))}
        </tbody>
      </table>
    </div>
  );
}

export function SheltersPanel() {
  const { world } = useApp();
  return (
    <div className="panel">
      <h3>SHELTERS</h3>
      {world.shelters.map((s) => {
        const pct = s.occupancy / s.capacity;
        const col = s.hazardName
          ? 'var(--faint)'
          : pct >= 1
            ? 'var(--bad)'
            : pct >= 0.85
              ? 'var(--warn)'
              : 'var(--ok)';
        return (
          <div key={s.id} style={{ padding: '4px 0' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12 }}>
              <span>{s.name.replace(' (DEMO shelter)', '')}</span>
              <span className="mono" style={{ fontSize: 11 }}>
                {s.occupancy}/{s.capacity}
              </span>
            </div>
            <div className="bar">
              <i style={{ width: `${Math.min(100, pct * 100)}%`, background: col }} />
            </div>
            {(s.hazardName || pct >= 0.85) && (
              <div style={{ fontSize: 10.5, color: col, marginTop: 1 }}>
                {s.hazardName ? `UNSAFE - inside ${s.hazardName}` : pct >= 1 ? 'FULL' : 'NEAR CAPACITY'}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
