"""Validate the generated selective exact-lexicon tokenizer."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from selective_tokenizer_runtime import SelectiveTokenizer

REPO = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = REPO / "analysis" / "out" / "qwen4-selective"

ENGLISH_WORD_SUPPLEMENTS = (
    "i",
    "char",
    "fin",
    "variables",
    "kernel",
    "eq",
    "vars",
    "sigma",
    "mod",
    "option",
    "Mod",
    "Char",
    "Option",
    "Fin",
    "Variables",
    "Kernel",
    "Eq",
    "Vars",
    "Thunk",
    "Sigma",
    "Founded",
    "injection",
    "binder",
)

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

    lean4_path = output / "lean4.jsonl"
    lean4_summary = manifest.get("catalogs", {}).get("lean4")
    lean4_checked = 0
    lean4_split_checked = 0
    if lean4_path.exists():
        lean4_entries = [
            json.loads(line)
            for line in lean4_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        if lean4_summary is not None and len(lean4_entries) != lean4_summary["entries"]:
            raise SystemExit(
                f"lean4 entry count mismatch: {len(lean4_entries)} != {lean4_summary['entries']}"
            )
        for entry in lean4_entries:
            text = entry["text"]
            if entry["split"]:
                lean4_split_checked += 1
                if text.encode("utf-8") in id_by_bytes:
                    raise SystemExit(f"split catalog entry is still a token: {text!r}")
                pieces = entry["pieces"]
                if "".join(piece["text"] for piece in pieces) != text:
                    raise SystemExit(f"split pieces do not reconstruct entry: {text!r}")
                for piece in pieces:
                    piece_id = piece["id"]
                    if not 0 <= piece_id < len(rows):
                        raise SystemExit(f"invalid piece id for {text!r}: {piece_id}")
                    if tokenizer.decode([piece_id]) != piece["text"]:
                        raise SystemExit(f"piece id decode mismatch for {text!r}: {piece!r}")
                if tokenizer.decode(tokenizer.encode(text)) != text:
                    raise SystemExit(f"split catalog entry roundtrip failed: {text!r}")
            else:
                if entry["id"] is None or tokenizer.encode(text) != [entry["id"]]:
                    raise SystemExit(f"catalog entry is not a single id: {text!r}")
                if not entry["protected"]:
                    raise SystemExit(f"unsplit catalog entry is not protected: {text!r}")
            lean4_checked += 1
        if lean4_summary is not None and lean4_split_checked != lean4_summary["split_entries"]:
            raise SystemExit(
                f"lean4 split entry count mismatch: {lean4_split_checked} != {lean4_summary['split_entries']}"
            )

    english_lowercase_path = output / "english_lowercase.jsonl"
    english_lowercase_summary = manifest.get("catalogs", {}).get("english_lowercase")
    english_lowercase_checked = 0
    if english_lowercase_path.exists():
        english_lowercase_entries = [
            json.loads(line)
            for line in english_lowercase_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        if (
            english_lowercase_summary is not None
            and len(english_lowercase_entries) != english_lowercase_summary["entries"]
        ):
            raise SystemExit(
                f"english_lowercase entry count mismatch: {len(english_lowercase_entries)} != "
                f"{english_lowercase_summary['entries']}"
            )
        if (
            english_lowercase_summary is not None
            and english_lowercase_summary["extension_tokens"]
            != english_lowercase_summary["entries"]
        ):
            raise SystemExit("english_lowercase catalog contains non-extension tokens")
        for entry in english_lowercase_entries:
            text = entry["text"]
            token_id = entry["id"]
            if entry["split"] or token_id is None or not 0 <= token_id < len(rows):
                raise SystemExit(f"invalid english_lowercase entry: {text!r}")
            row = rows[token_id]
            if row["text"] != text or tokenizer.encode(text) != [token_id]:
                raise SystemExit(f"english_lowercase entry is not a single id: {text!r}")
            if row["tier"] != "extension" or row["origin"] != "catalog:english_lowercase":
                raise SystemExit(f"english_lowercase entry has wrong tier/origin: {text!r}")
            if row["protected"]:
                raise SystemExit(f"english_lowercase entry should not be protected: {text!r}")
            if "strict_english_word" not in row["selectors"]:
                raise SystemExit(f"english_lowercase entry lacks strict selector: {text!r}")
            english_lowercase_checked += 1

    by_text = {row["text"]: row for row in rows if row["text"] is not None}
    for text in ENGLISH_WORD_SUPPLEMENTS:
        row = by_text.get(text)
        if row is None or "strict_english_word" not in row["selectors"]:
            raise SystemExit(f"missing English word supplement: {text!r}")

    for row in rows:
        text = row["text"]
        if (
            text is not None
            and "strict_english_word" in row["selectors"]
            and "A" <= text[0] <= "Z"
        ):
            lower_row = by_text.get(text.lower())
            if lower_row is None or "strict_english_word" not in lower_row["selectors"]:
                raise SystemExit(
                    f"uppercase English word lacks lowercase counterpart: {text!r}"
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
    print(f"lean4 catalog entries checked: {lean4_checked:,} (split: {lean4_split_checked:,})")
    print(f"english lowercase catalog entries checked: {english_lowercase_checked:,}")
    print(f"special tokens checked: {special_checked}")
    print("PASS")


if __name__ == "__main__":
    main()