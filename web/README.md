# Qwen4 Token Tag Explorer

SolidJS + TypeScript visualization for historical Qwen4 tokenizer tokens and
their tags. The selective tokenizer playground has been removed; the canonical
tokenizer route is now the typed byte-level tokenizer under `typed_tokenizer/`.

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

| Path                         | Role                                                                 |
| ---------------------------- | -------------------------------------------------------------------- |
| `server/data/tokens.json.gz` | Gzip-compressed snapshot of tokens from `analysis/token-tags.duckdb` |
| `src/shared/contract.ts`     | oRPC contract and Zod schemas                                        |
| `server/router.ts`           | In-memory filtering, sorting, pagination, facets                     |
| `server/vitePlugin.ts`       | Mounts the oRPC fetch handler at `/rpc` in dev and preview           |
| `src/lib/orpc.ts`            | Typed oRPC client                                                    |
| `src/App.tsx`                | SolidJS filter UI and token table                                    |
| `scripts/export-tokens.py`   | Export the tag database snapshot for the explorer                    |

Filters are built as a recursive expression tree: `AND` groups, `OR` groups,
per-condition and per-group `NOT`, and typed conditions for tags, base, script,
ASCII class, text, rank, and non-derived-tag presence. A global search remains an
always-AND constraint.

## Regenerate the snapshot

```bash
cd web
python3 scripts/export-tokens.py
```

`export-tokens.py` expects the Python `duckdb` module and reads
`../analysis/token-tags.duckdb`.
