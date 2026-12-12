import { useEffect } from 'react';
import { useApp } from '../state/store';
import { MapView } from '../map/MapView';
import { hhmmss } from '../lib/format';

export function RelayPage() {
  const { world, selectedPacketId, selectPacket } = useApp();
  const packets = [...world.packets.values()].sort((a, b) => b.createdAt - a.createdAt);
  const pkt =
    (selectedPacketId && world.packets.get(selectedPacketId)) ||
    packets.find((p) => p.type === 'SOS') ||
    packets[0];
  useEffect(() => {
    // Highlight the default packet's path on the mesh map.
    if (!selectedPacketId && pkt) selectPacket(pkt.id);
  }, [selectedPacketId, pkt, selectPacket]);
  const trace = pkt ? world.trace.filter((t) => t.packetId === pkt.id) : [];
  const label = (id: string) => world.devices.find((d) => d.id === id)?.label.replace(' (sim)', '') ?? id;
  const created = trace.find((t) => t.kind === 'CREATE');
  const hops = trace.filter((t) => t.kind === 'HOP');
  const upload = trace.find((t) => t.kind === 'UPLOAD');
  const triaged = trace.find((t) => t.kind === 'TRIAGED');
  const ack = trace.find((t) => t.kind === 'ACK_AT_ORIGIN');
  // The path actually taken to the server (from the uploaded copy), falling back to the frontier.
  const path = pkt?.uploadedBy ? pkt.path.slice(0, pkt.path.indexOf(pkt.uploadedBy) + 1) : (pkt?.path ?? []);
  const chainHops = path.slice(1).map((dev) => hops.find((h) => h.to === dev));

  return (
    <div className="relay">
      <aside className="col left">
        <div className="col-head">
          <span>PACKETS · STORE-AND-FORWARD</span>
          <span className="chip violet">SIMULATED MESH</span>
        </div>
        <div className="scroll">
          <table className="tbl">
            <thead>
              <tr>
                <th>Packet</th>
                <th>Status</th>
                <th>Hops</th>
              </tr>
            </thead>
            <tbody>
              {packets.map((p) => (
                <tr
                  key={p.id}
                  className={p.id === pkt?.id ? 'sel' : ''}
                  onClick={() => selectPacket(p.id)}
                  style={{ cursor: 'pointer' }}
                >
                  <td>
                    <div className="mono" style={{ fontSize: 11 }}>
                      {p.id}
                    </div>
                    <div className="muted" style={{ fontSize: 11 }}>
                      {p.type} · {label(p.origin)}
                    </div>
                  </td>
                  <td>
                    <span
                      className={`chip ${p.status === 'DELIVERED' || p.status === 'ACKNOWLEDGED' ? 'ok' : p.status === 'RELAYING' ? 'violet' : 'warn'}`}
                    >
                      {p.status}
                    </span>
                  </td>
                  <td className="mono">{p.hops}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {!packets.length && <div className="panel muted">No packets yet - advance the simulation.</div>}
        </div>
      </aside>
      <section style={{ display: 'grid', gridTemplateRows: 'auto 1fr', minHeight: 0 }}>
        <div style={{ background: 'var(--panel)', borderBottom: '1px solid var(--line)' }}>
          {pkt && (
            <>
              <div
                style={{
                  padding: '12px 16px 0',
                  display: 'flex',
                  gap: 10,
                  alignItems: 'baseline',
                  flexWrap: 'wrap',
                }}
              >
                <b style={{ fontSize: 14 }}>Relay path</b>
                <span className="mono">{pkt.id}</span>
                <span className="muted">
                  {pkt.label} · priority {pkt.type === 'SOS' ? 'P1' : 'P3'} · hop count {pkt.hops} · TTL at
                  upload {pkt.ttlAtUpload ?? '-'}
                </span>
                {pkt.duplicatesAtServer > 0 && (
                  <span className="chip ok">
                    {pkt.duplicatesAtServer} duplicate upload(s) dropped by server
                  </span>
                )}
              </div>
              <div className="chain" data-testid="relay-chain">
                <Node
                  kind="origin"
                  k="CITIZEN (NO SIGNAL)"
                  name={label(pkt.origin)}
                  lines={[created ? `created ${hhmmss(created.at)}` : '', 'STORED LOCALLY']}
                />
                {path.slice(1).map((dev, i) => {
                  const h = chainHops[i];
                  return (
                    <Hop
                      key={dev}
                      live={!!h}
                      text={h ? `hop ${h.hop} · TTL ${h.ttl}` : 'pending'}
                      sub={h ? hhmmss(h.at) : ''}
                    >
                      <Node
                        kind={world.devices.find((d) => d.id === dev)?.gateway ? 'gw' : ''}
                        k={world.devices.find((d) => d.id === dev)?.gateway ? 'GATEWAY' : 'NEARBY PHONE'}
                        name={label(dev)}
                        lines={[
                          world.devices.find((d) => d.id === dev)?.gateway
                            ? upload
                              ? 'backhaul restored'
                              : 'no backhaul - holding'
                            : 'relayed',
                        ]}
                      />
                    </Hop>
                  );
                })}
                <Hop
                  live={!!upload}
                  text={upload ? 'uploaded' : 'waiting for gateway'}
                  sub={upload ? hhmmss(upload.at) : ''}
                >
                  <Node
                    kind="cloud"
                    k="CLOUD"
                    name="Sync API"
                    lines={[
                      upload ? `checksum OK · ACCEPTED` : 'not received',
                      pkt.duplicatesAtServer ? `${pkt.duplicatesAtServer} duplicates ignored` : '',
                    ]}
                  />
                </Hop>
                <Hop
                  live={!!triaged}
                  text={triaged ? 'clustered + triaged' : ''}
                  sub={triaged ? hhmmss(triaged.at) : ''}
                >
                  <Node
                    kind="cloud"
                    k="COMMAND CENTRE"
                    name={pkt.incidentId ?? 'Incident'}
                    lines={[
                      triaged?.detail ?? 'awaiting delivery',
                      ack ? `ACK back at origin ${hhmmss(ack.at)}` : '',
                    ]}
                  />
                </Hop>
              </div>
            </>
          )}
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 360px', minHeight: 0 }}>
          <MapView focus="mesh" />
          <div className="col right">
            <div className="col-head">RELAY EVENT LOG</div>
            <div className="scroll">
              <ul className="tl" style={{ padding: '8px 12px' }}>
                {world.trace
                  .slice()
                  .reverse()
                  .slice(0, 60)
                  .map((t, i) => (
                    <li key={i}>
                      <span className="t">{hhmmss(t.at).slice(0, 5)}</span>
                      <span>
                        <b>{t.kind.replace(/_/g, ' ')}</b>{' '}
                        <span className="muted">
                          {t.from ? label(t.from) : ''}
                          {t.to ? ` → ${label(t.to)}` : ''}
                          {t.hop != null ? ` · hop ${t.hop}` : ''} {t.detail ?? ''}
                        </span>
                        <div className="faint mono" style={{ fontSize: 10 }}>
                          {t.packetId}
                        </div>
                      </span>
                    </li>
                  ))}
              </ul>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}

function Node({ kind, k, name, lines }: { kind: string; k: string; name: string; lines: string[] }) {
  return (
    <div className={`node ${kind}`}>
      <div className="nk">{k}</div>
      <div className="nn">{name}</div>
      {lines.filter(Boolean).map((l) => (
        <div key={l} className="muted" style={{ fontSize: 11 }}>
          {l}
        </div>
      ))}
    </div>
  );
}

function Hop({
  live,
  text,
  sub,
  children,
}: {
  live: boolean;
  text: string;
  sub: string;
  children: React.ReactNode;
}) {
  return (
    <>
      <div className={`link${live ? ' live' : ''}`}>
        <span>{text}</span>
        <div className="arrow" />
        <span className="faint">{sub}</span>
      </div>
      {children}
    </>
  );
}
