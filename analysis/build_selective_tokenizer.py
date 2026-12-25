"""Build the selective Qwen4 exact-lexicon tokenizer from the tag database.

The vocabulary is the union of selector-matched source tokens, materialized
catalog extensions, the 256 single-byte fallback tokens, and named specials.
Encoding uses minimum-token segmentation over that lexicon; OOV spans fall
back to single-byte tokens. See analysis/selective_tokenizer_runtime.py and
design/selective-tokenizer.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import tomllib
from collections import Counter
from pathlib import Path

import duckdb
import regex

REPO = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = REPO / "configs" / "qwen4-selective.toml"
DEFAULT_DATABASE = REPO / "analysis" / "token-tags.duckdb"
DEFAULT_OUTPUT = REPO / "analysis" / "out" / "qwen4-selective"

IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
STALE_OUTPUTS = ("tiktoken.model", "runtime.json")
SPLIT_RUN = re.compile(r"[A-Za-z0-9]+|[^A-Za-z0-9]+")
SPLIT_WORD = re.compile(r"[A-Z]+(?=[A-Z][a-z]|$)|[A-Z]?[a-z]+|[A-Z]+|[0-9]+")


def split_catalog_text(text: str, mode: str | None) -> list[str]:
    """Split a catalog string into word/symbol pieces according to `mode`.

    `none` keeps the string whole. `camel_words` splits ASCII alphanumeric
    runs at camelCase and digit boundaries, keeps symbol runs intact, and
    leaves non-ASCII text (for example `⁻¹`) whole.
    """
    if mode in (None, "none"):
        return [text]
    if mode != "camel_words":
        raise SystemExit(f"unknown catalog split mode: {mode!r}")
    pieces: list[str] = []
    for run in SPLIT_RUN.findall(text):
        if run.isascii() and run.isalnum():
            pieces.extend(SPLIT_WORD.findall(run))
        else:
            pieces.append(run)
    return pieces


def display_path(path: Path) -> str:
    path = path.resolve()
    return str(path.relative_to(REPO)) if path.is_relative_to(REPO) else str(path)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sql_identifier(name: str) -> str:
    if not isinstance(name, str) or not IDENTIFIER.match(name):
        raise SystemExit(f"invalid SQL identifier in config: {name!r}")
    return name


def load_tokens(database: Path) -> list[dict]:
    with duckdb.connect(str(database), read_only=True) as con:
        rows = con.execute(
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
    return [
        {
            "bytes": raw,
            "text": text,
            "source_id": token_id,
            "source_rank": rank,
            "tags": frozenset(tags or []),
        }
        for token_id, rank, raw, text, tags in rows
    ]


def load_catalog(con: duckdb.DuckDBPyConnection, catalog: dict) -> list[dict]:
    table = sql_identifier(catalog["table"])
    text_column = sql_identifier(catalog["text_column"])
    origin_column = sql_identifier(catalog.get("origin_column", "origin"))
    if "roles_table" in catalog:
        roles_table = sql_identifier(catalog["roles_table"])
        roles_key = sql_identifier(catalog["roles_key_column"])
        roles_value = sql_identifier(catalog["roles_value_column"])
        rows = con.execute(
            f"""
            SELECT c.{text_column}, c.{origin_column},
                   list_sort(list(DISTINCT r.{roles_value})) AS roles
            FROM {table} AS c
            LEFT JOIN {roles_table} AS r ON r.{roles_key} = c.{text_column}
            GROUP BY 1, 2
            ORDER BY 1
            """
        ).fetchall()
        return [
            {"text": text, "origin": origin, "roles": roles or []}
            for text, origin, roles in rows
        ]
    rows = con.execute(
        f"SELECT {text_column}, {origin_column} FROM {table} ORDER BY 1"
    ).fetchall()
    return [{"text": text, "origin": origin, "roles": []} for text, origin in rows]


def compile_patterns(expr: dict, patterns: dict[str, regex.Pattern]) -> None:
    if "and" in expr:
        for child in expr["and"]:
            compile_patterns(child, patterns)
    elif "or" in expr:
        for child in expr["or"]:
            compile_patterns(child, patterns)
    elif "not" in expr:
        compile_patterns(expr["not"], patterns)
    elif expr.get("atom") == "unicode":
        prop = expr["property"]
        patterns[prop] = regex.compile(r"\p{" + prop + "}")


def evaluate(expr: dict, token: dict, patterns: dict[str, regex.Pattern]) -> bool:
    if "and" in expr:
        return all(evaluate(child, token, patterns) for child in expr["and"])
    if "or" in expr:
        return any(evaluate(child, token, patterns) for child in expr["or"])
    if "not" in expr:
        return not evaluate(expr["not"], token, patterns)

    atom = expr.get("atom")
    text = token["text"]
    if atom == "tag":
        return expr["tag"] in token["tags"]
    if atom == "char_len":
        return text is not None and len(text) == int(expr["value"])
    if atom == "cp_in":
        if text is None:
            return False
        ranges = [(int(start), int(end)) for start, end in expr["ranges"]]
        return all(
            any(start <= ord(character) <= end for start, end in ranges)
            for character in text
        )
    if atom == "unicode":
        return text is not None and patterns[expr["property"]].search(text) is not None
    if atom == "text_in":
        return text is not None and text in expr["texts"]
    if atom == "catalog":
        return expr["catalog"] in token["catalog_members"]
    raise SystemExit(f"unknown selector atom: {expr!r}")


def build_universe(
    tokens: list[dict],
    catalogs: list[dict],
    catalog_entries: dict[str, list[dict]],
) -> list[dict]:
    universe: list[dict] = []
    by_bytes: dict[bytes, dict] = {}
    for token in tokens:
        if token["bytes"] in by_bytes:
            raise SystemExit(f"duplicate source token bytes: {token['bytes'].hex()}")
        row = {
            **token,
            "tier": None,
            "origin": None,
            "protected": False,
            "selectors": set(),
            "reasons": set(),
            "catalog_members": set(),
            "catalog_exact": set(),
        }
        by_bytes[row["bytes"]] = row
        universe.append(row)

    catalog_config = {catalog["id"]: catalog for catalog in catalogs}
    for catalog_id, entries in catalog_entries.items():
        catalog = catalog_config[catalog_id]
        materialize = bool(catalog.get("materialize", True))
        split_mode = catalog.get("split")
        seen_text: set[str] = set()
        for entry in entries:
            text = entry["text"]
            if text in seen_text:
                raise SystemExit(f"duplicate catalog entry in {catalog_id}: {text!r}")
            seen_text.add(text)
            pieces = split_catalog_text(text, split_mode)
            if len(pieces) > 1:
                entry["pieces"] = pieces
                for piece in pieces:
                    raw_piece = piece.encode("utf-8")
                    row = by_bytes.get(raw_piece)
                    if row is None:
                        if not materialize:
                            continue
                        row = {
                            "bytes": raw_piece,
                            "text": piece,
                            "source_id": None,
                            "source_rank": None,
                            "tags": frozenset(),
                            "tier": "extension",
                            "origin": f"catalog:{catalog_id}:piece",
                            "protected": False,
                            "selectors": set(),
                            "reasons": set(),
                            "catalog_members": {catalog_id},
                            "catalog_exact": set(),
                        }
                        by_bytes[raw_piece] = row
                        universe.append(row)
                    else:
                        row["catalog_members"].add(catalog_id)
                continue
            raw = text.encode("utf-8")
            row = by_bytes.get(raw)
            if row is None:
                if not materialize:
                    continue
                row = {
                    "bytes": raw,
                    "text": text,
                    "source_id": None,
                    "source_rank": None,
                    "tags": frozenset(),
                    "tier": "extension",
                    "origin": f"catalog:{catalog_id}",
                    "protected": False,
                    "selectors": set(),
                    "reasons": set(),
                    "catalog_members": {catalog_id},
                    "catalog_exact": {catalog_id},
                }
                by_bytes[raw] = row
                universe.append(row)
            else:
                row["catalog_members"].add(catalog_id)
                row["catalog_exact"].add(catalog_id)
    return universe


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    config = tomllib.loads(args.config.read_text(encoding="utf-8"))
    if config.get("schema_version") != 2:
        raise SystemExit("config schema_version must be 2")
    if config.get("algorithm") != "exact_lexicon":
        raise SystemExit("config algorithm must be exact_lexicon")

    source = config["source"]
    tokenizer_path = REPO / source["tokenizer_file"]
    tokenizer_sha256 = sha256_file(tokenizer_path)
    if tokenizer_sha256 != source.get("tokenizer_sha256"):
        raise SystemExit(
            f"source tokenizer hash mismatch: {tokenizer_sha256} != {source.get('tokenizer_sha256')}"
        )

    tokens = load_tokens(args.database)
    print(f"loaded {len(tokens):,} source tokens")

    catalogs = config.get("catalogs", [])
    catalog_ids = [catalog["id"] for catalog in catalogs]
    if len(set(catalog_ids)) != len(catalog_ids):
        raise SystemExit("duplicate catalog id in config")
    catalog_entries: dict[str, list[dict]] = {}
    with duckdb.connect(str(args.database), read_only=True) as con:
        for catalog in catalogs:
            catalog_entries[catalog["id"]] = load_catalog(con, catalog)

    universe = build_universe(tokens, catalogs, catalog_entries)

    selectors = config.get("selectors", [])
    selector_ids = [selector["id"] for selector in selectors]
    if len(set(selector_ids)) != len(selector_ids):
        raise SystemExit("duplicate selector id in config")
    patterns: dict[str, regex.Pattern] = {}
    for selector in selectors:
        compile_patterns(selector["match"], patterns)

    selector_counts: Counter[str] = Counter()
    for selector in selectors:
        selector_id = selector["id"]
        for token in universe:
            if evaluate(selector["match"], token, patterns):
                token["selectors"].add(selector_id)
                token["reasons"].add(f"selector:{selector_id}")
                selector_counts[selector_id] += 1

    protected_catalogs = {
        catalog["id"] for catalog in catalogs if catalog.get("protected", True)
    }
    included: set[bytes] = set()
    for token in universe:
        if not token["selectors"]:
            continue
        included.add(token["bytes"])
        if token["tier"] is None:
            token["tier"] = "source"
        if token["catalog_exact"] & protected_catalogs:
            token["protected"] = True

    selector_union = len(included)

    by_bytes = {token["bytes"]: token for token in universe}
    if config["vocabulary"].get("byte_fallback") == "all_256":
        for byte in range(256):
            raw = bytes([byte])
            token = by_bytes.get(raw)
            if token is None or token["source_id"] is None:
                raise SystemExit(f"source vocabulary is missing single byte {raw.hex()}")
            token["reasons"].add("byte_fallback")
            if raw not in included:
                token["tier"] = "byte"
                included.add(raw)
    else:
        raise SystemExit("vocabulary.byte_fallback must be all_256")

    ordinary = [by_bytes[raw] for raw in included]
    if any(not token["reasons"] for token in ordinary):
        raise SystemExit("included token without a reason")

    tier_order = {"source": 0, "extension": 1, "byte": 2}

    def ordering_key(token: dict) -> tuple:
        tier = tier_order[token["tier"]]
        if token["tier"] == "source":
            return (tier, token["source_rank"], token["bytes"].hex())
        return (tier, 0, token["bytes"].hex())

    ordinary.sort(key=ordering_key)

    specials_config = config.get("special_tokens", {})
    ordered_specials = sorted(specials_config.items(), key=lambda item: item[1])
    if [value for _, value in ordered_specials] != list(range(len(ordered_specials))):
        raise SystemExit("special_tokens values must form 0..n-1")
    special_rows: list[dict] = []
    for text, _ in ordered_specials:
        raw = text.encode("utf-8")
        if raw in included:
            raise SystemExit(f"special token collides with vocabulary bytes: {text!r}")
        special_rows.append(
            {
                "bytes": raw,
                "text": text,
                "source_id": None,
                "source_rank": None,
                "tier": "special",
                "origin": None,
                "protected": False,
                "selectors": set(),
                "reasons": set(),
            }
        )

    rows: list[dict] = []
    for token_id, token in enumerate(ordinary + special_rows):
        rows.append(
            {
                "id": token_id,
                "bytes_hex": token["bytes"].hex(),
                "text": token["text"],
                "tier": token["tier"],
                "source_id": token["source_id"],
                "source_rank": token["source_rank"],
                "selectors": sorted(token["selectors"]),
                "reasons": sorted(token["reasons"]),
                "origin": token["origin"],
                "protected": token["protected"],
            }
        )

    allocated = {bytes.fromhex(row["bytes_hex"]) for row in rows}
    if len(allocated) != len(rows):
        raise SystemExit("duplicate token bytes in output vocabulary")
    for byte in range(256):
        if bytes([byte]) not in allocated:
            raise SystemExit(f"output vocabulary is missing single byte {byte:02x}")
    tiers = Counter(row["tier"] for row in rows)
    protected_count = sum(1 for row in rows if row["protected"])

    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    for stale in STALE_OUTPUTS:
        (output / stale).unlink(missing_ok=True)

    vocab_path = output / "vocab.jsonl"
    with vocab_path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(
                json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n"
            )

    id_by_bytes = {row["bytes_hex"]: row["id"] for row in rows}
    outputs = {"vocab": display_path(vocab_path)}
    catalog_summary: dict[str, dict] = {}
    for catalog in catalogs:
        catalog_id = catalog["id"]
        entries = catalog_entries[catalog_id]
        path = output / f"{catalog_id}.jsonl"
        native = 0
        extensions = 0
        split_entries = 0
        piece_ids: set[int] = set()
        with path.open("w", encoding="utf-8") as handle:
            for entry in entries:
                pieces = entry.get("pieces")
                if pieces:
                    split_entries += 1
                    raw_hex = entry["text"].encode("utf-8").hex()
                    if raw_hex in id_by_bytes:
                        raise SystemExit(
                            f"split catalog {catalog_id} entry still in vocabulary: {entry['text']!r}"
                        )
                    piece_records = []
                    for piece in pieces:
                        piece_hex = piece.encode("utf-8").hex()
                        if piece_hex not in id_by_bytes:
                            raise SystemExit(
                                f"catalog {catalog_id} piece not in vocabulary: {piece!r}"
                            )
                        piece_id = id_by_bytes[piece_hex]
                        piece_ids.add(piece_id)
                        piece_records.append({"text": piece, "id": piece_id})
                    handle.write(
                        json.dumps(
                            {
                                "text": entry["text"],
                                "origin": entry["origin"],
                                "roles": entry["roles"],
                                "id": None,
                                "source_id": None,
                                "source_rank": None,
                                "extension": None,
                                "protected": False,
                                "split": True,
                                "pieces": piece_records,
                            },
                            ensure_ascii=False,
                            separators=(",", ":"),
                        )
                        + "\n"
                    )
                    continue
                raw = entry["text"].encode("utf-8")
                raw_hex = raw.hex()
                if raw_hex not in id_by_bytes:
                    raise SystemExit(
                        f"catalog {catalog_id} entry not in vocabulary: {entry['text']!r}"
                    )
                token_id = id_by_bytes[raw_hex]
                row = rows[token_id]
                is_extension = row["source_id"] is None
                if is_extension:
                    extensions += 1
                else:
                    native += 1
                handle.write(
                    json.dumps(
                        {
                            "text": entry["text"],
                            "origin": entry["origin"],
                            "roles": entry["roles"],
                            "id": token_id,
                            "source_id": row["source_id"],
                            "source_rank": row["source_rank"],
                            "extension": is_extension,
                            "protected": row["protected"],
                            "split": False,
                            "pieces": [],
                        },
                        ensure_ascii=False,
                        separators=(",", ":"),
                    )
                    + "\n"
                )
        outputs[catalog_id] = display_path(path)
        piece_source = sum(1 for piece_id in piece_ids if rows[piece_id]["source_id"] is not None)
        catalog_summary[catalog_id] = {
            "entries": len(entries),
            "source_tokens": native,
            "extension_tokens": extensions,
            "split_entries": split_entries,
            "piece_tokens": len(piece_ids),
            "piece_source_tokens": piece_source,
            "piece_extension_tokens": len(piece_ids) - piece_source,
        }

    special_map = {
        text: len(ordinary) + index for index, (text, _) in enumerate(ordered_specials)
    }

    manifest = {
        "schema_version": 2,
        "name": config["name"],
        "algorithm": config["algorithm"],
        "config": {
            "file": display_path(args.config),
            "sha256": sha256_file(args.config),
        },
        "source": {
            "repo_id": source["repo_id"],
            "revision": source["revision"],
            "tokenizer_file": source["tokenizer_file"],
            "tokenizer_sha256": tokenizer_sha256,
            "database": display_path(args.database),
        },
        "selectors": dict(selector_counts),
        "selector_union": selector_union,
        "tiers": {
            "source": tiers["source"],
            "extension": tiers["extension"],
            "byte": tiers["byte"],
            "special": tiers["special"],
        },
        "total_tokens": len(rows),
        "protected_tokens": protected_count,
        "catalogs": catalog_summary,
        "special_tokens": special_map,
        "outputs": outputs,
    }
    manifest_path = output / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print(f"selector union: {selector_union:,}")
    print(f"tiers: {dict(tiers)}")
    print(f"protected tokens: {protected_count:,}")
    print(f"total: {len(rows):,}")
    print(f"output: {output}")


if __name__ == "__main__":
    main()