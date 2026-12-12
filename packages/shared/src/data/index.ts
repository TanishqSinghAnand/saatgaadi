/**
 * Bundled offline geography (from OpenStreetMap, ODbL) and demo hazard zones.
 * Imported via `@disaster-os/shared/data` so apps that do not need the large
 * road graph do not pay for it.
 */
import basemapJson from '../../../../data/maps/basemap.json';
import facilitiesJson from '../../../../data/maps/facilities.json';
import placesJson from '../../../../data/maps/places.json';
import roadGraphJson from '../../../../data/maps/road_graph.json';
import hazardZonesJson from '../../../../data/demo/hazard_zones.json';
import type { RoadGraphData } from '../routing/graph';

export interface Place {
  id: string;
  name: string;
  city: string;
  kind: string;
  lat: number;
  lng: number;
}
export interface FacilityRecord {
  id: string;
  kind: 'hospital' | 'fire_station' | 'police';
  name: string;
  lat: number;
  lng: number;
  area: string;
  city: string;
}

export const roadGraphData = roadGraphJson as unknown as RoadGraphData;
export const places = (placesJson as { places: Place[] }).places;
export const facilities = (facilitiesJson as { facilities: FacilityRecord[] }).facilities;
export const basemap = basemapJson as unknown as GeoJSON.FeatureCollection;
export const demoHazardZones = hazardZonesJson as unknown as GeoJSON.FeatureCollection;
export const OSM_ATTRIBUTION = roadGraphData.attribution;

/** Nearest named sector / locality - used to show coarse areas instead of exact positions. */
export function nearestPlace(lat: number, lng: number): Place | null {
  let best: Place | null = null;
  let bestD = Infinity;
  for (const p of places) {
    if (p.kind === 'city') continue;
    const d = (p.lat - lat) ** 2 + ((p.lng - lng) * 0.86) ** 2;
    if (d < bestD) {
      bestD = d;
      best = p;
    }
  }
  return best;
}
