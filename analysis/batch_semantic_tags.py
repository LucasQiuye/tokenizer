"""Match independent lexical evidence to complete Qwen4 token surfaces."""

import argparse
from collections import defaultdict
import gzip
from hashlib import sha256
from io import TextIOWrapper
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import duckdb

from build_token_tags import STORAGE_CONFIG
from token_inventory import character_class


ANALYSIS = Path(__file__).resolve().parent
CEDICT = "https://cc-cedict.org/editor/editor.php?handler=Download"
WORDNET = "https://wordnetcode.princeton.edu/3.0/"
PROVINCES = "北京市 天津市 河北省 山西省 内蒙古自治区 辽宁省 吉林省 黑龙江省 上海市 江苏省 浙江省 安徽省 福建省 江西省 山东省 河南省 湖北省 湖南省 广东省 广西壮族自治区 海南省 重庆市 四川省 贵州省 云南省 西藏自治区 陕西省 甘肃省 青海省 宁夏回族自治区 新疆维吾尔自治区 台湾省 香港特别行政区 澳门特别行政区"
PROVINCE_SOURCE = "https://www.locpg.gov.cn/2022-06/07/c_1211652713.htm"
KEYWORDS = {
    "programming.c": (
        "https://www.open-std.org/jtc1/sc22/wg14/www/docs/n3096.pdf",
        "auto break case char const continue double enum extern float inline int restrict sizeof struct typedef union unsigned void volatile",
    ),
    "programming.cpp": (
        "https://eel.is/c++draft/lex.key",
        "class constexpr consteval constinit decltype namespace nullptr noexcept template typename virtual co_await co_return co_yield static_cast dynamic_cast concept requires explicit operator",
    ),
    "programming.rust": (
        "https://doc.rust-lang.org/stable/reference/keywords.html",
        "as async await crate dyn enum fn impl let loop match mod move mut pub ref self Self struct trait unsafe use where",
    ),
    "programming.typescript": (
        "https://www.typescriptlang.org/docs/handbook/2/everyday-types.html",
        "any boolean enum interface never readonly string type unknown",
    ),
}
JSON_STANDARD = "https://www.rfc-editor.org/rfc/rfc8259.html#section-3"
PERSON = re.compile(
    r"^[^,()/]{2,65}\((?:c\.\s*)?\d{3,4}\s*[-–]\s*\d{0,4}(?:\s*BC)?\),.*"
    r"\b(?:poet|writer|politician|philosopher|painter|general|emperor|scientist|historian|actor|composer)\b",
    re.IGNORECASE,
)


def cedict_tags(path: Path) -> dict[str, set[str]]:
    variants: dict[str, set[str]] = defaultdict(set)
    tags: dict[str, set[str]] = defaultdict(set)
    with gzip.open(path, "rt", encoding="utf-8") as entries:
        for line in entries:
            if not line.strip() or line.startswith("#"):
                continue
            traditional, simplified, entry = line.split(maxsplit=2)
            if traditional == simplified:
                variants[traditional].add("shared")
            else:
                variants[traditional].add("hant")
                variants[simplified].add("hans")
            glosses = entry.partition("/")[2].strip().strip("/").split("/")
            normalized = [gloss.casefold() for gloss in glosses]
            for word in {traditional, simplified}:
                if word.endswith("市") and any("prefecture-level city in " in g for g in normalized):
                    tags[word].update(("entity.place.admin.city_level", "lexical.proper_noun"))
                if word.endswith(("区", "區", "县", "縣")) and any(
                    "district of " in g or "county in " in g for g in normalized
                ):
                    tags[word].update(("entity.place.admin.county_level", "lexical.proper_noun"))
                if any(PERSON.search(gloss) for gloss in glosses):
                    tags[word].update(("entity.person", "lexical.proper_noun"))
                if any(g in {"politics", "political party"} for g in normalized):
                    tags[word].add("domain.politics")
    result = {}
    for word, forms in variants.items():
        if all(character_class(character) == "han_ideograph" for character in word):
            language = "language.zh" if len(forms) != 1 else f"language.zh.{next(iter(forms))}"
            result[word] = tags[word] | {language}
    return result


def wordnet_lemmas(path: Path) -> set[str]:
    words = set()
    with ZipFile(path) as archive:
        for part in ("noun", "verb", "adj", "adv"):
            with TextIOWrapper(archive.open(f"wordnet/index.{part}"), encoding="ascii") as entries:
                for line in entries:
                    if line.strip() and not line[0].isspace():
                        lemma = line.split(maxsplit=1)[0]
                        if re.fullmatch(r"[a-z]{2,}", lemma):
                            words.add(lemma)
    return words


def make_lookups(cedict: Path, wordnet: Path) -> dict[str, list[dict]]:
    lookups: dict[str, list[dict]] = defaultdict(list)

    def add(word: str, tags, source_id: str, url: str, method: str, details: dict) -> None:
        for tag_id in sorted(tags):
            lookups[word].append({
                "tag_id": tag_id, "source_id": source_id, "source": url, "locator": word,
                "method": method, "details": details,
            })

    digest = sha256(cedict.read_bytes()).hexdigest()
    for word, tags in cedict_tags(cedict).items():
        add(word, tags, "cc_cedict:" + digest, CEDICT, "dictionary_headword", {
            "sha256": digest, "license": "CC BY-SA 4.0",
            "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
        })
    digest = sha256(wordnet.read_bytes()).hexdigest()
    for word in wordnet_lemmas(wordnet):
        add(word, ["language.en", "form.complete_word"], "wordnet_3.0:" + digest,
            WORDNET, "single_word_lemma", {"sha256": digest, "version": "3.0"})
    for province in PROVINCES.split():
        add(province, ["entity.place.admin.province_level", "lexical.proper_noun"],
            "province_registry", PROVINCE_SOURCE, "official_full_name", {})
    for tag_id, (url, words) in KEYWORDS.items():
        for word in words.split():
            add(word, [tag_id], tag_id + ":keyword_sample", url, "keyword_sample", {})
    for word in ("true", "false", "null"):
        add(word, ["format.json"], "rfc8259", JSON_STANDARD, "json_literal", {})
    return lookups


def apply_batch(db: duckdb.DuckDBPyConnection, path: Path, lookups: dict[str, list[dict]]) -> tuple[int, int]:
    with path.open("w", encoding="utf-8") as output:
        rows = db.execute("SELECT token_id, token_text FROM tokens WHERE source_rank IS NOT NULL AND token_text IS NOT NULL")
        while batch := rows.fetchmany(8192):
            for token_id, text in batch:
                word = text.strip(" ")
                entries = list(lookups.get(word, ()))
                if re.fullmatch(r"[A-Z][a-z]+", word):
                    entries.extend(e for e in lookups.get(word.lower(), ()) if e["method"] == "single_word_lemma")
                for entry in entries:
                    output.write(json.dumps({"token_id": token_id, **entry}, ensure_ascii=False) + "\n")
    return merge_evidence(db, path)


def merge_evidence(db: duckdb.DuckDBPyConnection, path: Path) -> tuple[int, int]:
    db.execute("""
        CREATE OR REPLACE TEMP TABLE batch_candidates AS
        SELECT * FROM read_json(?, format = 'newline_delimited', columns = {
            'token_id': 'INTEGER', 'tag_id': 'VARCHAR', 'source_id': 'VARCHAR',
            'source': 'VARCHAR', 'locator': 'VARCHAR', 'method': 'VARCHAR', 'details': 'JSON'
        })
    """, [str(path)])
    invalid = db.execute("""
        SELECT candidate.tag_id FROM batch_candidates AS candidate
        LEFT JOIN tag_definitions AS definition USING (tag_id)
        WHERE definition.tag_id IS NULL OR NOT definition.assignable OR definition.dimension = '基础类别'
        LIMIT 1
    """).fetchone()
    if invalid:
        raise ValueError(f"Invalid semantic tag: {invalid[0]}")
    db.execute("""
        CREATE OR REPLACE TEMP TABLE batch_new AS
        SELECT candidate.token_id, candidate.tag_id,
               list(struct_pack(source_id := candidate.source_id, source := candidate.source,
                                locator := candidate.locator, method := candidate.method,
                                details := candidate.details) ORDER BY candidate.source_id) AS evidence
        FROM batch_candidates AS candidate LEFT JOIN token_tags AS current USING (token_id, tag_id)
        WHERE NOT coalesce(list_contains(list_transform(current.evidence, entry -> entry.source_id),
                                         candidate.source_id), false)
        GROUP BY candidate.token_id, candidate.tag_id
    """)
    added_links, added_evidence = db.execute("""
        SELECT count(*) FILTER (WHERE current.token_id IS NULL), coalesce(sum(len(incoming.evidence)), 0)
        FROM batch_new AS incoming LEFT JOIN token_tags AS current USING (token_id, tag_id)
    """).fetchone()
    db.execute("""
        UPDATE token_tags SET evidence = list_concat(token_tags.evidence, incoming.evidence)
        FROM batch_new AS incoming
        WHERE token_tags.token_id = incoming.token_id AND token_tags.tag_id = incoming.tag_id;
        INSERT INTO token_tags
        SELECT incoming.* FROM batch_new AS incoming
        ANTI JOIN token_tags USING (token_id, tag_id);
    """)
    return added_links, added_evidence


def report_coverage(db: duckdb.DuckDBPyConnection, path: Path) -> None:
    ordinary = db.execute("SELECT count(*) FROM tokens WHERE source_rank IS NOT NULL").fetchone()[0]
    covered, links = db.execute("""
        SELECT count(DISTINCT t.token_id), count(*)
        FROM token_tags AS t JOIN tag_definitions AS d USING (tag_id)
        WHERE d.dimension NOT IN ('基础类别', '文字系统')
    """).fetchone()
    dimensions = db.execute("""
        SELECT d.dimension, count(DISTINCT tags.token_id) AS token_count
        FROM tag_definitions d LEFT JOIN token_tags tags USING (tag_id)
        WHERE d.dimension <> '基础类别'
        GROUP BY d.dimension ORDER BY token_count DESC, d.dimension
    """).fetchall()
    tags = db.execute("""
        SELECT dimension, label_zh, direct_tokens, expanded_tokens
        FROM tag_coverage WHERE dimension <> '基础类别' ORDER BY dimension, tag_id
    """).fetchall()
    lines = [
        "# DuckDB 语义标签覆盖率", "",
        f"普通 token 共 {ordinary:,} 个。{covered:,} 个至少有一个语义标签，"
        f"覆盖率 **{covered / ordinary:.2%}**，共有 {links:,} 条去重的打标关联。", "",
        "分母为全部普通 token。各分类可以重叠。文字系统是可观测属性，单独统计。",
        "",
        "| 维度 | 去重命中 | 覆盖率 |", "| --- | ---: | ---: |",
        *(f"| {name} | {count:,} | {count / ordinary:.4%} |" for name, count in dimensions),
        "", "| 维度 | 标签 | 直接命中 | 含子类命中 | 含子类覆盖率 |",
        "| --- | --- | ---: | ---: | ---: |",
        *(f"| {dimension} | {name} | {direct:,} | {expanded:,} | {expanded / ordinary:.4%} |"
          for dimension, name, direct, expanded in tags),
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(lines[2])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=ANALYSIS / "token-tags.duckdb")
    parser.add_argument("--cedict", type=Path, required=True)
    parser.add_argument("--wordnet", type=Path, required=True)
    parser.add_argument("--report", type=Path, default=ANALYSIS / "semantic-coverage.md")
    args = parser.parse_args()
    if not args.database.is_file():
        parser.error("Existing three-table DuckDB database required")
    lookups = make_lookups(args.cedict, args.wordnet)
    with TemporaryDirectory(dir=args.database.resolve().parent) as work, duckdb.connect(
        str(args.database), config=STORAGE_CONFIG,
    ) as db:
        db.begin()
        links, evidence = apply_batch(db, Path(work) / "candidates.ndjson", lookups)
        db.commit()
        print(f"Added {links:,} tag links and {evidence:,} evidence records")
        report_coverage(db, args.report)
