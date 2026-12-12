/**
 * Browser rendering of the citizen / responder app screens, driven by the same demo
 * world (the real SOS packet, the real evacuation plan). Labelled as a UI prototype:
 * the Android app implements these screens in React Native.
 */
import { connectivityLabel, dictionaryTranslate, planEvacuation, pointInGeometry } from '@disaster-os/shared';
import { useApp } from '../state/store';
import { hhmm } from '../lib/format';

const RANK = { ASSIGNED: 1, ACCEPTED: 2, EN_ROUTE: 3, ON_SCENE: 4, RESOLVED: 5 } as const;
const MISSION_BUTTONS = [
  ['ACCEPT', 'ACCEPTED'],
  ['EN ROUTE', 'EN_ROUTE'],
  ['ON SCENE', 'ON_SCENE'],
  ['RESOLVE', 'RESOLVED'],
] as const;

export function MobilePage() {
  const { world, version, busy, showPlannedRoute, showRoute, setMissionStatus, setView, select, flash } =
    useApp();
  void version;
  const citizen = world.devices.find((d) => d.id === 'SIM-A');
  if (!citizen)
    return (
      <div className="panel muted" style={{ margin: 26 }}>
        Waiting for the simulation&apos;s virtual phones…
      </div>
    );
  const peers = world.peersOf(citizen.id).length;
  const hasNet = world.hasInternet(citizen);
  const conn = connectivityLabel(hasNet ? 'ONLINE' : peers ? 'P2P_OFFLINE' : 'FULL_OFFLINE', peers);
  const sos = [...world.packets.values()].find((p) => p.type === 'SOS');
  const trace = sos ? world.trace.filter((t) => t.packetId === sos.id) : [];
  const flood = world.alerts.find((a) => a.id === 'ALT-FLOOD-SUKHNA' && a.status === 'ACTIVE');
  const inside = flood ? pointInGeometry(citizen.lat, citizen.lng, flood.polygon) : false;
  const plan = planEvacuation(
    world.graph,
    world.model(),
    world.hazards.map((h) => ({
      id: h.id,
      name: h.name,
      severity: h.severity,
      polygon: h.geometry as never,
    })),
    { lat: citizen.lat, lng: citizen.lng },
    world.shelters.map((s) => ({
      id: s.id,
      name: s.name,
      lat: s.lat,
      lng: s.lng,
      capacity: s.capacity,
      currentOccupancy: s.occupancy,
      status: s.occupancy >= s.capacity ? 'FULL' : 'OPEN',
      accessibility: s.accessible,
      medicalSupport: s.medicalSupport,
    })),
    { people: 4 },
  );
  const best = plan.best;
  const bestShelter = best ? world.shelters.find((s) => s.id === best.shelter.id) : undefined;
  const shelterName = best ? best.shelter.name.replace(' (DEMO shelter)', '') : '';
  const mission = world.assignments.find((a) => a.resourceId === 'RT-07' && a.status !== 'RESOLVED');
  const missionInc = mission ? world.incidents.get(mission.incidentId) : undefined;
  const connCls = conn.indicator === 'green' ? 'green' : conn.indicator === 'red' ? 'red' : 'orange';
  const emoji = { green: '🟢', yellow: '🟡', orange: '🟠', red: '🔴' }[conn.indicator];
  const at = (k: string) => trace.find((t) => t.kind === k)?.at;
  const hi = flood ? dictionaryTranslate('Flood warning', 'hi').text : '';

  const ladder = [
    { k: 'CREATED', done: !!sos, t: sos ? hhmm(sos.createdAt) : '', note: 'GPS 30.6990, 76.8148 attached' },
    {
      k: 'STORED LOCALLY',
      done: !!sos,
      t: sos ? hhmm(sos.createdAt) : '',
      note: 'Saved on this phone - survives restarts',
    },
    {
      k: 'RELAYING',
      done: !!sos && sos.hops > 0,
      t: at('HOP') ? hhmm(at('HOP')!) : '',
      note:
        sos && sos.hops > 0
          ? sos.uploadedBy
            ? `Relayed ${sos.hops} hops to a gateway phone`
            : `Passed to nearby phones · ${sos.hops} hop${sos.hops === 1 ? '' : 's'} so far`
          : 'Looking for nearby phones',
    },
    {
      k: 'DELIVERED',
      done: !!sos?.originAcked,
      t: at('ACK_AT_ORIGIN') ? hhmm(at('ACK_AT_ORIGIN')!) : '',
      note: sos?.originAcked
        ? 'Server acknowledged - ACK came back through the mesh'
        : 'Only shown after the server acknowledges',
    },
    {
      k: 'ACKNOWLEDGED',
      done: sos?.status === 'ACKNOWLEDGED',
      t: '',
      note:
        sos?.status === 'ACKNOWLEDGED'
          ? 'Command centre assigned rescuers'
          : 'Waiting for the command centre',
    },
  ];
  const firstTodo = ladder.findIndex((l) => !l.done);

  return (
    <div className="phones" data-testid="phones">
      <div>
        <div className="phone">
          <div className="sb">
            <span>{hhmm(world.now())}</span>
            <span>{hasNet ? 'LTE' : 'No service'} · BT · 38%</span>
          </div>
          <div className={`conn ${connCls}`}>
            <span>
              {emoji} {conn.label}
            </span>
            <span style={{ fontSize: 11, fontWeight: 600 }}>
              {sos && !sos.originAcked ? '1 queued' : '0 queued'}
            </span>
          </div>
          {flood && (
            <div
              style={{
                margin: '0 12px',
                padding: 10,
                borderRadius: 10,
                background: '#3a1206',
                border: '1px solid #8a3a12',
              }}
            >
              <div style={{ fontWeight: 800, color: '#ffb36b', fontSize: 13 }}>⚠ {flood.title}</div>
              <div style={{ fontSize: 11.5, color: '#ffd7b3' }}>
                {flood.severity} · {inside ? 'You are inside the affected area' : 'Nearby'} · {hi}
              </div>
            </div>
          )}
          <div
            style={{
              textAlign: 'center',
              marginTop: 8,
              fontWeight: 800,
              letterSpacing: '0.14em',
              color: '#ff8d8f',
            }}
          >
            DISASTER MODE
          </div>
          <div className="sosbtn">SOS</div>
          <div className="tiles">
            {[
              ['📝', 'Report'],
              ['⚠️', 'Alerts'],
              ['🧭', 'Safe Route'],
              ['🏠', 'Shelter'],
              ['✅', "I'm Safe"],
              ['👪', 'Family'],
              ['🗺️', 'Offline Map'],
              ['ℹ️', 'Emergency Info'],
              ['🎒', 'Prepare'],
            ].map(([ic, t]) => (
              <div className="tile" key={t}>
                <span className="ic">{ic}</span>
                {t}
              </div>
            ))}
          </div>
        </div>
        <div className="phone-cap">
          Citizen home ·{' '}
          {hasNet ? 'connected' : peers ? `offline, Nearby mesh with ${peers} phones` : 'offline, no peers'}
        </div>
      </div>

      <div>
        <div className="phone">
          <div className="sb">
            <span>SOS status</span>
            <span>{conn.label}</span>
          </div>
          <div
            style={{
              margin: '6px 14px',
              padding: 12,
              borderRadius: 12,
              background: '#2a0b0d',
              border: '1px solid #6a1c20',
            }}
          >
            <div style={{ fontWeight: 900, fontSize: 18, color: '#ff8d8f' }}>SOS · TRAPPED</div>
            <div style={{ fontSize: 12, color: '#f1c9ca' }}>
              4 people · 1 injured (critical) · water inside the house
            </div>
            <div className="mono" style={{ fontSize: 10.5, color: '#b08a8c', marginTop: 4 }}>
              {sos?.id ?? 'not created yet'}
            </div>
          </div>
          <ul className="ladder">
            {ladder.map((l, i) => (
              <li key={l.k}>
                <span className={`dot ${l.done ? 'done' : i === firstTodo ? 'now' : 'todo'}`}>
                  {l.done ? '✓' : i + 1}
                </span>
                <span>
                  <b style={{ color: l.done ? '#e6edf5' : '#8a99ab' }}>{l.k}</b>{' '}
                  <span style={{ float: 'right', color: '#8a99ab', fontSize: 11 }}>{l.t}</span>
                  <small>{l.note}</small>
                </span>
              </li>
            ))}
          </ul>
          <div style={{ margin: '4px 14px', fontSize: 11.5, color: '#9fb0c3' }}>
            &ldquo;Saved locally. Will send when connectivity returns.&rdquo; - we never show DELIVERED
            without a server acknowledgement.
          </div>
        </div>
        <div className="phone-cap">SOS delivery ladder (live from the relay engine)</div>
      </div>

      <div>
        <div className="phone">
          <div className="sb">
            <span>Alert</span>
            <span>{conn.label}</span>
          </div>
          <div
            style={{
              margin: '6px 12px',
              padding: 12,
              borderRadius: 12,
              background: '#34200a',
              border: '1px solid #8a5a12',
            }}
          >
            <div style={{ fontWeight: 900, color: '#ffc46b', fontSize: 16 }}>FLOOD WARNING</div>
            <div style={{ fontSize: 12.5, color: '#ffe2b8' }}>Sukhna Choe · Severity SEVERE · Immediate</div>
            <div style={{ marginTop: 6, fontWeight: 700, color: inside ? '#ff9b8a' : '#9fe3b8' }}>
              {inside ? 'You are inside the affected area' : 'You are outside the affected area'}
            </div>
          </div>
          <div
            style={{
              margin: '4px 12px',
              padding: 12,
              borderRadius: 12,
              background: '#0e1b28',
              border: '1px solid #24405e',
            }}
          >
            <div style={{ fontSize: 11, letterSpacing: '0.1em', color: '#8fb3d9' }}>ACTION</div>
            <div style={{ fontWeight: 800, fontSize: 15, marginTop: 2 }}>
              {best ? `Move to ${best.shelter.name.replace(' (DEMO shelter)', '')}` : 'Move to higher ground'}
            </div>
            {best?.route && (
              <div style={{ fontSize: 12, color: '#b9cadb', marginTop: 4 }}>
                {(best.route.distanceM / 1000).toFixed(1)} km · ~{best.route.etaMin} min ·{' '}
                {best.remainingCapacity} places left
                <div style={{ color: '#8a99ab' }}>{best.route.viaSummary}</div>
              </div>
            )}
            <div style={{ fontSize: 11, letterSpacing: '0.1em', color: '#ff9b8a', marginTop: 8 }}>AVOID</div>
            <div style={{ fontSize: 12.5 }}>
              {(flood?.avoidRoads ?? ['Madhya Marg', 'Purv Marg', 'NH5']).join(' · ')}
            </div>
            <div style={{ fontSize: 10.5, color: '#6f8196', marginTop: 6 }}>
              {plan.candidates.filter((c) => c.excludedReason).length} shelters excluded (full / unsafe / too
              small) · computed offline
            </div>
          </div>
          <div style={{ display: 'grid', gap: 8, margin: '10px 12px' }}>
            <button
              className="btn primary"
              style={{ padding: 12, fontSize: 14 }}
              disabled={!best?.route}
              onClick={() => {
                if (!best?.route) return;
                select(null);
                showPlannedRoute(`Evacuation: Citizen A -> ${shelterName}`, best.route);
                setView('overview');
              }}
            >
              VIEW SAFE ROUTE
            </button>
            <button
              className="btn"
              style={{ padding: 12, fontSize: 14 }}
              disabled={!bestShelter}
              onClick={() =>
                bestShelter &&
                flash(
                  `${shelterName}: ${best?.remainingCapacity ?? 0} places left · water ${bestShelter.water}, food ${bestShelter.food}, medical kits ${bestShelter.medical}${bestShelter.accessible ? ' · wheelchair accessible' : ''}`,
                )
              }
            >
              VIEW SHELTER
            </button>
            <button
              className="btn ok"
              style={{ padding: 12, fontSize: 14 }}
              onClick={() =>
                flash(
                  'On the phone this queues a SAFETY_CHECKIN (relayed over the mesh if offline). Family see "safe" and the sector only, never the exact location.',
                )
              }
            >
              I&apos;M SAFE
            </button>
          </div>
        </div>
        <div className="phone-cap">Alert → action · evacuation planned offline</div>
      </div>

      <div>
        <div className="phone">
          <div className="sb">
            <span>Rescue Team 07</span>
            <span>Responder</span>
          </div>
          <div style={{ padding: '8px 14px', fontWeight: 900, letterSpacing: '0.12em' }}>MY MISSIONS</div>
          {mission && missionInc ? (
            <div
              style={{
                margin: '0 12px',
                padding: 12,
                borderRadius: 12,
                background: '#1a0f12',
                border: '1px solid #6a1c20',
              }}
            >
              <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
                <span className={`prio ${missionInc.priority}`}>{missionInc.priority}</span>
                <span className="mono">{missionInc.id}</span>
                <span className="chip info" style={{ marginLeft: 'auto' }}>
                  {mission.status.replace('_', ' ')}
                </span>
              </div>
              <div style={{ fontWeight: 750, marginTop: 6 }}>{missionInc.title}</div>
              <div style={{ fontSize: 12, color: '#c8d3df', marginTop: 4 }}>
                👥 {missionInc.people} people · ✚ {missionInc.injured} injured
                {missionInc.critical ? ' (critical)' : ''}
              </div>
              <div style={{ fontSize: 12, color: '#c8d3df' }}>
                {mission.distanceKm} km · ETA {mission.etaMin} min · {mission.route?.viaSummary}
              </div>
              {mission.route?.avoided.filter((a) => a.verdict === 'BLOCKED').length ? (
                <div style={{ fontSize: 11.5, color: '#ffb36b', marginTop: 4 }}>
                  Route avoids:{' '}
                  {mission.route.avoided
                    .filter((a) => a.verdict === 'BLOCKED')
                    .map((a) => a.name)
                    .join(', ')}{' '}
                  (closed)
                </div>
              ) : null}
            </div>
          ) : (
            <div style={{ margin: 14, color: '#8a99ab' }}>No missions assigned.</div>
          )}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8, margin: 12 }}>
            {MISSION_BUTTONS.map(([b, status]) => (
              <button
                key={b}
                className={`btn ${mission && RANK[status] === RANK[mission.status] + 1 ? 'primary' : ''}`}
                style={{ padding: 12 }}
                disabled={!mission || busy || RANK[status] <= RANK[mission.status]}
                onClick={() => mission && void setMissionStatus(mission.id, status)}
              >
                {b}
              </button>
            ))}
          </div>
          <button
            className="btn"
            style={{ margin: '0 12px', padding: 10 }}
            disabled={!mission}
            onClick={async () => {
              if (!mission) return;
              select(mission.incidentId);
              await showRoute(mission.resourceId, mission.incidentId);
              setView('overview');
            }}
          >
            OPEN ROUTE (works offline)
          </button>
          <div style={{ margin: '10px 14px', fontSize: 11.5, color: '#9fb0c3' }}>
            Status updates queue offline and relay through the mesh like an SOS.
          </div>
        </div>
        <div className="phone-cap">Responder mission</div>
      </div>
    </div>
  );
}
