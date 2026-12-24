"""Export the selective tokenizer vocabulary for the web playground."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

WEB = Path(__file__).resolve().parents[1]
REPO = WEB.parent
DEFAULT_INPUT = REPO / "analysis" / "out" / "qwen4-selective"
DEFAULT_OUTPUT = WEB / "public" / "selective-vocab.json"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="directory with vocab.jsonl and manifest.json")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    manifest = json.loads((args.input / "manifest.json").read_text(encoding="utf-8"))
    rows = [
        json.loads(line)
        for line in (args.input / "vocab.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    payload = {
        "name": manifest["name"],
        "total": len(rows),
        "tiers": manifest["tiers"],
        "selectors": manifest["selectors"],
        "specialTokens": manifest["special_tokens"],
        "rows": [
            [
                row["bytes_hex"],
                row["text"],
                row["tier"],
                row["source_rank"],
                row["selectors"],
                row["protected"],
                row["origin"],
            ]
            for row in rows
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {len(rows):,} tokens to {args.output} ({args.output.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()