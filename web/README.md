# Qwen4 Token Tag Explorer

SolidJS + TypeScript visualization for all Qwen4 tokenizer tokens and their
tags. The UI filters through an oRPC procedure; Vite+ serves both the app
and the `/rpc` endpoint.

## Run

```bash
cd web
npm install
npm run dev       # http://127.0.0.1:5173
npm run build     # production client bundle
npm run preview   # serves dist + /rpc
npm run check     # Vite+ format/lint/type check
```

## Architecture

| Path                         | Role                                                                             |
| ---------------------------- | -------------------------------------------------------------------------------- |
| `server/data/tokens.json.gz` | Gzip-compressed snapshot of all 248,320 tokens from `analysis/token-tags.duckdb` |
| `src/shared/contract.ts`     | oRPC contract and Zod schemas                                                    |
| `server/router.ts`           | In-memory filtering, sorting, pagination, facets                                 |
| `server/vitePlugin.ts`       | Mounts the oRPC fetch handler at `/rpc` in dev and preview                       |
| `src/lib/orpc.ts`            | Typed oRPC client                                                                |
| `src/App.tsx`                | SolidJS filter UI and token table                                                |

Filters are built as a recursive expression tree: `AND` groups, `OR` groups,
per-condition and per-group `NOT`, and typed conditions for tags, base, script,
ASCII class, text, rank, and non-derived-tag presence. A global search remains an
always-AND constraint. The strict English-word preset expands to:

```text
AND(
  tag(language.en.word),
  tag(language.en.length.1),
  NOT tag(form.leading_space),
  NOT tag(form.trailing_space)
)
```

The page queries `tokens.list` on every filter change. Facets are computed once
from the full vocabulary snapshot; the matched count and rows are server-filtered.

## Regenerate the snapshot

```bash
cd web
python3 scripts/export-tokens.py
```

The script expects the Python `duckdb` module and reads
`../analysis/token-tags.duckdb`.
