# Qwen4 Token Tag Explorer + Tokenizer Playground

SolidJS + TypeScript visualization for all Qwen4 tokenizer tokens and their
tags, plus a live playground for the selective exact-lexicon tokenizer.
The tag explorer filters through an oRPC procedure; Vite+ serves both the app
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

| Path                                | Role                                                                              |
| ----------------------------------- | --------------------------------------------------------------------------------- |
| `server/data/tokens.json.gz`        | Gzip-compressed snapshot of all 248,320 tokens from `analysis/token-tags.duckdb`  |
| `src/shared/contract.ts`            | oRPC contract and Zod schemas                                                     |
| `server/router.ts`                  | In-memory filtering, sorting, pagination, facets                                  |
| `server/vitePlugin.ts`              | Mounts the oRPC fetch handler at `/rpc` in dev and preview                        |
| `src/lib/orpc.ts`                   | Typed oRPC client                                                                 |
| `src/App.tsx`                       | View switch, SolidJS filter UI and token table                                    |
| `src/components/Playground.tsx`     | Tokenizer playground: live input, token chips, per-token details                  |
| `src/lib/selectiveTokenizer.ts`     | Browser port of the selective tokenizer (trie + minimum-token DP + byte fallback) |
| `public/selective-vocab.json`       | Compact snapshot of `analysis/out/qwen4-selective/vocab.jsonl`                    |
| `scripts/export-selective-vocab.py` | Export the selective vocabulary for the playground                                |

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

## 分词 Playground

Switch to the **分词 Playground** tab to type arbitrary text and see the split
from the generated selective tokenizer:

- token chips show the visible form (space `␣`, newline `⏎`, tab `⇥`) and token ID;
- colors distinguish `source`, `extension`, `byte`, and `special` tiers; protected
  catalog tokens carry a bottom marker;
- the table lists ID, tier, source rank, selectors/origin, and raw bytes;
- stats show token count, bytes/token, byte fallback count, and protected hits;
- **识别 special token** toggles explicit special-token matching (off by default).

The browser encoder mirrors `analysis/selective_tokenizer_runtime.py`: byte trie,
minimum-token DP, protected catalog spans, and 256-byte fallback. It reads
`public/selective-vocab.json` at runtime.

## Regenerate the snapshots

```bash
cd web
python3 scripts/export-tokens.py
python3 scripts/export-selective-vocab.py
```

`export-tokens.py` expects the Python `duckdb` module and reads
`../analysis/token-tags.duckdb`. `export-selective-vocab.py` reads
`../analysis/out/qwen4-selective/{vocab.jsonl,manifest.json}` and has no third-party
dependencies. `analysis/build_latest_db.sh` runs both exports after generating the
selective tokenizer.
