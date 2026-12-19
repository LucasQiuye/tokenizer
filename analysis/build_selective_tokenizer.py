"""Build a selective Qwen4 byte-level BPE vocabulary from the tag database.

The output keeps Qwen4 source_rank order and assigns contiguous new IDs.
See configs/qwen4-selective.toml and design/selective-tokenizer.md.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import shutil
import tomllib
from collections import Counter, defaultdict
from pathlib import Path

import duckdb
import regex

REPO = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = REPO / "configs" / "qwen4-selective.toml"
DEFAULT_DATABASE = REPO / "analysis" / "token-tags.duckdb"
DEFAULT_OUTPUT = REPO / "analysis" / "out" / "qwen4-selective"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_tokens(database: Path) -> list[tuple[int, int, bytes, str | None, list[str]]]:
    with duckdb.connect(str(database), read_only=True) as con:
        return con.execute(
            """
            SELECT t.token_id, t.source_rank, t.token_bytes, t.token_text,
                   list_sort(list(DISTINCT x.tag_id)) AS tags
            FROM tokens t
            LEFT JOIN token_tags x USING (token_id)
            WHERE t.source_rank IS NOT NULL
            GROUP BY 1, 2, 3, 4
            ORDER BY t.source_rank
            """
        ).fetchall()


def load_lean4_catalog(database: Path) -> list[dict]:
    with duckdb.connect(str(database), read_only=True) as con:
        rows = con.execute(
            """
            SELECT c.token_text, c.origin,
                   list_sort(list(DISTINCT r.tag_id)) AS roles
            FROM lean4_tokens AS c
            LEFT JOIN lean4_token_roles AS r USING (token_text)
            GROUP BY 1, 2
            ORDER BY 1
            """
        ).fetchall()
    return [{"text": text, "origin": origin, "roles": roles or []} for text, origin, roles in rows]


def selector_matches(selector: dict, text: str | None, tags: set[str]) -> bool:
    base = next((tag[5:] for tag in tags if tag.startswith("base.")), None)
    if "base" in selector and base not in selector["base"]:
        return False
    if "char_length" in selector:
        if text is None or len(text) != selector["char_length"]:
            return False
    if "texts" in selector and text not in selector["texts"]:
        return False
    if "unicode_ranges" in selector:
        ranges = selector["unicode_ranges"]
        if text is None or not all(
            any(start <= ord(character) <= end for start, end in ranges) for character in text
        ):
            return False
    if "any_tags" in selector and not any(tag in tags for tag in selector["any_tags"]):
        return False
    if "all_tags" in selector and not all(tag in tags for tag in selector["all_tags"]):
        return False
    if "not_tags" in selector and any(tag in tags for tag in selector["not_tags"]):
        return False
    if "any_tag_prefix" in selector and not any(
        tag.startswith(prefix) for prefix in selector["any_tag_prefix"] for tag in tags
    ):
        return False
    return True


def bpe_reachable(data: bytes, ranks: dict[bytes, int]) -> bool:
    """Greedy tiktoken-style byte-pair merge on one isolated token surface."""
    if len(data) == 1:
        return data in ranks
    parts = [bytes([byte]) for byte in data]
    while len(parts) > 1:
        best_rank: int | None = None
        best_index = -1
        for index in range(len(parts) - 1):
            merged = parts[index] + parts[index + 1]
            rank = ranks.get(merged)
            if rank is not None and (best_rank is None or rank < best_rank):
                best_rank = rank
                best_index = index
        if best_index < 0:
            return False
        parts[best_index : best_index + 2] = [parts[best_index] + parts[best_index + 1]]
    return parts[0] == data


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    config = tomllib.loads(args.config.read_text(encoding="utf-8"))
    selectors = config["selectors"]
    vocab_config = config["vocabulary"]

    rows = load_tokens(args.database)
    print(f"loaded {len(rows):,} ordinary tokens")

    by_id = {token_id: (rank, raw, text, set(tags)) for token_id, rank, raw, text, tags in rows}
    id_by_bytes = {raw: token_id for token_id, rank, raw, text, tags in rows}
    rank_by_bytes = {raw: rank for token_id, rank, raw, text, tags in rows}
    if len(id_by_bytes) != len(rows):
        raise SystemExit("duplicate token bytes in source vocabulary")
    by_norm: dict[str, list[tuple[int, int, bytes, str | None, set[str]]]] = defaultdict(list)
    for row in rows:
        token_id, rank, raw, text, tags = row
        if text is not None:
            by_norm[text.strip()].append((token_id, rank, raw, text, set(tags)))

    selected: set[int] = set()
    reasons: dict[int, set[str]] = defaultdict(set)
    selector_counts: Counter[str] = Counter()
    rank_overrides: dict[int, int] = {}
    lean4_entries = load_lean4_catalog(args.database)
    lean4_chosen: dict[str, int] = {}
    lean4_external: list[dict] = []

    for selector in selectors:
        selector_id = selector["id"]
        if selector.get("source") == "lean4":
            matched = 0
            for entry in lean4_entries:
                text = entry["text"]
                matches = by_norm.get(text, [])
                exact = [row for row in matches if row[3] == text]
                if exact:
                    chosen = min(exact, key=lambda row: row[1])
                    token_id, rank, raw, _, tags = chosen
                    selected.add(token_id)
                    reasons[token_id].add(f"selector:{selector_id}")
                    lean4_chosen[text] = token_id
                else:
                    # The catalog text exists only as a leading/trailing-space
                    # surface in Qwen4, so add the normalized text as an exact
                    # token instead of selecting a surface that cannot encode
                    # the catalog text as one ID.
                    external_entry = dict(entry)
                    if matches:
                        chosen = min(matches, key=lambda row: row[1])
                        external_entry["source_token_id"] = chosen[0]
                        external_entry["source_rank"] = chosen[1]
                    lean4_external.append(external_entry)
                matched += 1
            selector_counts[selector_id] = matched
            print(f"selector {selector_id}: {matched:,} ({len(lean4_external):,} supplemental)")
            continue
        if "unicode_property" in selector:
            pattern = regex.compile(r"\p{" + selector["unicode_property"] + "}")
            groups: dict[str, list[tuple[int, int, str]]] = defaultdict(list)
            for token_id, rank, raw, text, tags in rows:
                if text is not None and pattern.search(text):
                    normalized = text.lstrip() if selector.get("strip_leading_space") else text
                    groups[normalized].append((token_id, rank, text))
            for normalized, members in groups.items():
                representative = next((member for member in members if member[2] == normalized), None)
                if representative is None:
                    representative = min(members, key=lambda member: (len(member[2]), member[1]))
                token_id, source_rank, _ = representative
                min_rank = min(member[1] for member in members)
                selected.add(token_id)
                reasons[token_id].add(f"selector:{selector_id}")
                if selector.get("rank_mode") == "min_surface_variant" and min_rank < source_rank:
                    rank_overrides[token_id] = min_rank
                    reasons[token_id].add("rank_override")
            matched = len(groups)
        else:
            matched = 0
            for token_id, rank, raw, text, tags in rows:
                if selector_matches(selector, text, tags):
                    selected.add(token_id)
                    reasons[token_id].add(f"selector:{selector_id}")
                    matched += 1
        selector_counts[selector_id] = matched
        print(f"selector {selector_id}: {matched:,}")

    selector_union = len(selected)

    if vocab_config.get("byte_fallback") == "all_256":
        byte_tokens = [token_id for token_id, rank, raw, text, tags in rows if len(raw) == 1]
        if len(byte_tokens) != 256:
            raise SystemExit(f"expected 256 single-byte tokens, found {len(byte_tokens)}")
        for token_id in byte_tokens:
            selected.add(token_id)
            reasons[token_id].add("byte_fallback")
        print(f"byte fallback: {len(byte_tokens)}")

    after_byte = len(selected)

    if vocab_config.get("dependency_mode") == "merge_closure":
        added = 0
        initial = list(selected)
        for token_id in initial:
            rank = rank_overrides.get(token_id, by_id[token_id][0])
            raw = by_id[token_id][1]
            for start in range(len(raw)):
                for end in range(start + 1, len(raw) + 1):
                    child = raw[start:end]
                    if child == raw:
                        continue
                    child_id = id_by_bytes.get(child)
                    if child_id is None:
                        continue
                    child_rank = rank_overrides.get(child_id, rank_by_bytes[child])
                    if child_rank >= rank:
                        continue
                    if child_id not in selected:
                        selected.add(child_id)
                        added += 1
                    reasons[child_id].add("merge_dependency")
        print(f"merge dependencies: {added}")

    def order_rank(token_id: int) -> int:
        return rank_overrides.get(token_id, by_id[token_id][0])

    ordinary = sorted(selected, key=order_rank)
    new_rank = {token_id: index for index, token_id in enumerate(ordinary)}
    order_ranks = [order_rank(token_id) for token_id in ordinary]
    if order_ranks != sorted(set(order_ranks)):
        raise SystemExit("duplicate or non-increasing order ranks")

    # Every selected multi-byte token must be formable from the final ranks.
    reachable_ranks = {by_id[token_id][1]: new_rank[token_id] for token_id in ordinary}
    unreachable = [
        token_id
        for token_id in ordinary
        if len(by_id[token_id][1]) > 1 and not bpe_reachable(by_id[token_id][1], reachable_ranks)
    ]
    if unreachable:
        sample = ", ".join(
            f"{token_id}:{by_id[token_id][1].hex()}" for token_id in unreachable[:10]
        )
        raise SystemExit(f"{len(unreachable)} selected tokens are not BPE-reachable: {sample}")

    specials = config.get("special_tokens", {})
    special_start = len(ordinary)
    special_map = {text: special_start + index for index, text in enumerate(specials)}
    exact_start = special_start + len(special_map)
    external_exact_map: dict[str, int] = {}
    for entry in sorted(lean4_external, key=lambda item: (-len(item["text"]), item["text"])):
        text = entry["text"]
        if text in special_map:
            raise SystemExit(f"Lean 4 supplemental token collides with special token: {text!r}")
        if text in external_exact_map:
            raise SystemExit(f"duplicate Lean 4 supplemental token: {text!r}")
        external_exact_map[text] = exact_start + len(external_exact_map)
    total = exact_start + len(external_exact_map)

    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    model_path = output / "tiktoken.model"
    vocab_path = output / "vocab.jsonl"
    manifest_path = output / "manifest.json"
    runtime_path = output / "runtime.json"

    with model_path.open("w", encoding="ascii") as handle:
        for token_id in ordinary:
            raw = by_id[token_id][1]
            handle.write(f"{base64.b64encode(raw).decode('ascii')} {new_rank[token_id]}\n")

    with vocab_path.open("w", encoding="utf-8") as handle:
        for token_id in ordinary:
            rank, raw, text, tags = by_id[token_id]
            handle.write(
                json.dumps(
                    {
                        "new_id": new_rank[token_id],
                        "source_rank": rank,
                        "order_rank": order_rank(token_id),
                        "source_token_id": token_id,
                        "bytes_hex": raw.hex(),
                        "text": text,
                        "selectors": sorted(
                            reason.removeprefix("selector:")
                            for reason in reasons[token_id]
                            if reason.startswith("selector:")
                        ),
                        "reasons": sorted(reasons[token_id]),
                    },
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
                + "\n"
            )

    lean4_path = output / "lean4.jsonl"
    with lean4_path.open("w", encoding="utf-8") as handle:
        for entry in lean4_entries:
            text = entry["text"]
            if text in external_exact_map:
                new_id = external_exact_map[text]
                token_id = entry.get("source_token_id")
                source_rank = entry.get("source_rank")
            else:
                token_id = lean4_chosen[text]
                new_id = new_rank[token_id]
                source_rank = by_id[token_id][0]
            handle.write(
                json.dumps(
                    {
                        "text": text,
                        "origin": entry["origin"],
                        "roles": entry["roles"],
                        "new_id": new_id,
                        "source_token_id": token_id,
                        "source_rank": source_rank,
                        "external": text in external_exact_map,
                    },
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
                + "\n"
            )

    manifest = {
        "name": config["name"],
        "source": {
            "repo_id": config["source"]["repo_id"],
            "revision": config["source"]["revision"],
            "tokenizer_sha256": sha256_file(REPO / config["source"]["mergeable_ranks_file"]),
            "database": str(args.database.relative_to(REPO))
            if args.database.is_relative_to(REPO) else str(args.database),
        },
        "selectors": selector_counts,
        "selector_union": selector_union,
        "rank_overrides": {
            str(token_id): {
                "source_rank": by_id[token_id][0],
                "order_rank": order_rank,
            }
            for token_id, order_rank in sorted(rank_overrides.items())
        },
        "byte_fallback_tokens": 256,
        "after_byte_fallback": after_byte,
        "merge_dependency_added": len(ordinary) - after_byte,
        "ordinary_tokens": len(ordinary),
        "special_tokens": special_map,
        "lean4": {
            "catalog_tokens": len(lean4_entries),
            "qwen4_exact_tokens": len(lean4_chosen),
            "qwen4_surface_only_tokens": sum(1 for entry in lean4_external if entry["origin"] == "qwen4"),
            "supplemental_tokens": sum(1 for entry in lean4_external if entry["origin"] == "supplemental"),
            "external_tokens": external_exact_map,
        },
        "total_tokens": total,
        "dependency_mode": vocab_config.get("dependency_mode"),
        "outputs": {
            "tiktoken_model": str(model_path.relative_to(REPO)),
            "vocab": str(vocab_path.relative_to(REPO)),
            "runtime": str(runtime_path.relative_to(REPO)),
            "lean4": str(lean4_path.relative_to(REPO)),
        },
    }
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    runtime = {
        "name": config["name"],
        "pat_str": "|".join(config["pre_tokenizer"]["pattern_alternatives"]),
        "num_base_tokens": len(ordinary),
        "num_special_tokens": len(special_map),
        "total_tokens": total,
        "special_tokens": special_map,
        "exact_tokens": external_exact_map,
    }
    runtime_path.write_text(
        json.dumps(runtime, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print(f"ordinary: {len(ordinary):,}")
    print(f"special: {len(special_map)} + exact Lean 4: {len(external_exact_map)}")
    print(f"total: {total:,}")
    print(f"output: {output}")


if __name__ == "__main__":
    main()
