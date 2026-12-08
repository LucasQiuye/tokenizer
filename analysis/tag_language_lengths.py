"""Assign Korean and Japanese character counts and English word counts."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unicodedata

import duckdb

from batch_semantic_tags import WORDNET, report_coverage, wordnet_lemmas
from build_token_tags import STORAGE_CONFIG
from token_inventory import character_class


ANALYSIS = Path(__file__).resolve().parent
UNICODE_SCRIPT = "https://www.unicode.org/reports/tr24/"
LABELS = {
    "ko": ("韩文", "字", "有韩文字形证据的 token 所含韩文字数"),
    "ja": ("日文", "字", "有日文证据的 token 所含假名及汉字数"),
    "en": ("英文", "词", "英文词汇或短语中的单词数"),
}
HANGUL_NAMES = (
    "HANGUL SYLLABLE ", "HANGUL CHOSEONG ", "HANGUL JUNGSEONG ", "HANGUL JONGSEONG ",
    "HANGUL LETTER ", "HALFWIDTH HANGUL LETTER ",
)
KANA_NAMES = ("HIRAGANA LETTER ", "KATAKANA LETTER ", "HALFWIDTH KATAKANA LETTER ")
JAPANESE_COUNTED_MARKS = frozenset("ーｰ々ゝゞヽヾ")
ENGLISH_SURFACE = re.compile(r"[A-Za-z]+(?:[ \t]+[A-Za-z]+)*")
CAMEL_BOUNDARY = re.compile(r"(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")


def script_lengths(text: str, japanese_evidence: bool) -> tuple[int, int, bool]:
    korean, kana, han, marks = 0, 0, 0, 0
    for character in unicodedata.normalize("NFC", text):
        name = unicodedata.name(character, "")
        if name.startswith(HANGUL_NAMES) and not name.endswith("FILLER"):
            korean += 1
        if name.startswith(KANA_NAMES):
            kana += 1
        elif character_class(character) == "han_ideograph":
            han += 1
        elif character in JAPANESE_COUNTED_MARKS:
            marks += 1
    japanese = kana + han + marks if kana or japanese_evidence else 0
    return korean, japanese, bool(kana)


def english_words(text: str, english_evidence: bool, lemmas: set[str]) -> tuple[list[str], str]:
    surface = text.strip(" \t\r\n")
    if not ENGLISH_SURFACE.fullmatch(surface):
        return [], ""
    words = surface.split()
    parts = [part for word in words for part in CAMEL_BOUNDARY.split(word)]
    if len(parts) == 1:
        return (parts, "english_single_lemma_count") if english_evidence else ([], "")
    if not all(part.lower() in lemmas for part in parts):
        return [], ""
    method = "english_camel_case_word_count" if len(parts) > len(words) else "english_phrase_word_count"
    return parts, method


def assign_lengths(
    db: duckdb.DuckDBPyConnection, staging: Path, lemmas: set[str],
) -> dict[str, Counter[int]]:
    counts: dict[str, Counter[int]] = defaultdict(Counter)
    rows = db.execute("""
        WITH evidence AS (
            SELECT token_id, bool_or(tag_id = 'language.en') AS english,
                   bool_or(tag_id = 'language.ja' OR
                     list_contains(list_transform(evidence, entry -> entry.source_id), 'mext')) AS japanese
            FROM token_tags
            WHERE NOT starts_with(tag_id, 'base.')
            GROUP BY token_id
        )
        SELECT t.token_id, t.token_text, coalesce(e.english, false), coalesce(e.japanese, false)
        FROM tokens AS t LEFT JOIN evidence AS e USING (token_id)
        WHERE t.source_rank IS NOT NULL AND t.token_text IS NOT NULL
    """)
    with staging.open("w", encoding="ascii") as output:
        while batch := rows.fetchmany(8192):
            for token_id, text, english_evidence, japanese_evidence in batch:
                korean, japanese, has_kana = script_lengths(text, japanese_evidence)
                english_parts, english_method = english_words(text, english_evidence, lemmas)
                for language, count, method, parts in (
                    ("ko", korean, "hangul_nfc_count", ""),
                    ("ja", japanese, "kana_kanji_count" if has_kana else "attested_japanese_count", ""),
                    ("en", len(english_parts), english_method, "|".join(english_parts)),
                ):
                    if count:
                        counts[language][count] += 1
                        output.write(f"{token_id},{language},{count},{method},{parts}\n")

    if not counts:
        return counts
    definitions = []
    for language, buckets in counts.items():
        label, unit, definition = LABELS[language]
        language_id = f"language.{language}"
        parent = f"{language_id}.length"
        if language in {"ko", "ja"}:
            definitions.append((language_id, label, "language", True, f"有字形或词汇证据支持的{label}用法"))
        definitions.append((parent, f"{label}{unit}数", language_id, False, definition))
        definitions.extend(
            (f"{parent}.{count}", f"{label} {count} {unit}", parent, True, f"{definition}为 {count}")
            for count in sorted(buckets)
        )
    db.executemany("""
        INSERT INTO tag_definitions (tag_id, label_zh, dimension, parent_tag_id, assignable, definition)
        VALUES (?, ?, '人类语言', ?, ?, ?) ON CONFLICT (tag_id) DO NOTHING
    """, definitions)
    db.execute("""
        INSERT INTO token_tags (token_id, tag_id, evidence)
        SELECT token_id, 'language.' || lang || '.length.' || units,
               [struct_pack(
                    source_id := CASE WHEN method = 'english_camel_case_word_count'
                                      THEN 'qwen4_english_camel_case_v1' ELSE 'qwen4_language_lengths_v1' END,
                    source := CASE WHEN lang = 'en' THEN ? WHEN method = 'attested_japanese_count'
                                   THEN 'https://www.mext.go.jp/a_menu/shougai/senshuu/1280736.htm'
                                   ELSE ? END,
                    locator := 'tokens.token_text', method := method,
                    details := json_object('count', units, 'unicode_version', ?,
                                           'english_parts', string_split(parts, '|'))
               )]
        FROM read_csv(?, delim = ',', header = false, columns = {
            'token_id': 'INTEGER', 'lang': 'VARCHAR', 'units': 'INTEGER', 'method': 'VARCHAR', 'parts': 'VARCHAR'
        })
        ON CONFLICT (token_id, tag_id) DO NOTHING
    """, [WORDNET, UNICODE_SCRIPT, unicodedata.unidata_version, str(staging)])
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=ANALYSIS / "token-tags.duckdb")
    parser.add_argument("--report", type=Path, default=ANALYSIS / "semantic-coverage.md")
    parser.add_argument("--wordnet", type=Path, required=True)
    args = parser.parse_args()
    if not args.database.is_file():
        parser.error("Existing DuckDB database required")
    lemmas = wordnet_lemmas(args.wordnet) | {"a", "i"}
    with TemporaryDirectory(dir=args.database.resolve().parent) as directory, duckdb.connect(
        str(args.database), config=STORAGE_CONFIG,
    ) as db:
        db.begin()
        counts = assign_lengths(db, Path(directory) / "lengths.csv", lemmas)
        db.commit()
        for language, buckets in sorted(counts.items()):
            print(f"{LABELS[language][0]}: {sum(buckets.values()):,}", dict(sorted(buckets.items())))
        report_coverage(db, args.report)
