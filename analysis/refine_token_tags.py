"""Expand evidence-backed labels and audit all token/dimension pairs."""

import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from xml.etree.ElementTree import iterparse
from zipfile import ZipFile

import duckdb

from batch_semantic_tags import CEDICT, JSON_STANDARD, WORDNET, merge_evidence, report_coverage
from build_token_tags import STORAGE_CONFIG
from tag_language_lengths import script_lengths


ANALYSIS = Path(__file__).resolve().parent
JMDICT = "https://www.edrdg.org/jmdict/j_jmdict.html"
UCD = "https://www.unicode.org/Public/16.0.0/ucd/Scripts.txt"
CLANG = "https://raw.githubusercontent.com/llvm/llvm-project/llvmorg-20.1.8/clang/include/clang/Basic/TokenKinds.def"
RUST = "https://doc.rust-lang.org/reference/keywords.html#strict-keywords"
TYPESCRIPT = "https://raw.githubusercontent.com/microsoft/TypeScript/v5.9.3/src/compiler/scanner.ts"
POLITICS = {
    "politics", "politician", "political party", "political system", "political reform",
    "election", "election campaign", "parliament", "legislature", "political opposition",
    "political movement", "coalition government", "political power", "communism",
    "socialism", "democracy", "referendum", "constitution", "head of state",
}
ADMIN_SUFFIX = re.compile(r"(特别行政区|特別行政區|自治[区區州縣县]|[省市县縣区區])$")
PARTS_OF_SPEECH = {
    "noun": "名词", "verb": "动词", "adjective": "形容词", "adverb": "副词",
    "pronoun": "代词", "particle": "助词", "interjection": "感叹词",
}
JAPANESE_POS_TERMS = re.compile(r"\b(" + "|".join(PARTS_OF_SPEECH) + r")s?\b")
AUDIT = """
CREATE OR REPLACE VIEW token_dimension_assessment AS
WITH dimensions AS (SELECT DISTINCT dimension FROM tag_definitions),
hits AS (
    SELECT token_id, dimension, count(*) AS tag_count
    FROM token_tags JOIN tag_definitions USING(tag_id)
    GROUP BY token_id, dimension
)
SELECT t.token_id, t.source_rank, d.dimension, coalesce(h.tag_count, 0) AS tag_count,
       CASE WHEN h.tag_count > 0 THEN 'matched'
            WHEN t.source_rank IS NULL OR t.token_text IS NULL THEN 'not_applicable'
            ELSE 'no_evidence'
       END AS status
FROM tokens AS t CROSS JOIN dimensions AS d
LEFT JOIN hits AS h ON h.token_id = t.token_id AND h.dimension = d.dimension
"""


def vocabulary(db):
    by_surface = defaultdict(list)
    for token_id, text in db.execute("""
        SELECT token_id, token_text FROM tokens WHERE source_rank IS NOT NULL AND token_text IS NOT NULL
    """).fetchall():
        by_surface[text.strip(" ")].append(token_id)
    return by_surface


def emit(output, tokens, tags, source_id, url, locator, method, details=None):
    for token_id in tokens:
        for tag_id in sorted(tags):
            output.write(json.dumps({
                "token_id": token_id, "tag_id": tag_id, "source_id": source_id, "source": url,
                "locator": locator, "method": method, "details": details or {},
            }, ensure_ascii=False) + "\n")


def chinese_lexicon(path):
    headers = set()
    political = set()
    with gzip.open(path, "rt", encoding="utf-8") as entries:
        for line in entries:
            if not line.strip() or line.startswith("#"):
                continue
            traditional, simplified, entry = line.split(maxsplit=2)
            forms = {traditional, simplified}
            headers.update(forms)
            glosses = entry.partition("/")[2].strip().strip("/").casefold().split("/")
            if any(gloss in POLITICS for gloss in glosses):
                political.update(forms)
    return headers, political


def english_compound_nouns(path):
    """Require the closed form and spaced form to name the same noun synset."""
    single = {}
    spaced = []
    with ZipFile(path) as archive, archive.open("wordnet/index.noun") as lines:
        for line in lines:
            if line[:1].isspace():
                continue
            fields = line.decode("ascii").split()
            if not fields:
                continue
            name, _, synsets, *_ = fields
            offsets = set(fields[-int(synsets):])
            if re.fullmatch(r"[a-z]+", name):
                single[name] = offsets
            elif re.fullmatch(r"[a-z]+(?:_[a-z]+)+", name):
                spaced.append((name, offsets))
    matches = defaultdict(set)
    for spaced_name, offsets in spaced:
        closed_name = spaced_name.replace("_", "")
        if offsets & single.get(closed_name, set()):
            matches[closed_name].add(spaced_name.replace("_", " "))
    return matches


def named_entity_candidates(args, surfaces, output):
    # Restrict WordNet's noun hierarchy to the physical/person/group senses.
    roots = {
        "00007846": "entity.person",
        "08574314": "entity.place",
        "08008335": "entity.organization",
        "08276342": "entity.organization.education",
        "04511002": "entity.organization.university",
        "08286163": "entity.organization.university",
        "08286569": "entity.organization.university",
    }
    hierarchy = {}
    instances = []
    with ZipFile(args.wordnet) as archive, archive.open("wordnet/data.noun") as lines:
        for line in lines:
            if not line or line[:1].isspace():
                continue
            fields = line.decode("ascii").split("|", 1)[0].split()
            offset = fields[0]
            pointer_count_index = 4 + 2 * int(fields[3], 16)
            names = set(fields[4:pointer_count_index:2]) & surfaces.keys()
            pointers = fields[pointer_count_index + 1:]
            parent = set()
            instance_of = set()
            for symbol, destination, part_of_speech, level in zip(
                pointers[::4], pointers[1::4], pointers[2::4], pointers[3::4], strict=True,
            ):
                if part_of_speech == "n" and level == "0000":
                    if symbol == "@":
                        parent.add(destination)
                    elif symbol == "@i":
                        instance_of.add(destination)
            hierarchy[offset] = parent
            if names and instance_of:
                instances.append((offset, names, instance_of))
    if not roots.keys() <= hierarchy.keys():
        raise ValueError("Expected WordNet 3.0 noun taxonomy")

    matches = defaultdict(set)
    for offset, names, parents in instances:
        categories = set()
        visited = set()
        queue = list(parents)
        while queue:
            parent = queue.pop()
            if parent in visited:
                continue
            visited.add(parent)
            if parent in roots:
                categories.add(roots[parent])
            queue.extend(hierarchy.get(parent, ()))
        # Keep the most specific organizational type per sense.
        for narrower, broader in (
            ("entity.organization.university", "entity.organization.education"),
            ("entity.organization.university", "entity.organization"),
            ("entity.organization.education", "entity.organization"),
        ):
            if narrower in categories:
                categories.discard(broader)
        if categories:
            for word in names:
                for tag in categories | {"lexical.proper_noun"}:
                    matches[word, tag].add(offset)
    digest = sha256(args.wordnet.read_bytes()).hexdigest()
    for (word, tag), senses in sorted(matches.items()):
        emit(output, surfaces[word], [tag], "pdca_wordnet_instances:" + digest, WORDNET, word,
             "exact_case_named_instance", {"noun_synsets": sorted(senses)})


def english_pos_candidates(db, args, output):
    lemmas = defaultdict(set)
    with ZipFile(args.wordnet) as archive:
        for part, tag in (("noun", "noun"), ("verb", "verb"), ("adj", "adjective"), ("adv", "adverb")):
            with archive.open(f"wordnet/index.{part}") as source:
                for line in source:
                    if line and not line[:1].isspace():
                        lemma = line.split(maxsplit=1)[0].decode("ascii")
                        if re.fullmatch(r"[a-z]+", lemma):
                            lemmas[lemma].add("pos." + tag)
    digest = sha256(args.wordnet.read_bytes()).hexdigest()
    for token_id, text in db.execute("""
        SELECT token_id, token_text FROM tokens JOIN token_tags USING (token_id)
        WHERE tag_id = 'language.en' AND token_text IS NOT NULL
    """).fetchall():
        word = text.strip(" ").lower()
        emit(output, [token_id], lemmas.get(word, ()), "pdca_wordnet_pos:" + digest,
             WORDNET, word, "exact_index_part_of_speech")


def japanese_words(path, surfaces):
    words = defaultdict(set)
    with gzip.open(path, "rb") as source:
        parser = iterparse(source, events=("start", "end"))
        _, root = next(parser)
        for event, element in parser:
            if event != "end" or element.tag != "entry":
                continue
            positions = {item.text.lower() for item in element.findall("sense/pos") if item.text}
            lexical = {
                "pos." + match[1] for descriptor in positions
                if (match := JAPANESE_POS_TERMS.search(descriptor))
            }
            bound = bool(positions & {"prefix", "suffix"})
            if lexical or bound:
                for reading in (*element.findall("k_ele/keb"), *element.findall("r_ele/reb")):
                    if reading.text in surfaces:
                        if lexical:
                            words[reading.text].update(lexical | {"form.complete_word"})
                        if bound:
                            words[reading.text].add("form.word_fragment")
            root.clear()
    return words


def dictionary_candidates(db, args, surfaces, output):
    headers, politics = chinese_lexicon(args.cedict)
    digest = sha256(args.cedict.read_bytes()).hexdigest()
    source_id = "pdca_cedict:" + digest
    for word in sorted(politics & surfaces.keys()):
        emit(output, surfaces[word], ["domain.politics"], source_id, CEDICT, word,
             "restricted_exact_political_gloss", {"license": "CC BY-SA 4.0"})
    places = db.execute("""
        SELECT DISTINCT token_text FROM tokens JOIN token_tags USING (token_id)
        WHERE starts_with(tag_id, 'entity.place.admin.') AND token_text IS NOT NULL
    """).fetchall()
    for word in sorted({text.strip(" ") for (text,) in places}):
        suffix = ADMIN_SUFFIX.search(word)
        if suffix and word[:suffix.start()] in headers and suffix.group() in headers:
            emit(output, surfaces[word], ["formation.compound", "formation.compound.noun"],
                 source_id, CEDICT, word, "attested_administrative_name_with_lexical_head",
                 {"parts": [word[:suffix.start()], suffix.group()], "license": "CC BY-SA 4.0"})

    english = english_compound_nouns(args.wordnet)
    digest = sha256(args.wordnet.read_bytes()).hexdigest()
    for word, tokens in surfaces.items():
        if spans := english.get(word.lower()):
            emit(output, tokens, ["formation.compound", "formation.compound.noun"],
                 "pdca_wordnet:" + digest, WORDNET, word, "closed_and_spaced_share_noun_synset",
                 {"spaced_forms": sorted(spans)})

    japanese = japanese_words(args.sources / "JMdict_e.gz", surfaces)
    lengths = Counter()
    digest = sha256((args.sources / "JMdict_e.gz").read_bytes()).hexdigest()
    for word, positions in sorted(japanese.items()):
        tags = positions | {"language.ja"}
        _, length, _ = script_lengths(word, True)
        if length:
            tags.add(f"language.ja.length.{length}")
            lengths[length] += 1
        emit(output, surfaces[word], tags, "pdca_jmdict:" + digest, JMDICT, word,
             "exact_dictionary_headword_and_part_of_speech",
             {"license": "CC BY-SA 4.0", "license_url": "https://www.edrdg.org/edrdg/licence.html"})
    db.executemany("""
        INSERT INTO tag_definitions (tag_id, label_zh, dimension, parent_tag_id, assignable, definition)
        VALUES (?, ?, '人类语言', 'language.ja.length', true, ?)
        ON CONFLICT DO NOTHING
    """, [(f"language.ja.length.{n}", f"日文 {n} 字", f"日文词条含 {n} 个计数字符") for n in lengths])


def compiler_keywords(path):
    c, cpp = set(), set()
    pattern = re.compile(r"^([A-Z0-9_]+)\(\s*([A-Za-z_][A-Za-z_0-9]*)([^\n]*)", re.M)
    for macro, word, flags in pattern.findall(path.read_text()):
        if word.startswith("__") or word in {"_ExtInt", "_Float16"}:
            continue
        common = macro in {"KEYWORD", "UNARY_EXPR_OR_TYPE_TRAIT"} and "KEYALL" in flags
        if common or macro in {"C99_KEYWORD", "C23_KEYWORD"} or re.search(r"\bKEY(?:C99|C11|C23|NOCXX)\b", flags):
            c.add(word)
        if (common and not word.startswith("_")) or macro.startswith(("CXX11_", "CXX20_", "CXX_KEYWORD_", "COROUTINES_", "MODULES_")) or (
            macro in {"KEYWORD", "C99_KEYWORD"} and re.search(r"\b(?:KEYCXX|BOOLSUPPORT|WCHARSUPPORT|CHAR8SUPPORT)\b", flags)
        ):
            cpp.add(word)
    return c, cpp


def rules_candidates(args, surfaces, output):
    c, cpp = compiler_keywords(args.sources / "TokenKinds.def")
    rust_html = (args.sources / "rust-keywords.html").read_text()
    strict = rust_html.split('id="grammar-STRICT_KEYWORDS"', 1)[1].split("</p>", 1)[0]
    rust = set(re.findall(r'class="grammar-literal">([A-Za-z_]+)<', strict))
    scanner = (args.sources / "scanner.ts").read_text()
    section = scanner.split("export const textToKeywordObj", 1)[1].split("\n};", 1)[0]
    ts = set(re.findall(r"^\s*([a-z]+): SyntaxKind\.\w+Keyword,", section, re.M))
    for tag, words, url, filename in (
        ("programming.c", c, CLANG, "TokenKinds.def"), ("programming.cpp", cpp, CLANG, "TokenKinds.def"),
        ("programming.rust", rust, RUST, "rust-keywords.html"), ("programming.typescript", ts, TYPESCRIPT, "scanner.ts"),
    ):
        if len(words) < 25:
            raise ValueError(f"Keyword source incomplete: {filename}")
        digest = sha256((args.sources / filename).read_bytes()).hexdigest()
        for word in sorted(words & surfaces.keys()):
            emit(output, surfaces[word], [tag], "pdca_" + tag + ":" + digest, url, word, "lexer_keyword")
    for text, tokens in surfaces.items():
        if text.startswith(("{", "[")) and text.endswith(("}", "]")):
            try:
                parsed = json.loads(text, parse_constant=lambda value: None)
            except (ValueError, RecursionError):
                continue
            if isinstance(parsed, (dict, list)) and not re.search(r"\b(?:NaN|Infinity)\b", text):
                emit(output, tokens, ["format.json"], "pdca_rfc8259", JSON_STANDARD, text, "complete_json_container")
    for suffix in ("'s", "'t", "'re", "'ve", "'m", "'ll", "'d"):
        if suffix in surfaces:
            emit(output, surfaces[suffix], ["form.word_fragment"], "pdca_qwen4_contractions",
                 "https://huggingface.co/Qwen/Qwen4-35B-A3B/blob/849378c8db0d4537b7c6731738147378729d8920/tokenization_qwen4.py",
                 suffix, "standalone_apostrophe_suffix")


def script_candidates(db, args, output):
    path = args.sources / "Scripts.txt"
    rows = []
    for line in path.read_text().splitlines():
        data = line.split("#", 1)[0].strip()
        if data:
            code_points, name = (part.strip() for part in data.split(";"))
            first, _, last = code_points.partition("..")
            rows.append((int(first, 16), int(last or first, 16), name))
    rows.sort()
    starts = [first for first, _, _ in rows]
    names = set()
    digest = sha256(path.read_bytes()).hexdigest()
    tokens = db.execute("""
        SELECT token_id, token_text FROM tokens WHERE source_rank IS NOT NULL AND token_text IS NOT NULL
    """).fetchall()
    for token_id, original in tokens:
        found = set()
        for character in original:
            code_point = ord(character)
            i = bisect_right(starts, code_point) - 1
            if i >= 0 and code_point <= rows[i][1]:
                found.add(rows[i][2])
        names.update(found)
        for name in sorted(found):
            emit(output, [token_id], ["script." + name.lower()], "pdca_ucd:" + digest,
                 UCD, name, "unicode_script_property")
    db.executemany("""
        INSERT INTO tag_definitions (tag_id, label_zh, dimension, assignable, definition)
        VALUES (?, ?, '文字系统', true, ?) ON CONFLICT DO NOTHING
    """, [("script." + name.lower(), name.replace("_", " "), f"原始字符含 Unicode Script={name}")
          for name in sorted(names)])


def snapshot(db):
    return dict(db.execute("""
        SELECT d.dimension, count(DISTINCT t.token_id)
        FROM tag_definitions d LEFT JOIN token_tags t USING (tag_id)
        GROUP BY d.dimension ORDER BY d.dimension
    """).fetchall())


def validate(db):
    if db.execute("""
        SELECT 1 FROM token_tags AS tags
        LEFT JOIN tokens USING (token_id) LEFT JOIN tag_definitions USING (tag_id)
        WHERE tokens.token_id IS NULL OR tag_definitions.assignable IS DISTINCT FROM true
           OR (NOT starts_with(tags.tag_id, 'base.') AND len(tags.evidence) = 0)
           OR len(tags.evidence) <> len(list_distinct(list_transform(tags.evidence, item -> item.source_id)))
        LIMIT 1
    """).fetchone():
        raise ValueError("Tag inventory contains an invalid assignment or missing evidence")
    if db.execute("""
        SELECT 1 FROM tokens LEFT JOIN token_tags AS tags
          ON tokens.token_id = tags.token_id AND starts_with(tags.tag_id, 'base.')
        GROUP BY tokens.token_id HAVING count(tags.tag_id) <> 1 LIMIT 1
    """).fetchone():
        raise ValueError("A token does not have exactly one basic class")


def run(db, args, directory):
    initial = snapshot(db)
    db.executemany("""
        INSERT INTO tag_definitions (tag_id, label_zh, dimension, assignable, definition)
        VALUES (?, ?, '词性', true, ?) ON CONFLICT DO NOTHING
    """, [(f"pos.{key}", label, f"词典支持整个 token 在某个义项中用作{label}")
          for key, label in PARTS_OF_SPEECH.items()])
    surfaces = vocabulary(db)
    phases = []
    for name, writer in (
        ("词典和术语证据", lambda out: dictionary_candidates(db, args, surfaces, out)),
        ("编程语言、JSON 和词片段", lambda out: rules_candidates(args, surfaces, out)),
        ("英文词典词性", lambda out: english_pos_candidates(db, args, out)),
        ("Unicode 文字系统", lambda out: script_candidates(db, args, out)),
    ):
        path = directory / f"phase-{len(phases)}.jsonl"
        with path.open("w", encoding="utf-8") as output:
            writer(output)
        with path.open("rb") as output:
            has_candidates = bool(output.read(1))
        if has_candidates:
            phases.append((name, path))

    rounds = []
    stable = 0
    refinement = directory / "named-entities.jsonl"
    while stable < 2:
        if len(rounds) == 1:
            # When initial checks leave entity coverage unchanged, audit WordNet instances.
            with refinement.open("w", encoding="utf-8") as output:
                named_entity_candidates(args, surfaces, output)
            if refinement.stat().st_size:
                phases.append(("专名实例补查", refinement))
        before = snapshot(db)
        changes = []
        for name, path in phases:
            links, evidence = merge_evidence(db, path)
            changes.append((name, links, evidence))
        validate(db)
        unchanged = len(rounds) >= 1 and not any(
            links or evidence for _, links, evidence in changes
        ) and before == snapshot(db)
        stable = stable + 1 if unchanged else 0
        rounds.append(changes)
        print(f"Round {len(rounds)}: {changes}", flush=True)
    db.execute(AUDIT)
    return initial, rounds


def report_pdca(db, path, initial, rounds):
    final = snapshot(db)
    margins = db.execute("""
        SELECT dimension, count(*) FILTER (WHERE status = 'matched'),
               count(*) FILTER (WHERE status = 'no_evidence'),
               count(*) FILTER (WHERE status = 'not_applicable')
        FROM token_dimension_assessment GROUP BY dimension ORDER BY dimension
    """).fetchall()
    total = db.execute("SELECT count(*) FROM tokens").fetchone()[0]
    assert all(matched + pending + outside == total for _, matched, pending, outside in margins)
    lines = [
        "# Token 打标 PDCA 记录", "",
        "Plan 阶段按词典词条、编译器或格式规范、Unicode 字符属性补足已有分类。Do 阶段逐组写入证据。"
        "Check 阶段核对引用、证据和基础标签唯一性。首轮实体覆盖不变，Act 阶段补查 WordNet 明确标为实例的专名。"
        "再重跑各组规则，比较新增关联、证据和维度覆盖。", "",
        "| 轮次 | 规则组 | 新增标签关联 | 新增证据 |",
        "| ---: | --- | ---: | ---: |",
        *(f"| {i} | {name} | {links:,} | {evidence:,} |"
          for i, changes in enumerate(rounds, 1) for name, links, evidence in changes),
        "", "已达到固定输入下的收敛条件。最后两轮均没有新增标签、证据或维度覆盖变化。", "",
        "| 维度 | 运行前命中 | 已命中 | 当前规则未获证据 | 不适用 |",
        "| --- | ---: | ---: | ---: | ---: |",
        *(f"| {dimension} | {initial.get(dimension, 0):,} | {matched:,} | {pending:,} | {outside:,} |"
          for dimension, matched, pending, outside in margins),
        "", "文字系统是字符属性。Latin、Han 等属性可以缩小待评估集合，语言标签依赖独立证据。", "",
        "`token_dimension_assessment` 视图可按原始 token 和维度查到三个评估状态。"
        "`no_evidence` 表示本批已加载的证据没有匹配到该维度，后续词典和语料可继续扩展覆盖。", "",
    ]
    assert all(final[dimension] == matched for dimension, matched, *_ in margins)
    path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=ANALYSIS / "token-tags.duckdb")
    parser.add_argument("--cedict", type=Path, required=True)
    parser.add_argument("--wordnet", type=Path, required=True)
    parser.add_argument("--sources", type=Path, required=True)
    args = parser.parse_args()
    if not args.database.is_file():
        parser.error("Existing DuckDB database required")
    with TemporaryDirectory(dir=args.database.resolve().parent) as directory, duckdb.connect(
        str(args.database), config=STORAGE_CONFIG,
    ) as db:
        db.begin()
        initial, rounds = run(db, args, Path(directory))
        db.commit()
        report_pdca(db, ANALYSIS / "tag-pdca.md", initial, rounds)
        report_coverage(db, ANALYSIS / "semantic-coverage.md")
