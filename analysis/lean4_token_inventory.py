#!/usr/bin/env python3
"""Inventory curated Lean 4 tokens against the Qwen4 vocabulary.

Optional: compare against the nlpai-lab/LEAN-large tokenizer for source audit.
This script does not modify the database.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

import duckdb


def bytes_to_unicode() -> dict[int, str]:
    bs = list(range(ord("!"), ord("~") + 1)) + list(range(ord("¡"), ord("¬") + 1)) + list(range(ord("®"), ord("ÿ") + 1))
    cs = bs[:]
    n = 0
    for b in range(256):
        if b not in bs:
            bs.append(b)
            cs.append(256 + n)
            n += 1
    return dict(zip(bs, map(chr, cs)))


def hf_norm_map(path: Path) -> dict[str, list[str]]:
    data = json.loads(path.read_text())
    vocab = data["model"]["vocab"]
    b2u = bytes_to_unicode()
    u2b = {u: b for b, u in b2u.items()}
    result: dict[str, list[str]] = defaultdict(list)
    for raw in vocab:
        try:
            decoded = bytes(u2b[ch] for ch in raw).decode("utf-8", errors="replace")
        except KeyError:
            decoded = raw
        result[decoded.strip()].append(raw)
    return dict(result)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, default=Path("analysis/token-tags.duckdb"))
    parser.add_argument("--catalog", type=Path, default=Path("analysis/lean4-token-catalog.json"))
    parser.add_argument("--hf-tokenizer", type=Path)
    parser.add_argument("--output", type=Path, default=Path("analysis/lean4-token-inventory.json"))
    args = parser.parse_args()

    catalog = json.loads(args.catalog.read_text())
    con = duckdb.connect(str(args.db), read_only=True)
    rows = con.execute(
        "SELECT token_id, source_rank, token_text FROM tokens WHERE token_text IS NOT NULL"
    ).fetchall()
    tags: dict[int, list[str]] = defaultdict(list)
    for token_id, tag_id in con.execute("SELECT token_id, tag_id FROM token_tags").fetchall():
        tags[token_id].append(tag_id)
    con.close()

    by_norm: dict[str, list[tuple[int, int, str]]] = defaultdict(list)
    for token_id, source_rank, text in rows:
        by_norm[text.strip()].append((token_id, source_rank, text))

    hf = hf_norm_map(args.hf_tokenizer) if args.hf_tokenizer else None
    entries = []
    seen = set()
    for item in catalog["tokens"]:
        text = item["text"]
        norm = text.strip()
        if norm in seen:
            continue
        seen.add(norm)
        matches = sorted(by_norm.get(norm, []), key=lambda row: row[1])
        token_ids = [row[0] for row in matches]
        entry = {
            "text": text,
            "categories": item["categories"],
            "qwen4_present": bool(matches),
            "qwen4_tokens": [
                {
                    "token_id": token_id,
                    "source_rank": source_rank,
                    "text": raw,
                    "tags": sorted(tags.get(token_id, [])),
                }
                for token_id, source_rank, raw in matches
            ],
        }
        if hf is not None:
            entry["hf_lean_large_present"] = norm in hf
            entry["hf_lean_large_tokens"] = hf.get(norm, [])[:4]
        entries.append(entry)

    category_summary = {}
    for category, label in catalog["categories"].items():
        subset = [e for e in entries if category in e["categories"]]
        category_summary[category] = {
            "label": label,
            "total": len(subset),
            "qwen4_present": sum(e["qwen4_present"] for e in subset),
            "qwen4_absent": sum(not e["qwen4_present"] for e in subset),
        }
        if hf is not None:
            category_summary[category]["hf_present"] = sum(e.get("hf_lean_large_present", False) for e in subset)

    result = {
        "catalog_version": catalog["version"],
        "language": catalog["language"],
        "qwen4_database": str(args.db),
        "hf_tokenizer": str(args.hf_tokenizer) if args.hf_tokenizer else None,
        "summary": {
            "tokens": len(entries),
            "qwen4_present": sum(e["qwen4_present"] for e in entries),
            "qwen4_absent": sum(not e["qwen4_present"] for e in entries),
            "hf_present": sum(e.get("hf_lean_large_present", False) for e in entries) if hf is not None else None,
            "categories": category_summary,
        },
        "tokens": entries,
    }
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result["summary"], ensure_ascii=False, indent=2))
    print(f"wrote {args.output}")


if __name__ == "__main__":
    main()
