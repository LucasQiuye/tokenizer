export type Tier = "source" | "extension" | "byte" | "special";

export interface VocabRow {
  id: number;
  bytes: Uint8Array;
  hex: string;
  text: string | null;
  tier: Tier;
  sourceRank: number | null;
  selectors: string[];
  protected: boolean;
  origin: string | null;
}

export interface EncodeOptions {
  allowedSpecial?: boolean;
}

export interface SelectiveTokenizer {
  name: string;
  total: number;
  rows: VocabRow[];
  specialTokens: Record<string, number>;
  encode(text: string, options?: EncodeOptions): number[];
  decode(ids: number[]): string;
}

interface Trie {
  children: Array<Map<number, number>>;
  ends: number[];
  maxLen: number;
}

type RawPayload = {
  name: string;
  total: number;
  tiers: Record<string, number>;
  selectors: Record<string, number>;
  specialTokens: Record<string, number>;
  rows: Array<[string, string | null, Tier, number | null, string[], boolean, string | null]>;
};

function emptyTrie(): Trie {
  return { children: [new Map()], ends: [-1], maxLen: 0 };
}

function insertTrie(trie: Trie, bytes: Uint8Array, tokenId: number): void {
  let node = 0;
  for (const byte of bytes) {
    let next = trie.children[node].get(byte);
    if (next === undefined) {
      next = trie.children.length;
      trie.children[node].set(byte, next);
      trie.children.push(new Map());
      trie.ends.push(-1);
    }
    node = next;
  }
  trie.ends[node] = tokenId;
  if (bytes.length > trie.maxLen) trie.maxLen = bytes.length;
}

function hexToBytes(hex: string): Uint8Array {
  const out = new Uint8Array(hex.length / 2);
  for (let i = 0; i < out.length; i++) {
    out[i] = Number.parseInt(hex.slice(i * 2, i * 2 + 2), 16);
  }
  return out;
}

function computeBlocked(data: Uint8Array, trie: Trie): Uint8Array {
  const n = data.length;
  const blocked = new Uint8Array(n + 1);
  if (trie.maxLen === 0) return blocked;
  let position = 0;
  while (position < n) {
    let node = 0;
    let bestEnd = -1;
    const limit = Math.min(n, position + trie.maxLen);
    for (let j = position; j < limit; j++) {
      const next = trie.children[node].get(data[j]);
      if (next === undefined) break;
      node = next;
      if (trie.ends[node] >= 0) bestEnd = j + 1;
    }
    if (bestEnd >= 0) {
      for (let boundary = position + 1; boundary < bestEnd; boundary++) {
        blocked[boundary] = 1;
      }
      position = bestEnd;
    } else {
      position++;
    }
  }
  return blocked;
}

function segment(data: Uint8Array, trie: Trie, protectedTrie: Trie): number[] {
  const n = data.length;
  if (n === 0) return [];
  const blocked = computeBlocked(data, protectedTrie);
  const infinity = n + 1;
  const dp = new Int32Array(n + 1).fill(infinity);
  const nextId = new Int32Array(n).fill(-1);
  const nextEnd = new Int32Array(n);
  dp[n] = 0;

  for (let i = n - 1; i >= 0; i--) {
    if (blocked[i]) continue;
    let node = 0;
    let bestCost = infinity;
    let bestEnd = -1;
    let bestId = -1;
    const limit = Math.min(n, i + trie.maxLen);
    for (let j = i; j < limit; j++) {
      const next = trie.children[node].get(data[j]);
      if (next === undefined) break;
      node = next;
      const tokenId = trie.ends[node];
      if (tokenId >= 0) {
        const end = j + 1;
        if (!blocked[end]) {
          const rest = dp[end];
          if (rest < infinity) {
            const cost = rest + 1;
            if (cost < bestCost || (cost === bestCost && end > bestEnd)) {
              bestCost = cost;
              bestEnd = end;
              bestId = tokenId;
            }
          }
        }
      }
    }
    dp[i] = bestCost;
    nextId[i] = bestId;
    nextEnd[i] = bestEnd;
  }

  if (dp[0] >= infinity) throw new Error("cannot segment input");
  const ids: number[] = [];
  let position = 0;
  while (position < n) {
    const tokenId = nextId[position];
    if (tokenId < 0) throw new Error("cannot segment input");
    ids.push(tokenId);
    position = nextEnd[position];
  }
  return ids;
}

function specialMatch(data: Uint8Array, position: number, trie: Trie): [number, number] | null {
  let node = 0;
  let best: [number, number] | null = null;
  const limit = Math.min(data.length, position + trie.maxLen);
  for (let j = position; j < limit; j++) {
    const next = trie.children[node].get(data[j]);
    if (next === undefined) break;
    node = next;
    const tokenId = trie.ends[node];
    if (tokenId >= 0) best = [j + 1, tokenId];
  }
  return best;
}

function createTokenizer(payload: RawPayload): SelectiveTokenizer {
  const rows: VocabRow[] = payload.rows.map((row, id) => {
    const [hex, text, tier, sourceRank, selectors, protectedFlag, origin] = row;
    return {
      id,
      bytes: hexToBytes(hex),
      hex,
      text,
      tier,
      sourceRank,
      selectors,
      protected: protectedFlag === true,
      origin,
    };
  });
  if (rows.length !== payload.total) {
    throw new Error(`vocab payload mismatch: ${rows.length} != ${payload.total}`);
  }

  const trie = emptyTrie();
  const protectedTrie = emptyTrie();
  const specialTrie = emptyTrie();
  for (const row of rows) {
    if (row.tier === "special") {
      insertTrie(specialTrie, row.bytes, row.id);
      continue;
    }
    insertTrie(trie, row.bytes, row.id);
    if (row.protected) insertTrie(protectedTrie, row.bytes, row.id);
  }

  const encoder = new TextEncoder();
  const decoder = new TextDecoder("utf-8", { fatal: true });

  function encodeBytes(data: Uint8Array, allowedSpecial: boolean): number[] {
    if (!allowedSpecial || specialTrie.maxLen === 0) {
      return segment(data, trie, protectedTrie);
    }
    const ids: number[] = [];
    let start = 0;
    let position = 0;
    while (position < data.length) {
      const match = specialMatch(data, position, specialTrie);
      if (match === null) {
        position++;
        continue;
      }
      const [end, tokenId] = match;
      if (position > start) {
        ids.push(...segment(data.subarray(start, position), trie, protectedTrie));
      }
      ids.push(tokenId);
      position = end;
      start = end;
    }
    if (start < data.length) {
      ids.push(...segment(data.subarray(start), trie, protectedTrie));
    }
    return ids;
  }

  return {
    name: payload.name,
    total: payload.total,
    rows,
    specialTokens: payload.specialTokens,
    encode(text, options) {
      return encodeBytes(encoder.encode(text), options?.allowedSpecial === true);
    },
    decode(ids) {
      const chunks: Uint8Array[] = [];
      let length = 0;
      for (const id of ids) {
        const row = rows[id];
        if (!row) throw new RangeError(`token id out of range: ${id}`);
        chunks.push(row.bytes);
        length += row.bytes.length;
      }
      const data = new Uint8Array(length);
      let offset = 0;
      for (const chunk of chunks) {
        data.set(chunk, offset);
        offset += chunk.length;
      }
      return decoder.decode(data);
    },
  };
}

export async function loadSelectiveTokenizer(
  url = "/selective-vocab.json",
): Promise<SelectiveTokenizer> {
  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(`failed to load ${url}: HTTP ${response.status}`);
  }
  return createTokenizer((await response.json()) as RawPayload);
}
