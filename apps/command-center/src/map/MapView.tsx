import { basemap, places } from '@disaster-os/shared/data';
import { Map as MlMap, Marker, setWorkerUrl, type GeoJSONSource, type StyleSpecification } from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import { useEffect, useMemo, useRef, useState } from 'react';
import { useApp } from '../state/store';
import type { WorldView } from '../data/types';

setWorkerUrl(new URL('/maplibre/maplibre-gl-worker.mjs', window.location.origin).href);

type FC = GeoJSON.FeatureCollection;
const fc = (features: GeoJSON.Feature[]): FC => ({ type: 'FeatureCollection', features });
const pt = (lng: number, lat: number, props: Record<string, unknown>): GeoJSON.Feature => ({
  type: 'Feature',
  properties: props,
  geometry: { type: 'Point', coordinates: [lng, lat] },
});

const LAYERS = [
  { id: 'incidents', label: 'Incidents', color: '#ff4d4f' },
  { id: 'hazards', label: 'Hazard zones', color: '#ff3b30' },
  { id: 'alerts', label: 'Official alerts', color: '#ffb020' },
  { id: 'closures', label: 'Blocked roads', color: '#ff2d55' },
  { id: 'shelters', label: 'Shelters', color: '#34d17e' },
  { id: 'hospitals', label: 'Hospitals', color: '#e8eef6' },
  { id: 'resources', label: 'Responders & resources', color: '#4ea8ff' },
  { id: 'mesh', label: 'Communication nodes', color: '#b18cff' },
  { id: 'route', label: 'Routes', color: '#35e0ff' },
] as const;
type LayerId = (typeof LAYERS)[number]['id'];

const RESOURCE_COLOR: Record<string, string> = {
  AMBULANCE: '#f4f7fb',
  BOAT: '#4ea8ff',
  RESCUE_TEAM: '#ff9f1a',
  FIRE_VEHICLE: '#ff5d5d',
};

const baseStyle: StyleSpecification = {
  version: 8,
  sources: { base: { type: 'geojson', data: basemap } },
  layers: [
    { id: 'bg', type: 'background', paint: { 'background-color': '#0a0f15' } },
    {
      id: 'water-fill',
      type: 'fill',
      source: 'base',
      filter: ['==', ['get', 'layer'], 'water'],
      paint: { 'fill-color': '#0f2a44', 'fill-opacity': 0.8 },
    },
    {
      id: 'waterway',
      type: 'line',
      source: 'base',
      filter: ['==', ['get', 'layer'], 'waterway'],
      paint: { 'line-color': '#1f5d91', 'line-width': 1.6 },
    },
    {
      id: 'roads-minor',
      type: 'line',
      source: 'base',
      filter: [
        'all',
        ['==', ['get', 'layer'], 'road'],
        [
          'in',
          ['get', 'class'],
          ['literal', ['tertiary', 'tertiary_link', 'secondary_link', 'primary_link', 'trunk_link']],
        ],
      ],
      paint: {
        'line-color': '#1f2a36',
        'line-width': ['interpolate', ['linear'], ['zoom'], 11, 0.6, 15, 2.5],
      },
    },
    {
      id: 'roads-major',
      type: 'line',
      source: 'base',
      filter: [
        'all',
        ['==', ['get', 'layer'], 'road'],
        ['in', ['get', 'class'], ['literal', ['secondary', 'primary', 'trunk', 'motorway']]],
      ],
      paint: { 'line-color': '#2f3f51', 'line-width': ['interpolate', ['linear'], ['zoom'], 11, 1.1, 15, 4] },
    },
  ],
};

function buildData(
  w: WorldView,
  selectedId: string | null,
  routeOverlay: ReturnType<typeof useApp.getState>['routeOverlay'],
  selectedPacketId: string | null,
) {
  const incidents = fc(
    [...w.incidents.values()]
      .filter((i) => i.status !== 'RESOLVED')
      .map((i) =>
        pt(i.lng, i.lat, {
          id: i.id,
          priority: i.priority,
          reports: i.reportCount,
          sel: i.id === selectedId ? 1 : 0,
          sos: i.isSos ? 1 : 0,
        }),
      ),
  );
  const hazards = fc(
    w.hazards.map((h) => ({
      type: 'Feature',
      properties: { id: h.id, severity: h.severity },
      geometry: h.geometry,
    })),
  );
  const alerts = fc(
    w.alerts
      .filter((a) => a.status === 'ACTIVE' && a.severity !== 'MODERATE' && a.severity !== 'MINOR')
      .map((a) => ({
        type: 'Feature',
        properties: { id: a.id },
        geometry: { type: 'Polygon', coordinates: a.polygon },
      })),
  );
  const closureLines: GeoJSON.Feature[] = [];
  const closurePts: GeoJSON.Feature[] = [];
  for (const c of w.closures) {
    if (c.status === 'OPEN') continue;
    for (const eid of c.edgeIds) {
      const e = w.graph.edges[eid];
      if (e)
        closureLines.push({
          type: 'Feature',
          properties: { status: c.status },
          geometry: { type: 'LineString', coordinates: e.points.map(([la, ln]) => [ln, la]) },
        });
    }
    closurePts.push(pt(c.lng, c.lat, { status: c.status }));
  }
  const shelters = fc(
    w.shelters.map((s) =>
      pt(s.lng, s.lat, {
        id: s.id,
        state: s.hazardName
          ? 'unsafe'
          : s.occupancy >= s.capacity
            ? 'full'
            : s.occupancy / s.capacity >= 0.85
              ? 'near'
              : 'open',
      }),
    ),
  );
  const hospitals = fc(w.hospitals.map((h) => pt(h.lng, h.lat, { id: h.id })));
  const resources = fc(
    w.resources
      .filter((r) => RESOURCE_COLOR[r.type])
      .map((r) =>
        pt(r.lng, r.lat, { id: r.id, color: RESOURCE_COLOR[r.type], busy: r.status === 'AVAILABLE' ? 0 : 1 }),
      ),
  );
  const pkt = selectedPacketId ? w.packets.get(selectedPacketId) : undefined;
  const pathSet = new Set(pkt?.path ?? []);
  const devices = fc(
    w.devices.map((d) =>
      pt(d.lng, d.lat, {
        id: d.id,
        gateway: d.gateway ? 1 : 0,
        net: w.hasInternet(d) ? 1 : 0,
        onPath: pathSet.has(d.id) ? 1 : 0,
      }),
    ),
  );
  const links: GeoJSON.Feature[] = [];
  const seen = new Set<string>();
  for (const d of w.devices)
    for (const p of w.peersOf(d.id)) {
      const k = [d.id, p].sort().join('|');
      if (seen.has(k)) continue;
      seen.add(k);
      const o = w.devices.find((x) => x.id === p)!;
      const hot = pathSet.has(d.id) && pathSet.has(p) ? 1 : 0;
      links.push({
        type: 'Feature',
        properties: { hot },
        geometry: {
          type: 'LineString',
          coordinates: [
            [d.lng, d.lat],
            [o.lng, o.lat],
          ],
        },
      });
    }
  const routes: GeoJSON.Feature[] = [];
  if (routeOverlay?.route.found)
    routes.push({
      type: 'Feature',
      properties: { kind: 'safe' },
      geometry: { type: 'LineString', coordinates: routeOverlay.route.geometry },
    });
  return {
    incidents,
    hazards,
    alerts,
    closureLines: fc(closureLines),
    closurePts: fc(closurePts),
    shelters,
    hospitals,
    resources,
    devices,
    links: fc(links),
    routes: fc(routes),
  };
}

export function MapView({ focus = 'overview' }: { focus?: 'overview' | 'mesh' }) {
  const ref = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MlMap | null>(null);
  const markers = useRef<Marker[]>([]);
  const [ready, setReady] = useState(false);
  const [visible, setVisible] = useState<Record<LayerId, boolean>>(
    () => Object.fromEntries(LAYERS.map((l) => [l.id, true])) as Record<LayerId, boolean>,
  );
  const { world, version, selectedId, routeOverlay, selectedPacketId, select } = useApp();

  useEffect(() => {
    if (!ref.current) return;
    const map = new MlMap({
      container: ref.current,
      style: baseStyle,
      center: focus === 'mesh' ? [76.8168, 30.7012] : [76.807, 30.713],
      zoom: focus === 'mesh' ? 15.1 : 12.75,
      attributionControl: { compact: true, customAttribution: '© OpenStreetMap contributors' },
      canvasContextAttributes: { preserveDrawingBuffer: true },
    });
    mapRef.current = map;
    map.on('load', () => {
      const add = (id: string, data: FC) => map.addSource(id, { type: 'geojson', data });
      for (const id of [
        'hazards',
        'alerts',
        'closureLines',
        'closurePts',
        'shelters',
        'hospitals',
        'resources',
        'devices',
        'links',
        'routes',
        'incidents',
      ])
        add(id, fc([]));
      map.addLayer({
        id: 'hazards-fill',
        type: 'fill',
        source: 'hazards',
        paint: {
          'fill-color': ['match', ['get', 'severity'], 'SEVERE', '#ff3b30', '#ff8a00'],
          'fill-opacity': 0.2,
        },
      });
      map.addLayer({
        id: 'hazards-line',
        type: 'line',
        source: 'hazards',
        paint: {
          'line-color': ['match', ['get', 'severity'], 'SEVERE', '#ff5a52', '#ff9f1a'],
          'line-width': 1.2,
        },
      });
      map.addLayer({
        id: 'alerts-line',
        type: 'line',
        source: 'alerts',
        paint: { 'line-color': '#ffb020', 'line-width': 2, 'line-dasharray': [3, 2] },
      });
      map.addLayer({
        id: 'routes-casing',
        type: 'line',
        source: 'routes',
        layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: { 'line-color': '#062b36', 'line-width': 9 },
      });
      map.addLayer({
        id: 'routes-line',
        type: 'line',
        source: 'routes',
        layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: { 'line-color': '#35e0ff', 'line-width': 4.5 },
      });
      map.addLayer({
        id: 'closures-line',
        type: 'line',
        source: 'closureLines',
        paint: {
          'line-color': ['match', ['get', 'status'], 'CLOSED', '#ff2d55', '#ff9f1a'],
          'line-width': 5,
        },
      });
      map.addLayer({
        id: 'closures-pt',
        type: 'circle',
        source: 'closurePts',
        paint: {
          'circle-radius': 7,
          'circle-color': '#0a0f15',
          'circle-stroke-color': ['match', ['get', 'status'], 'CLOSED', '#ff2d55', '#ff9f1a'],
          'circle-stroke-width': 3,
        },
      });
      map.addLayer({
        id: 'links-line',
        type: 'line',
        source: 'links',
        paint: {
          'line-color': ['case', ['==', ['get', 'hot'], 1], '#b18cff', '#5b4a86'],
          'line-width': ['case', ['==', ['get', 'hot'], 1], 3, 1.2],
          'line-dasharray': [2, 2],
        },
      });
      map.addLayer({
        id: 'devices-pt',
        type: 'circle',
        source: 'devices',
        paint: {
          'circle-radius': ['case', ['==', ['get', 'gateway'], 1], 7, 5],
          'circle-color': ['case', ['==', ['get', 'net'], 1], '#34d17e', '#b18cff'],
          'circle-stroke-color': '#0a0f15',
          'circle-stroke-width': 2,
        },
      });
      map.addLayer({
        id: 'hospitals-pt',
        type: 'circle',
        source: 'hospitals',
        paint: {
          'circle-radius': 5,
          'circle-color': '#e8eef6',
          'circle-stroke-color': '#ff4d4f',
          'circle-stroke-width': 2.5,
        },
      });
      map.addLayer({
        id: 'shelters-pt',
        type: 'circle',
        source: 'shelters',
        paint: {
          'circle-radius': 7,
          'circle-color': [
            'match',
            ['get', 'state'],
            'open',
            '#34d17e',
            'near',
            '#ffb020',
            'full',
            '#ff5d5d',
            '#6b7a8c',
          ],
          'circle-stroke-color': '#0a0f15',
          'circle-stroke-width': 2,
        },
      });
      map.addLayer({
        id: 'resources-pt',
        type: 'circle',
        source: 'resources',
        paint: {
          'circle-radius': 5.5,
          'circle-color': ['get', 'color'],
          'circle-stroke-color': ['case', ['==', ['get', 'busy'], 1], '#35e0ff', '#0a0f15'],
          'circle-stroke-width': 2,
        },
      });
      map.addLayer({
        id: 'incidents-halo',
        type: 'circle',
        source: 'incidents',
        filter: ['==', ['get', 'sel'], 1],
        paint: {
          'circle-radius': 20,
          'circle-color': '#4ea8ff',
          'circle-opacity': 0.25,
          'circle-stroke-color': '#4ea8ff',
          'circle-stroke-width': 2,
        },
      });
      map.addLayer({
        id: 'incidents-pt',
        type: 'circle',
        source: 'incidents',
        paint: {
          'circle-radius': ['+', 7, ['min', 7, ['get', 'reports']]],
          'circle-color': ['match', ['get', 'priority'], 'P1', '#ff4d4f', 'P2', '#ff9f1a', '#f2d24b'],
          'circle-stroke-color': ['case', ['==', ['get', 'sos'], 1], '#ffffff', '#0a0f15'],
          'circle-stroke-width': ['case', ['==', ['get', 'sos'], 1], 3, 2],
        },
      });
      map.on('click', 'incidents-pt', (e) => {
        const id = e.features?.[0]?.properties?.id as string | undefined;
        if (id) select(id);
      });
      map.on('mouseenter', 'incidents-pt', () => (map.getCanvas().style.cursor = 'pointer'));
      map.on('mouseleave', 'incidents-pt', () => (map.getCanvas().style.cursor = ''));
      for (const p of places.filter(
        (p) =>
          p.kind !== 'city' &&
          (p.city === 'Chandigarh' || p.name === 'Zirakpur' || /^Sector (5|7|9|20|21|24|25|3)$/.test(p.name)),
      )) {
        const el = document.createElement('div');
        el.className = 'place-label';
        el.textContent = p.name;
        new Marker({ element: el }).setLngLat([p.lng, p.lat]).addTo(map);
      }
      setReady(true);
    });
    return () => map.remove();
  }, [focus, select]);

  const data = useMemo(
    () => buildData(world, selectedId, routeOverlay, selectedPacketId),
    // `version` changes whenever the (mutable) world is refreshed
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [world, version, selectedId, routeOverlay, selectedPacketId],
  );

  const lastSelected = useRef<string | null>(null);
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready || focus !== 'overview') return;
    const sel = selectedId ? world.incidents.get(selectedId) : undefined;
    // Keep the selected incident visible to the left of the detail drawer.
    if (sel && !routeOverlay && lastSelected.current !== selectedId) {
      map.easeTo({
        center: [sel.lng, sel.lat],
        zoom: Math.max(map.getZoom(), 13.4),
        padding: { top: 0, bottom: 0, left: 0, right: 470 },
        duration: 0,
      });
    }
    lastSelected.current = selectedId;
  }, [selectedId, ready, world, routeOverlay, focus]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    for (const [id, d] of Object.entries(data)) (map.getSource(id) as GeoJSONSource | undefined)?.setData(d);
    markers.current.forEach((m) => m.remove());
    markers.current = [];
    const sel = selectedId ? world.incidents.get(selectedId) : undefined;
    if (sel) {
      const el = document.createElement('div');
      el.className = 'inc-label';
      el.textContent = `${sel.id} · ${sel.priority}`;
      markers.current.push(new Marker({ element: el }).setLngLat([sel.lng, sel.lat]).addTo(map));
    }
    if (focus === 'mesh') {
      for (const d of world.devices.filter((d) => !d.id.startsWith('SIM-K') && !d.id.startsWith('SIM-Z'))) {
        const el = document.createElement('div');
        el.className = 'dev-label';
        el.textContent = d.label.replace(' (sim)', '');
        markers.current.push(new Marker({ element: el }).setLngLat([d.lng, d.lat]).addTo(map));
      }
    }
    if (routeOverlay?.route.found) {
      const coords = routeOverlay.route.geometry;
      const lngs = coords.map((c) => c[0]!);
      const lats = coords.map((c) => c[1]!);
      map.fitBounds(
        [
          [Math.min(...lngs), Math.min(...lats)],
          [Math.max(...lngs), Math.max(...lats)],
        ],
        { padding: { top: 60, bottom: 60, left: 220, right: 480 }, duration: 0, maxZoom: 14.5 },
      );
    }
  }, [data, ready, selectedId, world, routeOverlay, focus]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    const groups: Record<LayerId, string[]> = {
      incidents: ['incidents-pt', 'incidents-halo'],
      hazards: ['hazards-fill', 'hazards-line'],
      alerts: ['alerts-line'],
      closures: ['closures-line', 'closures-pt'],
      shelters: ['shelters-pt'],
      hospitals: ['hospitals-pt'],
      resources: ['resources-pt'],
      mesh: ['links-line', 'devices-pt'],
      route: ['routes-line', 'routes-casing'],
    };
    for (const [k, ids] of Object.entries(groups))
      for (const id of ids)
        map.setLayoutProperty(id, 'visibility', visible[k as LayerId] ? 'visible' : 'none');
  }, [visible, ready]);

  return (
    <div className="mapwrap">
      <div ref={ref} className="map" data-ready={ready ? '1' : '0'} />
      <div className="legend">
        {LAYERS.map((l) => (
          <label key={l.id}>
            <input
              type="checkbox"
              checked={visible[l.id]}
              onChange={(e) => setVisible((v) => ({ ...v, [l.id]: e.target.checked }))}
            />
            <span className="sw" style={{ background: l.color }} />
            {l.label}
          </label>
        ))}
      </div>
      <div className="map-note">
        Offline basemap: bundled OpenStreetMap roads (no tile server) · flood zones are DEMO data
      </div>
    </div>
  );
}
