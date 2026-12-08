"""Export the top-N token tags from analysis/token-tags.duckdb for the web UI."""

import argparse
import gzip
import json
from pathlib import Path

import duckdb

WEB = Path(__file__).resolve().parents[1]
REPO = WEB.parent
DEFAULT_DATABASE = REPO / "analysis" / "token-tags.duckdb"
DEFAULT_OUTPUT = WEB / "server" / "data" / "tokens.json.gz"

SCRIPT_LABELS_ZH = {
    "arabic": "阿拉伯文", "armenian": "亚美尼亚文", "bengali": "孟加拉文",
    "braille": "盲文", "common": "通用", "cyrillic": "西里尔文",
    "devanagari": "天城文", "ethiopic": "埃塞俄比亚文", "georgian": "格鲁吉亚文",
    "greek": "希腊文", "gujarati": "古吉拉特文", "gurmukhi": "古木基文",
    "han": "汉字", "hangul": "韩文", "hebrew": "希伯来文", "hiragana": "平假名",
    "inherited": "继承", "kannada": "卡纳达文", "katakana": "片假名",
    "khmer": "高棉文", "lao": "老挝文", "latin": "拉丁文",
    "malayalam": "马拉雅拉姆文", "myanmar": "缅甸文", "oriya": "奥里亚文",
    "sinhala": "僧伽罗文", "tamil": "泰米尔文", "telugu": "泰卢固文",
    "thaana": "塔安娜文", "thai": "泰文", "tibetan": "藏文",
}


def display(text: str) -> str:
    out = []
    for ch in text:
        if ch == "\\":
            out.append("\\\\")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif ord(ch) < 32 or ord(ch) == 127:
            out.append(f"\\x{ord(ch):02x}")
        else:
            out.append(ch)
    return "".join(out)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    with duckdb.connect(str(args.database), read_only=True) as con:
        rows = con.execute(
            """
            SELECT t.source_rank, t.token_id, t.token_text, t.token_bytes,
                   list_sort(list(DISTINCT x.tag_id)) AS tags
            FROM tokens t
            LEFT JOIN token_tags x USING (token_id)
            WHERE (? IS NULL OR t.source_rank < ?)
            GROUP BY 1, 2, 3, 4
            ORDER BY t.source_rank NULLS LAST, t.token_id
            """,
            [args.limit, args.limit],
        ).fetchall()
        label_rows = con.execute(
            "SELECT tag_id, label_zh FROM tags WHERE dimension_id IN ('base', 'script', 'ascii')"
        ).fetchall()
        semantic_label_rows = con.execute(
            "SELECT tag_id, label_zh FROM tags WHERE dimension_id NOT IN ('base', 'script', 'ascii')"
        ).fetchall()
        derived_rows = con.execute(
            "SELECT tag_id FROM tags WHERE evidence_class = 'derived'"
        ).fetchall()

    base_labels = {
        tag_id.removeprefix("base."): label
        for tag_id, label in label_rows
        if tag_id.startswith("base.")
    }
    script_labels = {
        tag_id.removeprefix("script."): SCRIPT_LABELS_ZH.get(
            tag_id.removeprefix("script."), label
        )
        for tag_id, label in label_rows
        if tag_id.startswith("script.")
    }
    ascii_labels = {
        tag_id.removeprefix("ascii."): label
        for tag_id, label in label_rows
        if tag_id.startswith("ascii.")
    }
    semantic_labels = dict(semantic_label_rows)
    derived_tags = {tag_id for (tag_id,) in derived_rows}

    tokens = []
    semantic_tokens = 0
    for rank, token_id, text, raw, tags in rows:
        tags = tags or []
        shown = display(text) if text is not None else f"bytes:{raw.hex()}"
        if any(tag not in derived_tags for tag in tags):
            semantic_tokens += 1
        tokens.append(
            [
                rank,
                token_id,
                text or "",
                shown,
                next((tag.removeprefix("base.") for tag in tags if tag.startswith("base.")), ""),
                [tag.removeprefix("script.") for tag in tags if tag.startswith("script.")],
                [tag.removeprefix("ascii.") for tag in tags if tag.startswith("ascii.")],
                [tag for tag in tags if not tag.startswith(("base.", "script.", "ascii."))],
            ]
        )

    payload = {
        "scope": f"全部 {len(tokens):,} 个 token",
        "source": "analysis/token-tags.duckdb",
        "generatedAt": "2026-12-05",
        "total": len(tokens),
        "semanticTokens": semantic_tokens,
        "labels": {
            "bases": base_labels,
            "scripts": script_labels,
            "ascii": ascii_labels,
            "tags": semantic_labels,
        },
        "derivedTags": sorted(derived_tags),
        "tokens": tokens,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    args.output.write_bytes(gzip.compress(encoded, 9))
    print(f"wrote {len(tokens)} tokens to {args.output} ({args.output.stat().st_size:,} bytes gzip)")


if __name__ == "__main__":
    main()
