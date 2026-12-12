import type { OutboxItem, OutboxStatus, RelayStore } from './types';

/** In-memory RelayStore used by tests and the web-side mesh simulator. */
export class MemoryRelayStore implements RelayStore {
  private readonly seen = new Map<string, number>();
  private readonly items = new Map<string, OutboxItem>();

  async hasSeen(packetId: string): Promise<boolean> {
    return this.seen.has(packetId);
  }
  async markSeen(packetId: string, at: number): Promise<void> {
    if (!this.seen.has(packetId)) this.seen.set(packetId, at);
  }
  async get(packetId: string): Promise<OutboxItem | null> {
    const item = this.items.get(packetId);
    return item ? structuredCloneSafe(item) : null;
  }
  async put(item: OutboxItem): Promise<void> {
    this.items.set(item.id, structuredCloneSafe(item));
  }
  async list(statuses?: OutboxStatus[]): Promise<OutboxItem[]> {
    const all = [...this.items.values()].map(structuredCloneSafe);
    return statuses ? all.filter((i) => statuses.includes(i.status)) : all;
  }
  async pruneSeen(before: number): Promise<void> {
    for (const [id, at] of this.seen) if (at < before && !this.items.has(id)) this.seen.delete(id);
  }
  seenCount(): number {
    return this.seen.size;
  }
}

function structuredCloneSafe<T>(v: T): T {
  return JSON.parse(JSON.stringify(v)) as T;
}
