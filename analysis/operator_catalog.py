"""Operator catalog for the v2 schema.

The catalog is deliberately data-driven: each row is
(symbol, language, category, arity, fixity, precedence, associativity).
The generated SQL is analysis/migrate-v2/05-operators.sql.
"""

from pathlib import Path

CATEGORIES = [
    ("arithmetic", "算术"),
    ("comparison", "比较"),
    ("logical", "逻辑"),
    ("bitwise", "位运算"),
    ("assignment", "赋值"),
    ("increment", "自增自减"),
    ("member", "成员与作用域"),
    ("range", "范围与展开"),
    ("arrow", "箭头"),
    ("ternary", "三元条件"),
    ("nullish", "空值合并"),
    ("grouping", "分组"),
    ("separator", "分隔"),
    ("wildcard", "通配"),
    ("preprocessor", "预处理"),
    ("annotation", "注解"),
    ("pointer", "指针与解引用"),
    ("type", "类型查询与转换"),
    ("allocation", "分配与释放"),
    ("control", "控制表达式"),
    ("try", "错误传播"),
]

REFERENCES = {
    "c": "https://en.cppreference.com/w/c/language/operator_precedence",
    "cpp": "https://en.cppreference.com/w/cpp/language/operator_precedence",
    "rust": "https://doc.rust-lang.org/reference/expressions.html#operator-expressions",
    "typescript": "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Operators/Operator_precedence",
}


def rows(language, table):
    result = []
    for symbols, category, arity, fixity, precedence, associativity in table:
        for symbol in symbols:
            result.append((language, symbol, category, arity, fixity, precedence, associativity))
    return result


C_TABLE = [
    (["++", "--"], "increment", "unary", "postfix", 16, "left"),
    ([".", "->"], "member", "binary", "infix", 16, "left"),
    (["+", "-"], "arithmetic", "unary", "prefix", 15, "right"),
    (["!"], "logical", "unary", "prefix", 15, "right"),
    (["~"], "bitwise", "unary", "prefix", 15, "right"),
    (["*", "&"], "pointer", "unary", "prefix", 15, "right"),
    (["++", "--"], "increment", "unary", "prefix", 15, "right"),
    (["*", "/", "%"], "arithmetic", "binary", "infix", 14, "left"),
    (["+", "-"], "arithmetic", "binary", "infix", 13, "left"),
    (["<<", ">>"], "bitwise", "binary", "infix", 12, "left"),
    (["<", ">", "<=", ">="], "comparison", "binary", "infix", 11, "left"),
    (["==", "!="], "comparison", "binary", "infix", 10, "left"),
    (["&"], "bitwise", "binary", "infix", 9, "left"),
    (["^"], "bitwise", "binary", "infix", 8, "left"),
    (["|"], "bitwise", "binary", "infix", 7, "left"),
    (["&&"], "logical", "binary", "infix", 6, "left"),
    (["||"], "logical", "binary", "infix", 5, "left"),
    (["?", ":"], "ternary", "ternary", "infix", 4, "right"),
    (["=", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "<<=", ">>="], "assignment", "binary", "infix", 3, "right"),
    (["sizeof"], "type", "unary", "prefix", 15, "right"),
    (["(", ")", "[", "]", "{", "}"], "grouping", "variadic", "infix", 0, "none"),
    ([";", ",", ":"], "separator", "variadic", "infix", 0, "none"),
    (["#", "##"], "preprocessor", "variadic", "prefix", 0, "none"),
]

CPP_EXTRA = [
    (["::"], "member", "binary", "infix", 17, "left"),
    ([".*", "->*"], "member", "binary", "infix", 16, "left"),
    (["<=>"], "comparison", "binary", "infix", 10, "left"),
    (["and", "or"], "logical", "binary", "infix", 6, "left"),
    (["not"], "logical", "unary", "prefix", 15, "right"),
    (["sizeof"], "type", "unary", "prefix", 15, "right"),
    (["static_cast", "reinterpret_cast", "const_cast", "dynamic_cast"],
     "type", "unary", "prefix", 15, "right"),
    (["new", "delete"], "allocation", "unary", "prefix", 16, "right"),
]

RUST_TABLE = [
    (["::"], "member", "binary", "infix", 17, "left"),
    (["."], "member", "binary", "infix", 16, "left"),
    (["-"], "arithmetic", "unary", "prefix", 15, "right"),
    (["!"], "logical", "unary", "prefix", 15, "right"),
    (["*", "&"], "pointer", "unary", "prefix", 15, "right"),
    (["*", "/", "%"], "arithmetic", "binary", "infix", 13, "left"),
    (["+", "-"], "arithmetic", "binary", "infix", 12, "left"),
    (["<<", ">>"], "bitwise", "binary", "infix", 11, "left"),
    (["&"], "bitwise", "binary", "infix", 10, "left"),
    (["^"], "bitwise", "binary", "infix", 9, "left"),
    (["|"], "bitwise", "binary", "infix", 8, "left"),
    (["==", "!=", "<", ">", "<=", ">="], "comparison", "binary", "infix", 7, "none"),
    (["&&"], "logical", "binary", "infix", 6, "left"),
    (["||"], "logical", "binary", "infix", 5, "left"),
    (["..", "..."], "range", "binary", "infix", 4, "none"),
    (["=", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "<<=", ">>="], "assignment", "binary", "infix", 3, "right"),
    (["=>", "->"], "arrow", "binary", "infix", 0, "none"),
    (["_"], "wildcard", "variadic", "prefix", 0, "none"),
    (["as"], "type", "binary", "infix", 14, "none"),
    (["?"], "try", "unary", "postfix", 16, "left"),
    (["await"], "control", "unary", "postfix", 16, "left"),
    (["yield"], "control", "unary", "prefix", 2, "right"),
    (["#"], "preprocessor", "variadic", "prefix", 0, "none"),
    (["(", ")", "[", "]", "{", "}"], "grouping", "variadic", "infix", 0, "none"),
    ([";", ",", ":"], "separator", "variadic", "infix", 0, "none"),
]

TS_TABLE = [
    ([".", "?."], "member", "binary", "infix", 18, "left"),
    (["++", "--"], "increment", "unary", "postfix", 17, "left"),
    (["++", "--"], "increment", "unary", "prefix", 16, "right"),
    (["!"], "logical", "unary", "prefix", 16, "right"),
    (["~"], "bitwise", "unary", "prefix", 16, "right"),
    (["+", "-"], "arithmetic", "unary", "prefix", 16, "right"),
    (["**"], "arithmetic", "binary", "infix", 15, "right"),
    (["*", "/", "%"], "arithmetic", "binary", "infix", 14, "left"),
    (["+", "-"], "arithmetic", "binary", "infix", 13, "left"),
    (["<<", ">>", ">>>"], "bitwise", "binary", "infix", 12, "left"),
    (["<", ">", "<=", ">=", "in", "instanceof"], "comparison", "binary", "infix", 11, "left"),
    (["==", "!=", "===", "!=="], "comparison", "binary", "infix", 10, "left"),
    (["&"], "bitwise", "binary", "infix", 9, "left"),
    (["^"], "bitwise", "binary", "infix", 8, "left"),
    (["|"], "bitwise", "binary", "infix", 7, "left"),
    (["&&"], "logical", "binary", "infix", 6, "left"),
    (["||"], "logical", "binary", "infix", 5, "left"),
    (["??"], "nullish", "binary", "infix", 4, "left"),
    (["?", ":"], "ternary", "ternary", "infix", 3, "right"),
    (["=", "+=", "-=", "*=", "/=", "%=", "**=", "&=", "|=", "^=", "<<=", ">>=", ">>>=", "&&=", "||=", "??="], "assignment", "binary", "infix", 2, "right"),
    (["=>"], "arrow", "binary", "infix", 0, "none"),
    (["..."], "range", "variadic", "prefix", 0, "none"),
    (["typeof"], "type", "unary", "prefix", 16, "right"),
    (["void"], "control", "unary", "prefix", 16, "right"),
    (["delete"], "allocation", "unary", "prefix", 16, "right"),
    (["new"], "allocation", "unary", "prefix", 17, "right"),
    (["await"], "control", "unary", "prefix", 16, "right"),
    (["yield"], "control", "unary", "prefix", 2, "right"),
    (["as"], "type", "binary", "infix", 11, "none"),
    (["@"], "annotation", "unary", "prefix", 0, "right"),
    (["#"], "preprocessor", "variadic", "prefix", 0, "none"),
    (["(", ")", "[", "]", "{", "}"], "grouping", "variadic", "infix", 0, "none"),
    ([";", ",", ":"], "separator", "variadic", "infix", 0, "none"),
]


def build_specs():
    specs = []
    specs += rows("c", C_TABLE)
    specs += rows("cpp", C_TABLE)
    specs += rows("cpp", CPP_EXTRA)
    specs += rows("rust", RUST_TABLE)
    specs += rows("typescript", TS_TABLE)
    # De-duplicate exact keys; the proof requires uniqueness on
    # (symbol, language, category, arity, fixity).
    seen = set()
    unique = []
    for spec in specs:
        key = (spec[0], spec[1], spec[2], spec[3], spec[4])
        if key not in seen:
            seen.add(key)
            unique.append(spec)
    return unique


def sql_quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def to_sql() -> str:
    specs = build_specs()
    lines = ["-- Operator dimension, category tags, specs, token tags, and evidence."]
    lines.append("INSERT INTO dimensions VALUES ('operator', '操作符', '编程语言操作符及其元数据', 3);")
    lines.append("INSERT INTO tags VALUES "
                 "('operator', '操作符', 'operator', NULL, false, 'contextual', 'code', "
                 "'编程语言操作符的筛选分组', 1, 3);")
    for category, label in CATEGORIES:
        lines.append(
            "INSERT INTO tags VALUES "
            f"('operator.{category}', {sql_quote(label)}, 'operator', 'operator', true, "
            f"'contextual', 'code', {sql_quote('操作符类别：' + label)}, 1, 3);"
        )
    lines.append("INSERT INTO operator_specs VALUES")
    values = []
    for language, symbol, category, arity, fixity, precedence, associativity in specs:
        values.append(
            f"({sql_quote(symbol)}, {sql_quote('programming.' + language)}, "
            f"{sql_quote('operator.' + category)}, {sql_quote(arity)}, {sql_quote(fixity)}, "
            f"{precedence}, {sql_quote(associativity)})"
        )
    lines.append(",\n".join(values) + ";")
    lines.append("""
INSERT OR IGNORE INTO token_tags (token_id, tag_id)
SELECT DISTINCT t.token_id, s.category_tag_id
FROM tokens AS t
JOIN operator_specs AS s ON s.symbol = regexp_replace(t.token_text, '^\\s+', '')
WHERE t.token_text IS NOT NULL;

INSERT OR IGNORE INTO tag_evidence
    (token_id, tag_id, source_id, source, locator, method, scope, details)
SELECT DISTINCT t.token_id, s.category_tag_id,
       'operator_reference:' || s.language_tag_id,
       CASE s.language_tag_id
           WHEN 'programming.c' THEN 'https://en.cppreference.com/w/c/language/operator_precedence'
           WHEN 'programming.cpp' THEN 'https://en.cppreference.com/w/cpp/language/operator_precedence'
           WHEN 'programming.rust' THEN 'https://doc.rust-lang.org/reference/expressions.html#operator-expressions'
           WHEN 'programming.typescript' THEN 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Operators/Operator_precedence'
       END,
       s.symbol, 'operator_reference', 'code',
       json_object('category', s.category_tag_id, 'symbol', s.symbol,
                   'arity', s.arity, 'fixity', s.fixity,
                   'precedence', s.precedence, 'associativity', s.associativity)
FROM tokens AS t
JOIN operator_specs AS s ON s.symbol = regexp_replace(t.token_text, '^\\s+', '')
WHERE t.token_text IS NOT NULL;

UPDATE meta SET value = '3' WHERE key = 'catalog_version';
""")
    return "\n".join(lines)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", type=Path, help="write SQL to this path")
    args = parser.parse_args()
    sql = to_sql()
    if args.write:
        args.write.write_text(sql + "\n")
        print(f"wrote {args.write} ({len(build_specs())} specs)")
    else:
        print(sql)
