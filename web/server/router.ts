import { readFileSync } from "node:fs";
import { gunzipSync } from "node:zlib";
import { resolve } from "node:path";
import { implement } from "@orpc/server";
import { contract, type Expr, type TokenFilter, type TokenRow } from "../src/shared/contract";

type CompactToken = [
  rank: number | null,
  id: number,
  text: string,
  display: string,
  base: string,
  scripts: string[],
  ascii: string[],
  tags: string[],
];

type TokenData = {
  scope: string;
  source: string;
  generatedAt: string;
  total: number;
  semanticTokens: number;
  derivedTags: string[];
  labels: {
    bases: Record<string, string>;
    scripts: Record<string, string>;
    ascii: Record<string, string>;
    tags: Record<string, string>;
  };
  tokens: CompactToken[];
};

type Facet = { value: string; count: number };

const dataPath = resolve(process.cwd(), "server/data/tokens.json.gz");
const data = JSON.parse(gunzipSync(readFileSync(dataPath)).toString("utf8")) as TokenData;
const tokens: TokenRow[] = data.tokens.map(
  ([rank, id, text, display, base, scripts, ascii, tags]) => ({
    rank,
    id,
    text,
    display,
    base,
    scripts,
    ascii,
    tags,
  }),
);

function facetCounts(values: string[], limit = 200): Facet[] {
  const counts = new Map<string, number>();
  for (const value of values) {
    if (!value) continue;
    counts.set(value, (counts.get(value) ?? 0) + 1);
  }
  return [...counts.entries()]
    .map(([value, count]) => ({ value, count }))
    .sort((a, b) => b.count - a.count || a.value.localeCompare(b.value))
    .slice(0, limit);
}

const bases = facetCounts(tokens.map((token) => token.base));
const scripts = facetCounts(tokens.flatMap((token) => token.scripts));
const ascii = facetCounts(tokens.flatMap((token) => token.ascii));
const tags = facetCounts(tokens.flatMap((token) => token.tags));

const facets = { bases, scripts, ascii, tags };
const derivedTags = new Set(data.derivedTags);

function applyNot(value: boolean, not: boolean | undefined): boolean {
  return not ? !value : value;
}

function validateExpr(expr: Expr, depth = 0, counter = { nodes: 0 }): void {
  counter.nodes += 1;
  if (depth > 4) throw new Error("expression depth exceeds 4");
  if (counter.nodes > 64) throw new Error("expression has more than 64 nodes");
  if (expr.type === "group") {
    for (const child of expr.children) validateExpr(child, depth + 1, counter);
  }
}

function evalExpr(expr: Expr, token: TokenRow): boolean {
  switch (expr.type) {
    case "group": {
      const results = expr.children.map((child) => evalExpr(child, token));
      const result = expr.op === "and" ? results.every(Boolean) : results.some(Boolean);
      return applyNot(result, expr.not);
    }
    case "tag":
      if (!expr.value) return true;
      return applyNot(token.tags.includes(expr.value), expr.not);
    case "base":
      if (!expr.value) return true;
      return applyNot(token.base === expr.value, expr.not);
    case "script":
      if (!expr.value) return true;
      return applyNot(token.scripts.includes(expr.value), expr.not);
    case "ascii":
      if (!expr.value) return true;
      return applyNot(token.ascii.includes(expr.value), expr.not);
    case "text": {
      const haystack = token.display;
      const value = expr.value;
      const matched =
        expr.op === "equals"
          ? haystack === value
          : expr.op === "startsWith"
            ? haystack.startsWith(value)
            : haystack.includes(value);
      return applyNot(matched, expr.not);
    }
    case "rank": {
      if (token.rank === null) return applyNot(false, expr.not);
      const matched =
        expr.op === "eq"
          ? token.rank === expr.value
          : expr.op === "lt"
            ? token.rank < expr.value
            : expr.op === "lte"
              ? token.rank <= expr.value
              : expr.op === "gt"
                ? token.rank > expr.value
                : token.rank >= expr.value;
      return applyNot(matched, expr.not);
    }
    case "semantic":
      return applyNot(
        token.tags.some((tag) => !derivedTags.has(tag)),
        expr.not,
      );
  }
}

function matches(token: TokenRow, input: TokenFilter): boolean {
  const searches = input.search?.trim().toLowerCase();
  if (searches) {
    const haystack = [token.display, token.text, String(token.rank ?? ""), ...token.tags]
      .join(" ")
      .toLowerCase();
    if (!haystack.includes(searches)) return false;
  }

  return input.expr ? evalExpr(input.expr, token) : true;
}

function sortTokens(items: TokenRow[], sort: TokenFilter["sort"]): TokenRow[] {
  const rank = (token: TokenRow) => token.rank ?? Number.POSITIVE_INFINITY;
  switch (sort) {
    case "rank-desc":
      return [...items].sort((a, b) => rank(b) - rank(a));
    case "text":
      return [...items].sort((a, b) => a.display.localeCompare(b.display) || rank(a) - rank(b));
    case "tags":
      return [...items].sort((a, b) => b.tags.length - a.tags.length || rank(a) - rank(b));
    default:
      return [...items].sort((a, b) => rank(a) - rank(b));
  }
}

const os = implement(contract);

const list = os.tokens.list.handler(({ input }) => {
  if (input.expr) validateExpr(input.expr);
  const filtered = tokens.filter((token) => matches(token, input));
  const limit = input.limit ?? 50;
  const offset = input.offset ?? 0;
  const items = sortTokens(filtered, input.sort).slice(offset, offset + limit);

  return {
    items,
    filtered: filtered.length,
    total: data.total,
    limit,
    offset,
    facets,
    meta: {
      scope: data.scope,
      source: data.source,
      generatedAt: data.generatedAt,
      semanticTokens: data.semanticTokens,
      labels: data.labels,
    },
  };
});

export const router = os.router({
  tokens: { list },
});
