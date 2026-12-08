#!/usr/bin/env python3
"""Download the pinned external inputs needed to rebuild v1.

Files are cached outside git (analysis/.cache by default). Existing files with
the expected SHA-256 are reused; mismatches are re-downloaded.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
import urllib.request
from pathlib import Path

FILES = {
    "cedict.gz": (
        "https://www.mdbg.net/chinese/export/cedict/cedict_1_0_ts_utf-8_mdbg.txt.gz",
        "83327a1bdaab1e5a797cf849144d8ffb9bd348ffcce327de564e9aa3cca9a27a",
    ),
    "wordnet.zip": (
        "https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/corpora/wordnet.zip",
        "cbda5ea6eef7f36a97a43d4a75f85e07fccbb4f23657d27b4ccbc93e2646ab59",
    ),
    "sources/JMdict_e.gz": (
        "https://www.edrdg.org/pub/Nihongo/JMdict_e.gz",
        "f2b5db89867a735734385878383f2a613871a872be664b458176e04b5f2e6735",
    ),
    "sources/Scripts.txt": (
        "https://www.unicode.org/Public/16.0.0/ucd/Scripts.txt",
        "9e88f0a677df47311106340be8ede2ecdacd9c1c931831218d2be6d5508e0039",
    ),
    "sources/TokenKinds.def": (
        "https://raw.githubusercontent.com/llvm/llvm-project/llvmorg-20.1.8/clang/include/clang/Basic/TokenKinds.def",
        "b2520f4c364592434ea1297b1c47ff9a6569c08ff5b3551e9a979795712f28e0",
    ),
    "sources/scanner.ts": (
        "https://raw.githubusercontent.com/microsoft/TypeScript/v5.9.3/src/compiler/scanner.ts",
        "02f9e8f02e234b0e917e753a7b74f975c9b9b95f7f01ee4bc151081ed43dea49",
    ),
    "sources/rust-keywords.html": (
        "https://doc.rust-lang.org/reference/keywords.html",
        "c39b55bf1b877ff4efe06be56bdf2dfa5e20df13a10c1d5ab560a83dbe0ed1cf",
    ),
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=Path(".cache/tokenizer"))
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    for name, (url, expected) in FILES.items():
        target = args.cache / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.is_file() and sha256(target) == expected:
            print(f"cached {name}")
            continue
        print(f"download {url}")
        with urllib.request.urlopen(url) as response, target.open("wb") as output:
            while chunk := response.read(1 << 20):
                output.write(chunk)
        actual = sha256(target)
        if actual != expected:
            target.unlink(missing_ok=True)
            raise SystemExit(f"hash mismatch for {name}: {actual} != {expected}")
        print(f"verified {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
