import { haversineM } from '../geo/geo';
import type { RoadGraph } from './graph';

/** Binary min-heap keyed by f-score. */
class MinHeap {
  private keys: number[] = [];
  private vals: number[] = [];
  get size() {
    return this.vals.length;
  }
  push(val: number, key: number) {
    this.keys.push(key);
    this.vals.push(val);
    let i = this.vals.length - 1;
    while (i > 0) {
      const p = (i - 1) >> 1;
      if (this.keys[p]! <= this.keys[i]!) break;
      this.swap(i, p);
      i = p;
    }
  }
  pop(): number | undefined {
    if (this.vals.length === 0) return undefined;
    const top = this.vals[0]!;
    const lastK = this.keys.pop()!;
    const lastV = this.vals.pop()!;
    if (this.vals.length > 0) {
      this.keys[0] = lastK;
      this.vals[0] = lastV;
      let i = 0;
      for (;;) {
        const l = 2 * i + 1,
          r = l + 1;
        let m = i;
        if (l < this.keys.length && this.keys[l]! < this.keys[m]!) m = l;
        if (r < this.keys.length && this.keys[r]! < this.keys[m]!) m = r;
        if (m === i) break;
        this.swap(i, m);
        i = m;
      }
    }
    return top;
  }
  private swap(i: number, j: number) {
    [this.keys[i], this.keys[j]] = [this.keys[j]!, this.keys[i]!];
    [this.vals[i], this.vals[j]] = [this.vals[j]!, this.vals[i]!];
  }
}

export interface EdgeCostModel {
  /** Edges that must never be used (closures). */
  blocked: ReadonlySet<number>;
  /** 0..1 hazard risk per edge id (absent = 0). */
  risk: ReadonlyMap<number, number>;
  /** Cost multiplier per unit risk: cost = time * (1 + riskPenalty * risk). */
  riskPenalty: number;
  /** Edges with risk >= this are treated as impassable (default: never). */
  impassableRisk?: number;
  /** Multiplier on free-flow speeds (e.g. 0.6 for a heavy vehicle in rain). */
  speedFactor?: number;
}

export interface AStarResult {
  nodes: number[];
  edges: number[];
  cost: number;
  distanceM: number;
  timeS: number;
  expanded: number;
}

/**
 * A* over the road graph. Cost is travel time (s) inflated by hazard risk;
 * the heuristic is geodesic distance / max network speed, which is admissible
 * because every edge cost is >= its free-flow travel time.
 */
export function astar(
  graph: RoadGraph,
  start: number,
  goal: number,
  model: EdgeCostModel,
): AStarResult | null {
  const n = graph.nodeCount;
  const g = new Float64Array(n).fill(Infinity);
  const cameFromEdge = new Int32Array(n).fill(-1);
  const closed = new Uint8Array(n);
  const speedFactor = model.speedFactor ?? 1;
  const vmax = graph.maxSpeedMps * speedFactor;
  const glat = graph.lat[goal]!,
    glng = graph.lng[goal]!;
  const h = (node: number) => haversineM(graph.lat[node]!, graph.lng[node]!, glat, glng) / vmax;

  const open = new MinHeap();
  g[start] = 0;
  open.push(start, h(start));
  let expanded = 0;
  while (open.size > 0) {
    const cur = open.pop()!;
    if (closed[cur]) continue;
    if (cur === goal) break;
    closed[cur] = 1;
    expanded++;
    for (const eid of graph.adjacency[cur]!) {
      if (model.blocked.has(eid)) continue;
      const risk = model.risk.get(eid) ?? 0;
      if (model.impassableRisk !== undefined && risk >= model.impassableRisk) continue;
      const e = graph.edges[eid]!;
      const next = e.a === cur ? e.b : e.a;
      if (closed[next]) continue;
      const timeS = e.lengthM / ((e.speedKph * speedFactor * 1000) / 3600);
      const cost = timeS * (1 + model.riskPenalty * risk);
      const tentative = g[cur]! + cost;
      if (tentative < g[next]!) {
        g[next] = tentative;
        cameFromEdge[next] = eid;
        open.push(next, tentative + h(next));
      }
    }
  }
  if (!Number.isFinite(g[goal]!)) return null;

  const nodes: number[] = [goal];
  const edges: number[] = [];
  let cur = goal;
  while (cur !== start) {
    const eid = cameFromEdge[cur]!;
    const e = graph.edges[eid]!;
    edges.push(eid);
    cur = e.a === cur ? e.b : e.a;
    nodes.push(cur);
  }
  nodes.reverse();
  edges.reverse();
  let distanceM = 0,
    timeS = 0;
  for (const eid of edges) {
    const e = graph.edges[eid]!;
    distanceM += e.lengthM;
    timeS += e.lengthM / ((e.speedKph * speedFactor * 1000) / 3600);
  }
  return { nodes, edges, cost: g[goal]!, distanceM, timeS, expanded };
}
