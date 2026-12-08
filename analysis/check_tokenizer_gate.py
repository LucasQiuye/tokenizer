"""Gate: compare the vendored Qwen4 tokenizer with the DuckDB token table.

The database must contain exactly the tokenizer vocabulary:
- ordinary tiktoken ranks, in order, with identical bytes and decoded text;
- the configured special/reserved slots, in order, with identical text;
- matching source hashes and source revision metadata.

Usage:
    PYTHONPATH=/tmp/duckdb_py python3 analysis/check_tokenizer_gate.py \
        --database analysis/token-tags.duckdb
"""

from __future__ import annotations

import argparse
import ast
import base64
import hashlib
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

import duckdb

ANALYSIS = Path(__file__).resolve().parent
DEFAULT_DATABASE = ANALYSIS / "token-tags.duckdb"
DEFAULT_TOKENIZER = ANALYSIS.parent / "assets" / "qwen4-35b-a3b"
SOURCE_HASH_KEYS = ("tiktoken.model", "tokenizer_config.json", "tokenization_qwen4.py")
EXAMPLES = 5


@dataclass
class Gate:
    checks: list[tuple[str, bool, str]] = field(default_factory=list)

    def check(self, name: str, ok: bool, detail: str = "") -> None:
        self.checks.append((name, ok, detail))

    def fail(self) -> int:
        failed = [name for name, ok, _ in self.checks if not ok]
        for name, ok, detail in self.checks:
            print(f"{'PASS' if ok else 'FAIL'}  {name:<32} {detail}")
        print(f"\n{len(self.checks) - len(failed)}/{len(self.checks)} tokenizer gate checks passed")
        if failed:
            print("failed:", ", ".join(failed))
            return 1
        return 0


def load_tokenizer(directory: Path) -> tuple[list[bytes], dict[int, str], dict[str, str]]:
    model_path = directory / "tiktoken.model"
    entries: list[tuple[int, bytes]] = []
    for line in model_path.read_bytes().splitlines():
        if not line.strip():
            continue
        encoded, raw_rank = line.split()
        try:
            token = base64.b64decode(encoded, validate=True)
        except Exception as exc:
            raise ValueError(f"invalid base64 at line {raw_rank!r}") from exc
        entries.append((int(raw_rank), token))
    entries.sort()
    ranks = [rank for rank, _ in entries]
    if ranks != list(range(len(entries))):
        raise ValueError("tiktoken ranks are not contiguous from zero")
    if any(not token for _, token in entries):
        raise ValueError("tokenizer contains an empty ordinary token")
    if len({token for _, token in entries}) != len(entries):
        raise ValueError("tokenizer contains duplicate ordinary token bytes")

    module = ast.parse((directory / "tokenization_qwen4.py").read_bytes())
    tokenizer = next(
        node for node in module.body
        if isinstance(node, ast.ClassDef) and node.name == "Qwen4Tokenizer"
    )
    special_slots = next(
        ast.literal_eval(node.value)
        for node in tokenizer.body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "num_reserved_special_tokens"
            for target in node.targets
        )
    )
    config = json.loads((directory / "tokenizer_config.json").read_bytes())
    named = {
        int(token_id): token["content"]
        for token_id, token in config["added_tokens_decoder"].items()
    }
    first_special = len(entries)
    specials = {
        token_id: named.get(token_id, f"<|reserved_token_{token_id}|>")
        for token_id in range(first_special, first_special + special_slots)
    }
    hashes = {
        name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
        for name in SOURCE_HASH_KEYS
    }
    return [token for _, token in entries], specials, hashes


def load_database(database: Path) -> tuple[dict, dict[int, tuple]]:
    with duckdb.connect(str(database), read_only=True) as con:
        meta = {row[0]: row[1] for row in con.execute("select key, value from meta").fetchall()}
        rows = con.execute(
            "select token_id, source_rank, source_revision, token_bytes, token_text "
            "from tokens order by token_id"
        ).fetchall()
    return meta, {row[0]: row for row in rows}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("--tokenizer-dir", type=Path, default=DEFAULT_TOKENIZER)
    args = parser.parse_args()

    gate = Gate()
    try:
        ordinary, specials, source_hashes = load_tokenizer(args.tokenizer_dir)
    except Exception as exc:
        gate.check("load tokenizer", False, str(exc))
        return gate.fail()

    meta, rows = load_database(args.database)
    total = len(ordinary) + len(specials)
    gate.check("tokenizer loads", True,
               f"{len(ordinary):,} ordinary + {len(specials):,} special = {total:,}")
    gate.check("database token count", len(rows) == total,
               f"database {len(rows):,}, tokenizer {total:,}")

    stored_hashes = {}
    try:
        stored_hashes = json.loads(meta.get("source_hashes", "{}"))
    except json.JSONDecodeError:
        pass
    gate.check("source hashes", stored_hashes == source_hashes,
               "metadata matches vendored tokenizer files")

    first_special = len(ordinary)
    expected_ids = set(range(total))
    actual_ids = set(rows)
    gate.check("token IDs contiguous", actual_ids == expected_ids,
               f"missing {len(expected_ids - actual_ids)}, extra {len(actual_ids - expected_ids)}")

    revision = meta.get("source_revision")
    revisions = {row[2] for row in rows.values()}
    gate.check("source revision", revision is not None and revisions == {revision},
               f"meta={revision!r}, token values={sorted(revisions)!r}")

    byte_mismatches: list[str] = []
    text_mismatches: list[str] = []
    rank_mismatches: list[str] = []
    special_mismatches: list[str] = []
    for token_id in range(total):
        row = rows.get(token_id)
        if row is None:
            continue
        _, source_rank, _, token_bytes, token_text = row
        if token_id < first_special:
            expected_bytes = ordinary[token_id]
            expected_text = expected_bytes.decode("utf-8", errors="strict") \
                if _valid_utf8(expected_bytes) else None
            if token_bytes != expected_bytes:
                byte_mismatches.append(
                    f"{token_id}: db={_hex(token_bytes)} tokenizer={_hex(expected_bytes)}"
                )
            if token_text != expected_text:
                text_mismatches.append(
                    f"{token_id}: db={token_text!r} tokenizer={expected_text!r}"
                )
            if source_rank != token_id:
                rank_mismatches.append(f"{token_id}: source_rank={source_rank!r}")
        else:
            expected_text = specials[token_id]
            if token_bytes is not None:
                byte_mismatches.append(f"{token_id}: special has token_bytes")
            if token_text != expected_text:
                special_mismatches.append(
                    f"{token_id}: db={token_text!r} tokenizer={expected_text!r}"
                )
            if source_rank is not None:
                rank_mismatches.append(f"{token_id}: special source_rank={source_rank!r}")

    gate.check("ordinary token bytes", not byte_mismatches,
               _example(byte_mismatches, len(ordinary)))
    gate.check("ordinary token text", not text_mismatches,
               _example(text_mismatches, len(ordinary)))
    gate.check("source ranks", not rank_mismatches,
               _example(rank_mismatches, total))
    gate.check("special token text", not special_mismatches,
               _example(special_mismatches, len(specials)))
    return gate.fail()


def _valid_utf8(raw: bytes) -> bool:
    try:
        raw.decode("utf-8", errors="strict")
        return True
    except UnicodeDecodeError:
        return False


def _hex(raw: bytes | None) -> str:
    return "NULL" if raw is None else raw.hex()


def _example(items: list[str], total: int) -> str:
    if not items:
        return f"{total:,} checked"
    return f"{len(items):,} mismatch(es); " + "; ".join(items[:EXAMPLES])


if __name__ == "__main__":
    sys.exit(main())
