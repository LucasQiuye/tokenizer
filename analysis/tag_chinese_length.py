"""Assign Chinese character-count labels to tokens with Chinese evidence."""

import argparse
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import unicodedata

import duckdb

from batch_semantic_tags import report_coverage
from build_token_tags import STORAGE_CONFIG
from token_inventory import character_class


ANALYSIS = Path(__file__).resolve().parent
PARENT_TAG = "language.zh.length"


def apply_lengths(db: duckdb.DuckDBPyConnection, staging: Path) -> Counter[int]:
    eligible = db.execute("""
        SELECT DISTINCT tokens.token_id, token_text
        FROM tokens JOIN token_tags USING (token_id)
        WHERE source_rank IS NOT NULL AND token_text IS NOT NULL
          AND tag_id IN ('language.zh', 'language.zh.hans', 'language.zh.hant', 'language.zh.shared')
    """).fetchall()
    lengths: Counter[int] = Counter()
    with staging.open("w", encoding="ascii") as output:
        for token_id, text in eligible:
            count = sum(character_class(character) == "han_ideograph" for character in text)
            if count:
                lengths[count] += 1
                output.write(f"{token_id},{count}\n")
    if not lengths:
        return lengths

    db.executemany("""
        INSERT INTO tag_definitions (tag_id, label_zh, dimension, parent_tag_id, assignable, definition)
        VALUES (?, ?, '人类语言', ?, ?, ?)
        ON CONFLICT (tag_id) DO NOTHING
    """, [
        (PARENT_TAG, "中文汉字数", "language.zh", False, "按原始 token 中包含的汉字个数筛选"),
        *[
            (f"{PARENT_TAG}.{count}", f"{count} 个汉字", PARENT_TAG, True,
             f"具有中文语义证据的 token 含 {count} 个汉字")
            for count in sorted(lengths)
        ],
    ])
    db.execute("""
        INSERT INTO token_tags (token_id, tag_id, evidence)
        SELECT token_id, ? || '.' || han_count,
               [struct_pack(source_id := 'qwen4_han_count_v1', source := NULL,
                            locator := 'tokens.token_text', method := 'unicode_han_ideograph_count',
                            details := json_object('han_count', han_count, 'unicode_version', ?))]
        FROM read_csv(?, delim = ',', header = false,
                      columns = {'token_id': 'INTEGER', 'han_count': 'INTEGER'})
        ON CONFLICT (token_id, tag_id) DO NOTHING
    """, [PARENT_TAG, unicodedata.unidata_version, str(staging)])
    return lengths


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=ANALYSIS / "token-tags.duckdb")
    parser.add_argument("--report", type=Path, default=ANALYSIS / "semantic-coverage.md")
    args = parser.parse_args()
    if not args.database.is_file():
        parser.error("Existing DuckDB database required")
    with TemporaryDirectory(dir=args.database.resolve().parent) as directory, duckdb.connect(
        str(args.database), config=STORAGE_CONFIG,
    ) as db:
        db.begin()
        counts = apply_lengths(db, Path(directory) / "lengths.csv")
        db.commit()
        print("Han count → tokens:", dict(sorted(counts.items())))
        report_coverage(db, args.report)
