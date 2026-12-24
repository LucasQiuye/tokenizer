"""Validate the generated selective exact-lexicon tokenizer."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from selective_tokenizer_runtime import SelectiveTokenizer

REPO = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = REPO / "analysis" / "out" / "qwen4-selective"

SAMPLES = [
    "",
    "hello world",
    "The quick brown fox.",
    "中文简体",
    "ASCII !@# 123",
    "emoji 😀🚀",
    "line1\nline2\r\n",
    "混合 text 中文 123",
    "日本語のテキストを解析します。今日は良い天気ですね。",
    "「テスト」〜…々",
    "#check_assertions\n#check linter.unusedVariables\n",
    "theorem add_comm (a b : Nat) : a + b = b + a := by\n  exact Nat.add_comm a b\n",
    "<|im_start|>user\nhello<|im_end|>",
    "hyperparameterization tokenization internationalization",
    "你好，世界！中文标点：；、“”《》　",
    "A\tB\nC\rD \u00a0E\u3000F",
]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    output = args.output

    for stale in ("tiktoken.model", "runtime.json"):
        if (output / stale).exists():
            raise SystemExit(f"stale BPE artifact present: {stale}")

    tokenizer = SelectiveTokenizer.load(output)
    rows = tokenizer.rows
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))

    if tokenizer.n_vocab != manifest["total_tokens"]:
        raise SystemExit(
            f"vocab mismatch: {tokenizer.n_vocab} != {manifest['total_tokens']}"
        )
    tiers = manifest["tiers"]
    if tiers["source"] + tiers["extension"] + tiers["byte"] + tiers["special"] != len(rows):
        raise SystemExit("manifest tier counts do not sum to total_tokens")

    seen: set[bytes] = set()
    id_by_bytes: dict[bytes, int] = {}
    for row in rows:
        raw = bytes.fromhex(row["bytes_hex"])
        if raw in seen:
            raise SystemExit(f"duplicate token bytes: {raw.hex()}")
        seen.add(raw)
        id_by_bytes[raw] = row["id"]
        if row["tier"] != "special" and not row["reasons"]:
            raise SystemExit(f"token without a reason: {row['id']}")

    for byte in range(256):
        raw = bytes([byte])
        if raw not in id_by_bytes:
            raise SystemExit(f"missing single byte token: {raw.hex()}")
        if tokenizer.decode_single_token_bytes(id_by_bytes[raw]) != raw:
            raise SystemExit(f"byte token decode mismatch: {raw.hex()}")

    special_checked = 0
    ordinary_checked = 0
    protected_checked = 0
    for row in rows:
        if not 0 <= row["id"] < len(rows):
            raise SystemExit(f"invalid id: {row['id']}")
        if row["tier"] == "special":
            text = row["text"]
            if text is None or tokenizer.encode(text, allowed_special="all") != [row["id"]]:
                raise SystemExit(f"special token failed: {text!r}")
            if tokenizer.encode(text) == [row["id"]]:
                raise SystemExit(f"special token leaked into ordinary encoding: {text!r}")
            if tokenizer.decode(tokenizer.encode(text)) != text:
                raise SystemExit(f"special token roundtrip failed: {text!r}")
            special_checked += 1
        elif row["text"] is not None:
            ids = tokenizer.encode(row["text"])
            if ids != [row["id"]]:
                raise SystemExit(
                    f"vocabulary token is not a single id: {row['text']!r} -> {ids}, expected {row['id']}"
                )
            ordinary_checked += 1
            if row["protected"]:
                protected_checked += 1

    if special_checked != tiers["special"]:
        raise SystemExit(f"special count mismatch: {special_checked} != {tiers['special']}")
    if protected_checked != manifest["protected_tokens"]:
        raise SystemExit(
            f"protected count mismatch: {protected_checked} != {manifest['protected_tokens']}"
        )

    for sample in SAMPLES:
        ids = tokenizer.encode(sample)
        decoded = tokenizer.decode(ids)
        if decoded != sample:
            raise SystemExit(f"roundtrip failed: {sample!r} -> {decoded!r}")
        if tokenizer.encode(sample, allowed_special="all") != tokenizer.encode(sample, allowed_special="all"):
            raise SystemExit(f"non-deterministic encoding: {sample!r}")

    special_sample = "<|im_start|>user\nhello<|im_end|>"
    special_ids = tokenizer.encode(special_sample, allowed_special="all")
    if special_ids[0] != tokenizer.special_tokens["<|im_start|>"]:
        raise SystemExit("allowed special token was not emitted")
    if tokenizer.decode(special_ids) != special_sample:
        raise SystemExit("special sample roundtrip failed")

    print(f"vocab: {tokenizer.n_vocab:,}")
    print(f"tiers: source={tiers['source']:,} extension={tiers['extension']:,} byte={tiers['byte']:,} special={tiers['special']:,}")
    print(f"roundtrip samples: {len(SAMPLES)}")
    print(f"vocabulary tokens checked as single ids: {ordinary_checked:,}")
    print(f"protected tokens checked: {protected_checked:,}")
    print(f"special tokens checked: {special_checked}")
    print("PASS")


if __name__ == "__main__":
    main()