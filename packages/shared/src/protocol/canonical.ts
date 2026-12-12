/**
 * Canonical JSON used for packet checksums.
 *
 * Rules (mirrored byte-for-byte by services/api/app/core/canonical.py):
 *  - object keys sorted by code unit order, no whitespace
 *  - `undefined` object members are dropped; non-finite numbers are rejected
 *  - numbers use the ECMAScript Number#toString format (what JSON.stringify emits)
 *  - strings use JSON.stringify escaping (non-ASCII kept as-is, then UTF-8 encoded)
 */
export function canonicalJson(value: unknown): string {
  if (value === null) return 'null';
  switch (typeof value) {
    case 'boolean':
      return value ? 'true' : 'false';
    case 'number':
      if (!Number.isFinite(value)) throw new Error('canonicalJson: non-finite number');
      return JSON.stringify(value);
    case 'string':
      return JSON.stringify(value);
    case 'object': {
      if (Array.isArray(value))
        return `[${value.map((v) => (v === undefined ? 'null' : canonicalJson(v))).join(',')}]`;
      const obj = value as Record<string, unknown>;
      const keys = Object.keys(obj)
        .filter((k) => obj[k] !== undefined)
        .sort();
      return `{${keys.map((k) => `${JSON.stringify(k)}:${canonicalJson(obj[k])}`).join(',')}}`;
    }
    default:
      throw new Error(`canonicalJson: unsupported type ${typeof value}`);
  }
}
