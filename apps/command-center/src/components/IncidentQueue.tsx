import { useMemo, useState } from 'react';
import { useApp } from '../state/store';
import { TYPE_LABEL, type WIncident } from '../demo/world';
import { BADGE, ago } from '../lib/format';

const ORDER = { P1: 0, P2: 1, P3: 2 };

export function IncidentQueue() {
  const { world, version, selectedId, select } = useApp();
  const [filter, setFilter] = useState<'ALL' | 'P1' | 'P2' | 'P3'>('ALL');
  const list = useMemo(
    () =>
      [...world.incidents.values()]
        .filter((i) => i.status !== 'RESOLVED')
        .filter((i) => filter === 'ALL' || i.priority === filter)
        .sort((a, b) => ORDER[a.priority] - ORDER[b.priority] || b.priorityScore - a.priorityScore),
    [world, version, filter], // eslint-disable-line react-hooks/exhaustive-deps
  );
  const resolved = [...world.incidents.values()].filter((i) => i.status === 'RESOLVED').length;
  return (
    <aside className="col left">
      <div className="col-head">
        <span>PRIORITY INCIDENT QUEUE</span>
        <span className="faint">{resolved} resolved</span>
      </div>
      <div className="filters">
        {(['ALL', 'P1', 'P2', 'P3'] as const).map((f) => (
          <button key={f} className={filter === f ? 'on' : ''} onClick={() => setFilter(f)}>
            {f}
          </button>
        ))}
      </div>
      <div className="scroll">
        {list.map((i) => (
          <Card key={i.id} i={i} sel={i.id === selectedId} onClick={() => select(i.id)} now={world.now()} />
        ))}
      </div>
    </aside>
  );
}

function Card({ i, sel, onClick, now }: { i: WIncident; sel: boolean; onClick: () => void; now: number }) {
  const badge = BADGE[i.verification]!;
  const stale =
    i.stale ??
    (now - i.lastReportAt > 6 * 3600_000 &&
      ['UNVERIFIED', 'CORROBORATED', 'DISPUTED'].includes(i.verification));
  return (
    <div className={`card${sel ? ' sel' : ''}`} onClick={onClick}>
      <div className="row">
        <span className={`prio ${i.priority}`}>{i.priority}</span>
        <span className="mono" style={{ fontSize: 11.5 }}>
          {i.id}
        </span>
        {i.isSos && <span className="sos-tag">SOS</span>}
        <span style={{ flex: 1 }} />
        <span className="faint" style={{ fontSize: 11 }}>
          {ago(i.lastReportAt, now)}
        </span>
      </div>
      <div className="title">{i.title}</div>
      <div className="meta">
        <span>{TYPE_LABEL[i.type]}</span>
        {i.people > 0 && <span>👥 {i.people}</span>}
        {i.injured > 0 && (
          <span style={{ color: i.critical ? 'var(--p1)' : undefined }}>
            ✚ {i.injured} injured{i.critical ? ' (critical)' : ''}
          </span>
        )}
        {i.reportCount > 1 && <span>{i.reportCount} reports merged</span>}
      </div>
      <div className="row" style={{ marginTop: 5, flexWrap: 'wrap', gap: 4 }}>
        <span className={`chip ${badge.cls}`}>{badge.text}</span>
        {stale && <span className="chip bad">STALE</span>}
        {!i.priorityConfirmed && <span className="chip violet">AI SUGGESTED</span>}
        <span className="chip">{i.status.replace('_', ' ')}</span>
      </div>
    </div>
  );
}
