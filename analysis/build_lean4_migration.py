#!/usr/bin/env python3
"""Generate the Lean 4 migration from analysis/lean4-token-catalog.json."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

CATALOG_VERSION = 13
SOURCE_ID = "lean4-catalog-v1"
SOURCE = "Lean 4 parser token table + Mathlib tactic vocabulary"
DEFINITIONS = {
    "command": "Lean 4 命令与 # 命令。",
    "declaration": "Lean 4 声明、模块结构与命名空间命令。",
    "modifier": "Lean 4 声明修饰符。",
    "term": "Lean 4 项语法与项级关键字。",
    "tactic": "Lean 4 / Mathlib 常用证明策略。",
    "tactic_combinator": "Lean 4 策略组合子与诊断命令。",
    "syntax": "Lean 4 语法扩展、宏与 notation 命令。",
    "attribute": "Lean 4 属性。",
    "option": "Lean 4 选项名。",
    "operator": "Lean 4 操作符与 Unicode 记号。",
    "quotation": "Lean 4 语法引用。",
    "type": "Lean 4 常用类型与类型类。",
    "delimiter": "Lean 特有括号与定界符。",
    "math": "常见数学符号与记号：希腊字母、拉丁数学字母、集合、逻辑、求和积分和箭头。",
}


def q(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", type=Path, default=Path("analysis/lean4-token-catalog.json"))
    parser.add_argument("--output", type=Path, default=Path("analysis/migrate-v2/26-lean4-tokens.sql"))
    args = parser.parse_args()

    catalog = json.loads(args.catalog.read_text())
    categories = catalog["categories"]
    tokens = catalog["tokens"]
    lines: list[str] = []
    add = lines.append

    add("-- Lean 4 lexical roles and token catalog.")
    add("--")
    add("-- Qwen4-native tokens and supplemental Lean 4 tokens are kept apart:")
    add("--   lean4_tokens.origin = 'qwen4'       => has rows in lean4_token_matches")
    add("--   lean4_tokens.origin = 'supplemental' => absent from Qwen4; never in token_tags")
    add("-- Only Qwen4 token rows receive token_tags and tag_evidence.")
    add("--")
    add(f"-- Catalog: {args.catalog}")
    add(f"-- Source: {SOURCE}")
    add("")

    add("CREATE TABLE IF NOT EXISTS lean4_tokens (")
    add("    token_text VARCHAR PRIMARY KEY,")
    add("    origin VARCHAR NOT NULL CHECK (origin IN ('qwen4', 'supplemental')),")
    add("    source_id VARCHAR NOT NULL,")
    add("    source VARCHAR NOT NULL,")
    add("    locator VARCHAR NOT NULL,")
    add("    details JSON NOT NULL DEFAULT '{}'")
    add(");")
    add("")
    add("CREATE TABLE IF NOT EXISTS lean4_token_roles (")
    add("    token_text VARCHAR NOT NULL REFERENCES lean4_tokens(token_text),")
    add("    tag_id VARCHAR NOT NULL REFERENCES tags(tag_id),")
    add("    PRIMARY KEY (token_text, tag_id)")
    add(");")
    add("")
    add("CREATE TABLE IF NOT EXISTS lean4_token_matches (")
    add("    token_text VARCHAR NOT NULL REFERENCES lean4_tokens(token_text),")
    add("    token_id INTEGER NOT NULL REFERENCES tokens(token_id),")
    add("    match_kind VARCHAR NOT NULL CHECK (match_kind IN ('exact', 'leading_space', 'trailing_space', 'both')),")
    add("    PRIMARY KEY (token_text, token_id)")
    add(");")
    add("")
    add("INSERT INTO dimensions VALUES")
    add(f"    ('lean4', 'Lean 4 语法', 'Lean 4 token 的语法角色；语言身份由 programming.lean 表示', 1);")
    add("")
    add("INSERT INTO tags VALUES")
    add(f"    ('lean4', 'Lean 4 语法', 'lean4', NULL, false, 'contextual', 'code',")
    add(f"     'Lean 4 语法角色的分组标签，不直接赋值。', 1, {CATALOG_VERSION});")
    add("")
    add("INSERT INTO tags VALUES")
    rows = []
    for category, label in categories.items():
        rows.append(
            f"    ('lean4.{category}', {q(label)}, 'lean4', 'lean4', true, 'lexical', 'code', "
            f"{q(DEFINITIONS[category])}, 1, {CATALOG_VERSION})"
        )
    add(",\n".join(rows) + ";")
    add("")

    add("INSERT INTO tag_requirements VALUES")
    reqs = [f"    ('lean4.{category}', 1, 'programming.lean')" for category in categories]
    add(",\n".join(reqs) + ";")
    add("")

    add("CREATE TEMP TABLE lean4_catalog_import (")
    add("    token_text VARCHAR,")
    add("    source_id VARCHAR,")
    add("    source VARCHAR,")
    add("    locator VARCHAR,")
    add("    details JSON")
    add(");")
    add("")
    add("INSERT INTO lean4_catalog_import VALUES")
    values = []
    details = json.dumps({"catalog": str(args.catalog), "version": catalog["version"]}, ensure_ascii=False)
    for item in tokens:
        text = item["text"]
        values.append(f"    ({q(text)}, {q(SOURCE_ID)}, {q(SOURCE)}, {q(text)}, {q(details)})")
    add(",\n".join(values) + ";")
    add("")

    add("INSERT INTO lean4_tokens")
    add("SELECT token_text, 'supplemental', source_id, source, locator, details")
    add("FROM lean4_catalog_import;")
    add("")

    add("CREATE TEMP TABLE lean4_roles_import (")
    add("    token_text VARCHAR,")
    add("    tag_id VARCHAR")
    add(");")
    add("")
    add("INSERT INTO lean4_roles_import VALUES")
    values = []
    for item in tokens:
        for category in item["categories"]:
            values.append(f"    ({q(item['text'])}, 'lean4.{category}')")
    add(",\n".join(values) + ";")
    add("")
    add("INSERT INTO lean4_token_roles")
    add("SELECT token_text, tag_id FROM lean4_roles_import;")
    add("")

    add("INSERT INTO lean4_token_matches")
    add("SELECT c.token_text, t.token_id,")
    add("       CASE")
    add("         WHEN t.token_text = c.token_text THEN 'exact'")
    add("         WHEN regexp_matches(t.token_text, '^\\s') AND regexp_matches(t.token_text, '\\s$') THEN 'both'")
    add("         WHEN regexp_matches(t.token_text, '^\\s') THEN 'leading_space'")
    add("         ELSE 'trailing_space'")
    add("       END")
    add("FROM lean4_tokens AS c")
    add("JOIN tokens AS t")
    add("  ON t.token_text IS NOT NULL")
    add(" AND regexp_replace(regexp_replace(t.token_text, '^\\s+', ''), '\\s+$', '') = c.token_text;")
    add("")
    add("UPDATE lean4_tokens AS c")
    add("SET origin = 'qwen4'")
    add("WHERE EXISTS (")
    add("    SELECT 1 FROM lean4_token_matches AS m WHERE m.token_text = c.token_text")
    add(");")
    add("")

    add("-- Lean syntax tokens are also Lean language tokens.")
    add("INSERT OR IGNORE INTO token_tags")
    add("SELECT DISTINCT m.token_id, 'programming.lean'")
    add("FROM lean4_token_matches AS m;")
    add("")
    add("INSERT OR IGNORE INTO tag_evidence")
    add("SELECT DISTINCT m.token_id, 'programming.lean',")
    add(f"       {q(SOURCE_ID)}, {q(SOURCE)}, c.token_text,")
    add("       'lean4_catalog', 'universal',")
    add("       json_object('catalog', 'analysis/lean4-token-catalog.json',")
    add("                   'token_text', c.token_text, 'origin', c.origin)")
    add("FROM lean4_token_matches AS m")
    add("JOIN lean4_tokens AS c USING (token_text);")
    add("")

    add("INSERT OR IGNORE INTO token_tags")
    add("SELECT DISTINCT m.token_id, r.tag_id")
    add("FROM lean4_token_matches AS m")
    add("JOIN lean4_token_roles AS r USING (token_text);")
    add("")
    add("INSERT OR IGNORE INTO tag_evidence")
    add("SELECT DISTINCT m.token_id, r.tag_id,")
    add(f"       {q(SOURCE_ID)}, {q(SOURCE)}, c.token_text,")
    add("       'lean4_catalog', 'code',")
    add("       json_object('catalog', 'analysis/lean4-token-catalog.json',")
    add("                   'category', r.tag_id, 'token_text', c.token_text,")
    add("                   'origin', c.origin)")
    add("FROM lean4_token_matches AS m")
    add("JOIN lean4_token_roles AS r USING (token_text)")
    add("JOIN lean4_tokens AS c USING (token_text);")
    add("")
    add(f"UPDATE meta SET value = '{CATALOG_VERSION}' WHERE key = 'catalog_version';")
    add("")

    args.output.write_text("\n".join(lines) + "\n")
    print(f"wrote {args.output} ({len(tokens)} catalog tokens, {sum(len(t['categories']) for t in tokens)} roles)")


if __name__ == "__main__":
    main()
