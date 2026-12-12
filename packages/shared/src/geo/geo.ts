import type { LatLng, PolygonCoords } from '../types/domain';

const R = 6371008.8;
const toRad = (d: number) => (d * Math.PI) / 180;

/** Great-circle distance in metres. */
export function haversineM(lat1: number, lng1: number, lat2: number, lng2: number): number {
  const dLat = toRad(lat2 - lat1);
  const dLng = toRad(lng2 - lng1);
  const a = Math.sin(dLat / 2) ** 2 + Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLng / 2) ** 2;
  return 2 * R * Math.asin(Math.min(1, Math.sqrt(a)));
}

export const distanceM = (a: LatLng, b: LatLng) => haversineM(a.lat, a.lng, b.lat, b.lng);

/** Ray casting on a single ring of [lng, lat] positions. */
function inRing(lng: number, lat: number, ring: number[][]): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const xi = ring[i]![0]!,
      yi = ring[i]![1]!;
    const xj = ring[j]![0]!,
      yj = ring[j]![1]!;
    if (yi > lat !== yj > lat && lng < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

/** Point in a GeoJSON Polygon (outer ring + holes). */
export function pointInPolygon(lat: number, lng: number, polygon: PolygonCoords): boolean {
  if (!polygon.length || !inRing(lng, lat, polygon[0]!)) return false;
  for (let h = 1; h < polygon.length; h++) if (inRing(lng, lat, polygon[h]!)) return false;
  return true;
}

export interface GeoJsonPolygonLike {
  type: 'Polygon' | 'MultiPolygon';
  coordinates: number[][][] | number[][][][];
}

/** Normalise Polygon / MultiPolygon geometry to a list of polygons. */
export function polygonsOf(geom: GeoJsonPolygonLike | PolygonCoords | null | undefined): PolygonCoords[] {
  if (!geom) return [];
  if (Array.isArray(geom)) return [geom];
  if (geom.type === 'Polygon') return [geom.coordinates as PolygonCoords];
  return geom.coordinates as PolygonCoords[];
}

export function pointInGeometry(
  lat: number,
  lng: number,
  geom: GeoJsonPolygonLike | PolygonCoords | null | undefined,
) {
  return polygonsOf(geom).some((p) => pointInPolygon(lat, lng, p));
}

/** Approximate distance (m) from a point to a segment using a local equirectangular projection. */
export function pointSegmentDistanceM(p: LatLng, a: LatLng, b: LatLng): number {
  const kx = 111320 * Math.cos(toRad(p.lat));
  const ky = 110540;
  const ax = (a.lng - p.lng) * kx,
    ay = (a.lat - p.lat) * ky;
  const bx = (b.lng - p.lng) * kx,
    by = (b.lat - p.lat) * ky;
  const dx = bx - ax,
    dy = by - ay;
  const len2 = dx * dx + dy * dy;
  const t = len2 === 0 ? 0 : Math.max(0, Math.min(1, -(ax * dx + ay * dy) / len2));
  const cx = ax + t * dx,
    cy = ay + t * dy;
  return Math.hypot(cx, cy);
}

export function bboxOfPoints(points: LatLng[]): [number, number, number, number] {
  let s = 90,
    w = 180,
    n = -90,
    e = -180;
  for (const p of points) {
    s = Math.min(s, p.lat);
    n = Math.max(n, p.lat);
    w = Math.min(w, p.lng);
    e = Math.max(e, p.lng);
  }
  return [s, w, n, e];
}

export function isValidLatLng(lat: unknown, lng: unknown): boolean {
  return (
    typeof lat === 'number' && typeof lng === 'number' && lat >= -90 && lat <= 90 && lng >= -180 && lng <= 180
  );
}

/** Round coordinates for privacy-preserving display (3 decimals ~ 110 m). */
export function coarsen(v: number, decimals = 3): number {
  const f = 10 ** decimals;
  return Math.round(v * f) / f;
}
