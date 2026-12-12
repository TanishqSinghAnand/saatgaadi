/**
 * Compact road graph loaded from data/maps/road_graph.json (built from OSM by
 * scripts/build_geodata.py). The same data file drives the Python router.
 */
import { haversineM, pointSegmentDistanceM } from '../geo/geo';

export interface RoadGraphData {
  version: string;
  attribution: string;
  bbox: number[];
  classes: string[];
  names: string[];
  nodes: number[][];
  edges: (number | number[])[][];
}

export interface GraphEdge {
  id: number;
  a: number;
  b: number;
  lengthM: number;
  speedKph: number;
  roadClass: string;
  name: string;
  /** Full polyline including both endpoints as [lat, lng]. */
  points: [number, number][];
}

const CELL = 0.005; // ~500 m grid cells for nearest-node lookups

export class RoadGraph {
  readonly version: string;
  readonly attribution: string;
  readonly lat: Float64Array;
  readonly lng: Float64Array;
  readonly edges: GraphEdge[];
  /** node -> list of incident edge ids */
  readonly adjacency: number[][];
  readonly maxSpeedMps: number;
  private readonly grid = new Map<string, number[]>();

  private constructor(data: RoadGraphData) {
    this.version = data.version;
    this.attribution = data.attribution;
    const n = data.nodes.length;
    this.lat = new Float64Array(n);
    this.lng = new Float64Array(n);
    data.nodes.forEach((p, i) => {
      this.lat[i] = p[0]!;
      this.lng[i] = p[1]!;
    });
    this.adjacency = Array.from({ length: n }, () => [] as number[]);
    let maxSpeed = 1;
    this.edges = data.edges.map((raw, id) => {
      const [a, b, lengthM, speedKph, cls, nameIdx, inner] = raw as [
        number,
        number,
        number,
        number,
        number,
        number,
        number[],
      ];
      const points: [number, number][] = [[this.lat[a]!, this.lng[a]!]];
      for (let k = 0; k + 1 < (inner?.length ?? 0); k += 2) points.push([inner[k]!, inner[k + 1]!]);
      points.push([this.lat[b]!, this.lng[b]!]);
      this.adjacency[a]!.push(id);
      this.adjacency[b]!.push(id);
      maxSpeed = Math.max(maxSpeed, speedKph);
      return {
        id,
        a,
        b,
        lengthM,
        speedKph,
        roadClass: data.classes[cls] ?? 'road',
        name: data.names[nameIdx] ?? 'Unnamed road',
        points,
      };
    });
    this.maxSpeedMps = (maxSpeed * 1000) / 3600;
    for (let i = 0; i < n; i++) {
      const key = this.cellKey(this.lat[i]!, this.lng[i]!);
      const bucket = this.grid.get(key);
      if (bucket) bucket.push(i);
      else this.grid.set(key, [i]);
    }
  }

  static fromData(data: RoadGraphData): RoadGraph {
    return new RoadGraph(data);
  }

  get nodeCount(): number {
    return this.lat.length;
  }

  private cellKey(lat: number, lng: number): string {
    return `${Math.floor(lat / CELL)}:${Math.floor(lng / CELL)}`;
  }

  /** Nearest graph node; searches outward ring by ring (bounded to ~5 km). */
  nearestNode(lat: number, lng: number): { node: number; distanceM: number } | null {
    const ci = Math.floor(lat / CELL);
    const cj = Math.floor(lng / CELL);
    let best = -1;
    let bestD = Infinity;
    let foundAt = -1;
    for (let ring = 0; ring <= 10; ring++) {
      for (let di = -ring; di <= ring; di++) {
        for (let dj = -ring; dj <= ring; dj++) {
          if (Math.max(Math.abs(di), Math.abs(dj)) !== ring) continue;
          for (const node of this.grid.get(`${ci + di}:${cj + dj}`) ?? []) {
            const d = haversineM(lat, lng, this.lat[node]!, this.lng[node]!);
            if (d < bestD) {
              bestD = d;
              best = node;
            }
          }
        }
      }
      // A node in ring r can still be beaten by one in ring r+1 (cell borders), so scan one extra ring.
      if (best >= 0 && foundAt < 0) foundAt = ring;
      if (foundAt >= 0 && ring >= foundAt + 1) break;
    }
    return best >= 0 ? { node: best, distanceM: bestD } : null;
  }

  /** Minimum distance from a point to an edge polyline, in metres. */
  edgeDistanceM(edge: GraphEdge, lat: number, lng: number): number {
    let d = Infinity;
    for (let k = 0; k + 1 < edge.points.length; k++) {
      const [la1, ln1] = edge.points[k]!;
      const [la2, ln2] = edge.points[k + 1]!;
      d = Math.min(d, pointSegmentDistanceM({ lat, lng }, { lat: la1, lng: ln1 }, { lat: la2, lng: ln2 }));
    }
    return d;
  }

  /**
   * Edges affected by a closure: same road name (case-insensitive) within
   * `radiusM` of the closure point. Falls back to any edge within radius/2
   * when no named edge matches (e.g. free-text road names from citizens).
   */
  edgesForClosure(lat: number, lng: number, radiusM: number, roadName?: string | null): number[] {
    const want = (roadName ?? '').trim().toLowerCase();
    const near: { id: number; d: number; named: boolean }[] = [];
    const nearby = this.nodesWithin(lat, lng, radiusM + 600);
    const candidateEdges = new Set<number>();
    for (const n of nearby) for (const e of this.adjacency[n]!) candidateEdges.add(e);
    for (const id of candidateEdges) {
      const edge = this.edges[id]!;
      const d = this.edgeDistanceM(edge, lat, lng);
      if (d <= radiusM)
        near.push({ id, d, named: want.length > 0 && edge.name.toLowerCase().includes(want) });
    }
    const named = near.filter((e) => e.named).map((e) => e.id);
    if (named.length > 0) return named.sort((x, y) => x - y);
    return near
      .filter((e) => e.d <= radiusM / 2)
      .map((e) => e.id)
      .sort((x, y) => x - y);
  }

  nodesWithin(lat: number, lng: number, radiusM: number): number[] {
    const rings = Math.ceil(radiusM / 450) + 1;
    const ci = Math.floor(lat / CELL);
    const cj = Math.floor(lng / CELL);
    const out: number[] = [];
    for (let di = -rings; di <= rings; di++)
      for (let dj = -rings; dj <= rings; dj++)
        for (const node of this.grid.get(`${ci + di}:${cj + dj}`) ?? [])
          if (haversineM(lat, lng, this.lat[node]!, this.lng[node]!) <= radiusM) out.push(node);
    return out;
  }
}
