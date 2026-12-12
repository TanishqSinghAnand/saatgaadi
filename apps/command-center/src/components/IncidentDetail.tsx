import { useMemo, useState } from 'react';
import { useApp } from '../state/store';
import { TYPE_LABEL, type Priority } from '../demo/world';
import { BADGE, ago, confidenceLabel, hhmm } from '../lib/format';

const VERDICT_CLS: Record<string, string> = {
  BLOCKED: 'solid-bad',
  'HIGH RISK': 'bad',
  CAUTION: 'warn',
  SAFE: 'ok',
};

export function IncidentDetail() {
  const { world, version, selectedId, select, confirmPriority, assign, showRoute, routeOverlay, clearRoute } =
    useApp();
  const [changing, setChanging] = useState(false);
  const inc = selectedId ? world.incidents.get(selectedId) : undefined;
  const recs = useMemo(() => (inc ? world.recommend(inc) : []), [inc, world, version]); // eslint-disable-line react-hooks/exhaustive-deps
  const [rejected, setRejected] = useState<Record<string, boolean>>({});
  if (!inc) return null;
  const now = world.now();
  const badge = BADGE[inc.verification]!;
  const reports = world.reportsOf(inc.id);
  const assignments = world.assignments.filter((a) => a.incidentId === inc.id);
  const timeline = world.timeline(inc.id);
  const picks = recs
    .map((r) => r.candidates[0])
    .filter((c): c is NonNullable<typeof c> => !!c && !rejected[c.resource.id]);
  const conf = confidenceLabel(inc.confidence);

  return (
    <div className="drawer" data-testid="incident-detail">
      <div className="drawer-head">
        <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
          <span className={`prio ${inc.priority}`}>{inc.priority}</span>
          <span className="mono">{inc.id}</span>
          {inc.isSos && <span className="sos-tag">SOS</span>}
          <span className="chip">{inc.status.replace('_', ' ')}</span>
          <span style={{ flex: 1 }} />
          <button className="btn" style={{ padding: '2px 8px' }} onClick={() => select(null)}>
            ✕
          </button>
        </div>
        <h2>{inc.title}</h2>
        <div className="muted" style={{ fontSize: 12 }}>
          {TYPE_LABEL[inc.type]} · {inc.area} · {inc.lat.toFixed(4)}, {inc.lng.toFixed(4)}
          {inc.hazardName && <span style={{ color: 'var(--p1)' }}> · inside {inc.hazardName}</span>}
        </div>
      </div>
      <div className="scroll">
        <div className="section">
          <div className="ai-box">
            <div className="ai-title">AI SUGGESTION · RULE ENGINE (triage-v1) · NOT VERIFIED</div>
            <div style={{ display: 'flex', alignItems: 'baseline', gap: 8, marginTop: 4 }}>
              <span style={{ fontSize: 13 }}>Priority</span>
              <span className={`prio ${inc.suggestedPriority}`}>{inc.suggestedPriority}</span>
              <span className="muted mono" style={{ fontSize: 11 }}>
                score {inc.priorityScore}
              </span>
              {inc.priorityConfirmed && (
                <span className="chip ok" style={{ marginLeft: 'auto' }}>
                  CONFIRMED {inc.priority}
                </span>
              )}
            </div>
            <ul className="reasons">
              {inc.priorityFactors
                .filter((f) => f.points > 0)
                .slice(0, 6)
                .map((f) => (
                  <li key={f.code}>
                    <span>+ {f.label}</span>
                    <span>+{f.points}</span>
                  </li>
                ))}
            </ul>
            {!inc.priorityConfirmed && !changing && (
              <div style={{ display: 'flex', gap: 6 }}>
                <button className="btn ok" onClick={() => confirmPriority(inc.id, inc.suggestedPriority)}>
                  CONFIRM {inc.suggestedPriority}
                </button>
                <button className="btn" onClick={() => setChanging(true)}>
                  CHANGE
                </button>
              </div>
            )}
            {changing && (
              <div style={{ display: 'flex', gap: 6 }}>
                {(['P1', 'P2', 'P3'] as Priority[]).map((p) => (
                  <button
                    key={p}
                    className="btn"
                    onClick={() => {
                      confirmPriority(inc.id, p);
                      setChanging(false);
                    }}
                  >
                    Set {p}
                  </button>
                ))}
              </div>
            )}
            <div className="faint" style={{ fontSize: 10.5, marginTop: 6 }}>
              Decision support only - the operator confirms or changes the priority.
            </div>
          </div>
        </div>

        <div className="section">
          <h4>PROVENANCE & TRUST</h4>
          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 8 }}>
            <span className={`chip ${badge.cls}`}>{badge.text}</span>
            <span className={`chip ${conf === 'HIGH' ? 'ok' : conf === 'MEDIUM' ? 'info' : 'warn'}`}>
              CONFIDENCE {conf}
            </span>
          </div>
          <div className="kv">
            <span className="k">Reports merged</span>
            <span className="v">{inc.reportCount}</span>
            <span className="k">Responder confirmations</span>
            <span className="v">{inc.responderConfirmations}</span>
            <span className="k">Last verified</span>
            <span className="v">
              {inc.lastVerifiedAt ? `${ago(inc.lastVerifiedAt, now)}` : 'not verified'}
            </span>
            <span className="k">Last report</span>
            <span className="v">{ago(inc.lastReportAt, now)}</span>
            <span className="k">People affected / injured</span>
            <span className="v">
              {inc.people} / {inc.injured}
              {inc.critical ? ' (critical)' : ''}
            </span>
          </div>
        </div>

        {(inc.claims.BLOCKED || inc.claims.OPEN) && (
          <div className="section">
            <div className="conflict">
              <div style={{ fontWeight: 750, fontSize: 11, letterSpacing: '0.08em', color: 'var(--warn)' }}>
                {inc.claims.BLOCKED && inc.claims.OPEN ? 'CONFLICTING INFORMATION' : 'ROAD STATUS EVIDENCE'}
              </div>
              <div style={{ display: 'flex', gap: 18, margin: '6px 0', fontSize: 13 }}>
                <span>
                  Blocked: <b>{inc.claims.BLOCKED ?? 0}</b>
                </span>
                <span>
                  Open: <b>{inc.claims.OPEN ?? 0}</b>
                </span>
              </div>
              <div className="muted" style={{ fontSize: 12 }}>
                Last responder verification:{' '}
                {inc.lastResponderVerificationAt ? ago(inc.lastResponderVerificationAt, now) : 'none'}
              </div>
              <div style={{ marginTop: 6, fontWeight: 700 }}>Recommendation: {inc.recommendation}</div>
            </div>
          </div>
        )}

        {recs.length > 0 && inc.status !== 'RESOLVED' && (
          <div className="section">
            <h4>SUGGESTED RESPONSE · ALLOCATION ENGINE</h4>
            {recs.map((need) => {
              const c = need.candidates[0];
              return (
                <div className="alloc-row" key={need.type}>
                  <div>
                    <div style={{ fontWeight: 650 }}>
                      {c ? c.resource.name : `No ${need.type.toLowerCase().replace('_', ' ')} available`}
                      {c && rejected[c.resource.id] && (
                        <span className="chip bad" style={{ marginLeft: 6 }}>
                          REJECTED
                        </span>
                      )}
                    </div>
                    <div className="muted" style={{ fontSize: 11.5 }}>
                      Need: {need.type.replace('_', ' ')} - {need.reason}
                    </div>
                    {c && (
                      <div style={{ fontSize: 11.5, marginTop: 2 }}>
                        {c.distanceKm} km · ETA {c.etaMin} min
                        {c.skillsMatched.length > 0 && (
                          <span style={{ color: 'var(--ok)' }}>
                            {' '}
                            · {c.skillsMatched.join(', ').replace('_', ' ').toLowerCase()}
                          </span>
                        )}
                        {c.avoided.length > 0 && (
                          <span style={{ color: 'var(--warn)' }}>
                            {' '}
                            · avoids {c.avoided.join(', ')} (closed)
                          </span>
                        )}
                        <div className="faint" style={{ fontSize: 10.5 }}>
                          {c.travel} · score {c.score}
                        </div>
                      </div>
                    )}
                  </div>
                  {c && (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                      {c.routable && (
                        <button
                          className="btn"
                          style={{ padding: '3px 8px' }}
                          onClick={() => void showRoute(c.resource.id, inc.id)}
                        >
                          Route
                        </button>
                      )}
                      <button
                        className="btn"
                        style={{ padding: '3px 8px' }}
                        onClick={() => setRejected((r) => ({ ...r, [c.resource.id]: !r[c.resource.id] }))}
                      >
                        {rejected[c.resource.id] ? 'Undo' : 'Reject'}
                      </button>
                    </div>
                  )}
                </div>
              );
            })}
            <button
              className="btn primary"
              style={{ width: '100%', marginTop: 8 }}
              disabled={!picks.length}
              onClick={() =>
                assign(
                  inc.id,
                  picks.map((p) => p.resource.id),
                )
              }
            >
              AUTO-ASSEMBLE RESPONSE ({picks.length} units)
            </button>
          </div>
        )}

        {routeOverlay && routeOverlay.incidentId === inc.id && (
          <div className="section" data-testid="route-panel">
            <h4 style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span>ROUTE · {routeOverlay.label}</span>
              <button className="btn" style={{ padding: '0 6px' }} onClick={clearRoute}>
                ✕
              </button>
            </h4>
            <div style={{ fontSize: 13, fontWeight: 650 }}>
              {(routeOverlay.route.distanceM / 1000).toFixed(1)} km · ETA {routeOverlay.route.etaMin} min ·{' '}
              {routeOverlay.route.viaSummary}
            </div>
            <ul className="road-list">
              {routeOverlay.route.avoided.map((r) => (
                <li key={`a-${r.name}`}>
                  <span>{r.name}</span>
                  <span className={`chip ${VERDICT_CLS[r.verdict]}`}>{r.verdict}</span>
                </li>
              ))}
              {routeOverlay.route.roads.slice(0, 6).map((r) => (
                <li key={`r-${r.name}`}>
                  <span>{r.name}</span>
                  <span className={`chip ${VERDICT_CLS[r.verdict]}`}>{r.verdict}</span>
                </li>
              ))}
            </ul>
            {routeOverlay.route.baseline && (
              <div className="muted" style={{ fontSize: 11.5, marginTop: 6 }}>
                Fastest road route would be {(routeOverlay.route.baseline.distanceM / 1000).toFixed(1)} km /{' '}
                {Math.round(routeOverlay.route.baseline.durationS / 60)} min but uses{' '}
                {routeOverlay.route.baseline.blockedRoads.join(', ') || 'high-risk roads'} - rejected.
              </div>
            )}
            <div className="faint" style={{ fontSize: 10.5, marginTop: 4 }}>
              {routeOverlay.route.provider} · graph {routeOverlay.route.graphVersion} · closures impassable,
              hazard zones penalised
            </div>
          </div>
        )}

        {assignments.length > 0 && (
          <div className="section">
            <h4>ASSIGNED UNITS</h4>
            {assignments.map((a) => {
              const r = world.resources.find((x) => x.id === a.resourceId)!;
              return (
                <div
                  key={a.id}
                  style={{ display: 'flex', justifyContent: 'space-between', padding: '3px 0' }}
                >
                  <span>
                    {r.name} <span className="faint">({r.responder ?? r.type})</span>
                  </span>
                  <span className={`chip ${a.status === 'RESOLVED' ? 'ok' : 'info'}`}>
                    {a.status.replace('_', ' ')}
                  </span>
                </div>
              );
            })}
          </div>
        )}

        <div className="section">
          <h4>REPORTS ({reports.length}) · ORIGINALS KEPT UNDER THE CLUSTER</h4>
          {reports.slice(-5).map((r) => (
            <div key={r.id} style={{ padding: '4px 0', borderTop: '1px solid var(--line)', fontSize: 12 }}>
              <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
                <span className={`chip ${r.source === 'CITIZEN' ? '' : 'ok'}`}>{r.source}</span>
                {r.roadClaim && (
                  <span className={`chip ${r.roadClaim === 'BLOCKED' ? 'bad' : 'ok'}`}>{r.roadClaim}</span>
                )}
                {r.hopCount > 0 && <span className="chip violet">RELAYED · {r.hopCount} HOPS</span>}
                <span className="faint" style={{ marginLeft: 'auto', fontSize: 11 }}>
                  {hhmm(r.reportedAt)}
                </span>
              </div>
              <div style={{ marginTop: 3 }}>&ldquo;{r.description}&rdquo;</div>
            </div>
          ))}
        </div>

        <div className="section">
          <h4>TIMELINE</h4>
          <ul className="tl">
            {timeline.map((e) => (
              <li key={e.id}>
                <span className="t">{hhmm(e.at)}</span>
                <span>
                  <b>{e.type.replace(/_/g, ' ')}</b> <span className="muted">· {e.actor}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
