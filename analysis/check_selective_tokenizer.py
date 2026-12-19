"""Smoke-test the generated selective tokenizer with tiktoken."""

from __future__ import annotations

import os

os.environ["TIKTOKEN_CACHE_DIR"] = ""

import argparse
import json
from pathlib import Path

import tiktoken
from tiktoken.load import load_tiktoken_bpe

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
]


def load(output: Path) -> tuple[SelectiveTokenizer, dict]:
    runtime = json.loads((output / "runtime.json").read_text(encoding="utf-8"))
    return SelectiveTokenizer.load(output), runtime


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    encoding, runtime = load(args.output)
    if encoding.n_vocab != runtime["total_tokens"]:
        raise SystemExit(f"vocab mismatch: {encoding.n_vocab} != {runtime['total_tokens']}")

    for sample in SAMPLES:
        ids = encoding.encode(sample, disallowed_special=())
        decoded = encoding.decode(ids)
        if decoded != sample:
            raise SystemExit(f"roundtrip failed: {sample!r} -> {decoded!r}")

    rows = [
        json.loads(line)
        for line in (args.output / "vocab.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    checked = 0
    for row in rows:
        if not row["selectors"] or row["text"] is None:
            continue
        ids = encoding.encode(row["text"], disallowed_special=())
        if ids != [row["new_id"]]:
            raise SystemExit(
                f"selected token is not a single id: {row['text']!r} -> {ids}, expected {row['new_id']}"
            )
        checked += 1

    for text, token_id in runtime["special_tokens"].items():
        if encoding.encode(text, allowed_special="all") != [token_id]:
            raise SystemExit(f"special token failed: {text}")

    print(f"vocab: {encoding.n_vocab:,}")
    print(f"roundtrip samples: {len(SAMPLES)}")
    print(f"selected tokens checked as single ids: {checked:,}")
    print(f"special tokens checked: {len(runtime['special_tokens'])}")
    for text, token_id in runtime.get("exact_tokens", {}).items():
        if encoding.encode(text) != [token_id]:
            raise SystemExit(f"exact Lean 4 token failed: {text!r}")

    print(f"exact Lean 4 tokens: {len(runtime.get('exact_tokens', {}))}")
    print("PASS")


if __name__ == "__main__":
    main()
