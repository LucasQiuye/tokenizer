"""Verify the v2 DuckDB catalog and classification invariants.

Schema checks mirror analysis/schema-v2.sql. Data checks cover referential
integrity, requirements, exclusions, evidence completeness, and coverage.

Usage:
    python3 analysis/check_schema.py --database analysis/token-tags.duckdb
    python3 analysis/check_schema.py --database analysis/token-tags.duckdb --schema-only
"""

import argparse
import re
from dataclasses import dataclass
from pathlib import Path

import duckdb


ANALYSIS = Path(__file__).resolve().parent
DEFAULT_DATABASE = ANALYSIS / "token-tags.duckdb"

SCHEMA = {
    "meta": {
        "columns": [("key", "VARCHAR", False), ("value", "VARCHAR", False)],
        "primary_key": ["key"],
        "unique": [],
    },
    "dimensions": {
        "columns": [
            ("dimension_id", "VARCHAR", False),
            ("label_zh", "VARCHAR", False),
            ("description", "VARCHAR", False),
            ("catalog_version", "INTEGER", False),
        ],
        "primary_key": ["dimension_id"],
        "unique": [],
    },
    "tags": {
        "columns": [
            ("tag_id", "VARCHAR", False),
            ("label_zh", "VARCHAR", False),
            ("dimension_id", "VARCHAR", False),
            ("parent_tag_id", "VARCHAR", True),
            ("assignable", "BOOLEAN", False),
            ("evidence_class", "VARCHAR", False),
            ("scope", "VARCHAR", False),
            ("definition", "VARCHAR", False),
            ("definition_version", "INTEGER", False),
            ("catalog_version", "INTEGER", False),
        ],
        "primary_key": ["tag_id"],
        "unique": [],
    },
    "operator_specs": {
        "columns": [
            ("symbol", "VARCHAR", False),
            ("language_tag_id", "VARCHAR", False),
            ("category_tag_id", "VARCHAR", False),
            ("arity", "VARCHAR", False),
            ("fixity", "VARCHAR", False),
            ("precedence", "INTEGER", False),
            ("associativity", "VARCHAR", False),
        ],
        "primary_key": ["symbol", "language_tag_id", "category_tag_id", "arity", "fixity"],
        "unique": [],
    },
    "tokens": {
        "columns": [
            ("token_id", "INTEGER", False),
            ("source_rank", "INTEGER", True),
            ("source_revision", "VARCHAR", False),
            ("token_bytes", "BLOB", True),
            ("token_text", "VARCHAR", True),
            ("character_classes", "VARCHAR[]", False),
        ],
        "primary_key": ["token_id"],
        "unique": [["source_rank"]],
    },
    "compound_suffixes": {
        "columns": [
            ("suffix_token_id", "INTEGER", False),
            ("kind", "VARCHAR", False),
            ("level", "VARCHAR", True),
        ],
        "primary_key": ["suffix_token_id"],
        "unique": [],
    },
    "token_compounds": {
        "columns": [
            ("token_id", "INTEGER", False),
            ("part_token_id", "INTEGER", False),
            ("role", "VARCHAR", False),
        ],
        "primary_key": ["token_id", "part_token_id", "role"],
        "unique": [],
    },
    "token_tags": {
        "columns": [
            ("token_id", "INTEGER", False),
            ("tag_id", "VARCHAR", False),
        ],
        "primary_key": ["token_id", "tag_id"],
        "unique": [],
    },
    "lean4_tokens": {
        "columns": [
            ("token_text", "VARCHAR", False),
            ("origin", "VARCHAR", False),
            ("source_id", "VARCHAR", False),
            ("source", "VARCHAR", False),
            ("locator", "VARCHAR", False),
            ("details", "JSON", False),
        ],
        "primary_key": ["token_text"],
        "unique": [],
    },
    "lean4_token_roles": {
        "columns": [
            ("token_text", "VARCHAR", False),
            ("tag_id", "VARCHAR", False),
        ],
        "primary_key": ["token_text", "tag_id"],
        "unique": [],
    },
    "lean4_token_matches": {
        "columns": [
            ("token_text", "VARCHAR", False),
            ("token_id", "INTEGER", False),
            ("match_kind", "VARCHAR", False),
        ],
        "primary_key": ["token_text", "token_id"],
        "unique": [],
    },
    "english_lowercase_tokens": {
        "columns": [
            ("token_text", "VARCHAR", False),
            ("origin", "VARCHAR", False),
            ("source_id", "VARCHAR", False),
            ("source", "VARCHAR", False),
            ("locator", "VARCHAR", False),
            ("details", "JSON", False),
        ],
        "primary_key": ["token_text"],
        "unique": [],
    },
    "common_alpha_tokens": {
        "columns": [
            ("token_text", "VARCHAR", False),
            ("origin", "VARCHAR", False),
            ("source_id", "VARCHAR", False),
            ("source", "VARCHAR", False),
            ("locator", "VARCHAR", False),
            ("details", "JSON", False),
        ],
        "primary_key": ["token_text"],
        "unique": [],
    },
    "domain_lexicon_tokens": {
        "columns": [
            ("token_text", "VARCHAR", False),
            ("domain", "VARCHAR", False),
            ("origin", "VARCHAR", False),
            ("source_id", "VARCHAR", False),
            ("source", "VARCHAR", False),
            ("locator", "VARCHAR", False),
            ("details", "JSON", False),
        ],
        "primary_key": ["token_text"],
        "unique": [],
    },
    "trim_tokens": {
        "columns": [
            ("trim_id", "INTEGER", False),
            ("token_text", "VARCHAR", False),
            ("source_rank", "INTEGER", False),
            ("canonical_token_id", "INTEGER", False),
            ("canonical_kind", "VARCHAR", False),
            ("variant_count", "INTEGER", False),
        ],
        "primary_key": ["trim_id"],
        "unique": [["token_text"]],
    },
    "trim_token_variants": {
        "columns": [
            ("trim_id", "INTEGER", False),
            ("token_id", "INTEGER", False),
            ("match_kind", "VARCHAR", False),
        ],
        "primary_key": ["trim_id", "token_id"],
        "unique": [],
    },
    "tag_evidence": {
        "columns": [
            ("token_id", "INTEGER", False),
            ("tag_id", "VARCHAR", False),
            ("source_id", "VARCHAR", False),
            ("source", "VARCHAR", False),
            ("locator", "VARCHAR", False),
            ("method", "VARCHAR", False),
            ("scope", "VARCHAR", False),
            ("details", "JSON", False),
        ],
        "primary_key": ["token_id", "tag_id", "source_id"],
        "unique": [],
    },
    "token_reviews": {
        "columns": [
            ("token_id", "INTEGER", False),
            ("scope", "VARCHAR", False),
            ("status", "VARCHAR", False),
            ("reason", "VARCHAR", True),
        ],
        "primary_key": ["token_id", "scope"],
        "unique": [],
    },
    "tag_requirements": {
        "columns": [
            ("tag_id", "VARCHAR", False),
            ("group_no", "INTEGER", False),
            ("required_tag_id", "VARCHAR", False),
        ],
        "primary_key": ["tag_id", "group_no", "required_tag_id"],
        "unique": [],
    },
    "tag_exclusion_groups": {
        "columns": [("group_id", "VARCHAR", False), ("label_zh", "VARCHAR", False)],
        "primary_key": ["group_id"],
        "unique": [],
    },
    "tag_exclusion_members": {
        "columns": [("group_id", "VARCHAR", False), ("tag_id", "VARCHAR", False)],
        "primary_key": ["group_id", "tag_id"],
        "unique": [],
    },
}

FOREIGN_KEYS = {
    ("tags", ("dimension_id",), "dimensions", ("dimension_id",)),
    ("tags", ("parent_tag_id",), "tags", ("tag_id",)),
    ("token_tags", ("token_id",), "tokens", ("token_id",)),
    ("token_tags", ("tag_id",), "tags", ("tag_id",)),
    ("lean4_token_roles", ("token_text",), "lean4_tokens", ("token_text",)),
    ("lean4_token_roles", ("tag_id",), "tags", ("tag_id",)),
    ("lean4_token_matches", ("token_text",), "lean4_tokens", ("token_text",)),
    ("lean4_token_matches", ("token_id",), "tokens", ("token_id",)),
    ("trim_tokens", ("canonical_token_id",), "tokens", ("token_id",)),
    ("trim_token_variants", ("trim_id",), "trim_tokens", ("trim_id",)),
    ("trim_token_variants", ("token_id",), "tokens", ("token_id",)),
    ("tag_evidence", ("token_id", "tag_id"), "token_tags", ("token_id", "tag_id")),
    ("compound_suffixes", ("suffix_token_id",), "tokens", ("token_id",)),
    ("token_compounds", ("token_id",), "tokens", ("token_id",)),
    ("token_compounds", ("part_token_id",), "tokens", ("token_id",)),
    ("operator_specs", ("language_tag_id",), "tags", ("tag_id",)),
    ("operator_specs", ("category_tag_id",), "tags", ("tag_id",)),
    ("token_reviews", ("token_id",), "tokens", ("token_id",)),
    ("tag_requirements", ("tag_id",), "tags", ("tag_id",)),
    ("tag_requirements", ("required_tag_id",), "tags", ("tag_id",)),
    ("tag_exclusion_members", ("group_id",), "tag_exclusion_groups", ("group_id",)),
    ("tag_exclusion_members", ("tag_id",), "tags", ("tag_id",)),
}

VIEWS = {
    "tag_coverage": [
        "tag_id", "label_zh", "dimension_id", "parent_tag_id", "assignable",
        "evidence_class", "scope", "definition", "definition_version",
        "catalog_version", "direct_tokens", "expanded_tokens",
    ],
    "token_dimension_assessment": [
        "token_id", "source_rank", "dimension_id", "tag_count", "status",
    ],
    "tag_quality": ["tag_id", "evidence_class", "links", "missing_evidence"],
    "token_operator_specs": [
        "token_id", "symbol", "language_tag_id", "category_tag_id",
        "arity", "fixity", "precedence", "associativity",
    ],
    "token_variants": ["variant_token_id", "canonical_token_id", "position"],
    "semantic_coverage": ["eligible_tokens", "covered_tokens", "links", "coverage_rate"],
    "trim_token_tags": ["trim_id", "tag_id"],
}

DATA_CHECKS = [
    ("integrity", "tokens.token_id unique", "select count(*) from (select token_id from tokens group by 1 having count(*) > 1)"),
    ("integrity", "tokens.source_rank unique (non-null)", "select count(*) from (select source_rank from tokens where source_rank is not null group by 1 having count(*) > 1)"),
    ("integrity", "tags.tag_id unique", "select count(*) from (select tag_id from tags group by 1 having count(*) > 1)"),
    ("integrity", "token_tags primary key unique", "select count(*) from (select token_id, tag_id from token_tags group by 1, 2 having count(*) > 1)"),
    ("integrity", "tag_evidence primary key unique", "select count(*) from (select token_id, tag_id, source_id from tag_evidence group by 1, 2, 3 having count(*) > 1)"),
    ("integrity", "token_tags.token_id resolves", "select count(*) from token_tags tt left join tokens t using (token_id) where t.token_id is null"),
    ("integrity", "token_tags.tag_id resolves", "select count(*) from token_tags tt left join tags t using (tag_id) where t.tag_id is null"),
    ("integrity", "tag_evidence resolves", "select count(*) from tag_evidence e left join token_tags tt using (token_id, tag_id) where tt.token_id is null"),
    ("integrity", "parent_tag_id resolves", "select count(*) from tags c left join tags p on p.tag_id = c.parent_tag_id where c.parent_tag_id is not null and p.tag_id is null"),
    ("integrity", "parent dimension matches", "select count(*) from tags c join tags p on p.tag_id = c.parent_tag_id where c.dimension_id <> p.dimension_id"),
    ("integrity", "parent graph acyclic", """
        with recursive chain(tag_id, path, cyc) as (
            select tag_id, [tag_id], false from tags
            union all
            select t.tag_id, list_append(c.path, t.tag_id), list_contains(c.path, t.tag_id)
            from chain c join tags t on t.parent_tag_id = c.tag_id
            where not c.cyc
        )
        select count(*) from chain where cyc
    """),
    ("integrity", "only assignable tags used", "select count(*) from token_tags tt join tags t using (tag_id) where not t.assignable"),
    ("integrity", "no undefined tags", "select count(*) from token_tags tt left join tags t using (tag_id) where t.tag_id is null"),
    ("integrity", "base tag exactly one per token", """
        select count(*) from (
            select t.token_id
            from tokens t
            left join token_tags tt on tt.token_id = t.token_id and starts_with(tt.tag_id, 'base.')
            group by t.token_id having count(tt.tag_id) <> 1
        )
    """),
    ("semantic", "derived tags have no evidence", """
        select count(*) from tag_evidence e join tags t using (tag_id)
        where t.evidence_class = 'derived'
    """),
    ("semantic", "non-derived tags have evidence", """
        select count(*) from token_tags tt join tags t using (tag_id)
        where t.evidence_class <> 'derived'
          and not exists (
              select 1 from tag_evidence e
              where e.token_id = tt.token_id and e.tag_id = tt.tag_id
          )
    """),
    ("semantic", "requirements satisfied", """
        with bad as (
            select tr.tag_id, tr.group_no, tt.token_id
            from tag_requirements tr join token_tags tt on tt.tag_id = tr.tag_id
            group by 1, 2, 3
            having not exists (
                select 1 from tag_requirements tr2
                join token_tags x on x.token_id = tt.token_id and x.tag_id = tr2.required_tag_id
                where tr2.tag_id = tr.tag_id and tr2.group_no = tr.group_no
            )
        )
        select count(*) from bad
    """),
    ("semantic", "exclusion groups satisfied", """
        select count(*) from (
            select tt.token_id, m.group_id, count(*) as n
            from token_tags tt join tag_exclusion_members m using (tag_id)
            group by 1, 2 having n > 1
        )
    """),
    ("semantic", "pos has language", """
        with t as (select token_id, list(tag_id) tags from token_tags group by 1)
        select count(*) from t
        where list_has_any(tags, ['pos.noun', 'pos.verb', 'pos.adjective', 'pos.adverb',
                                  'pos.pronoun', 'pos.particle', 'pos.interjection'])
          and not list_has_any(tags, ['language.en', 'language.ja', 'language.zh', 'language.ko',
                                      'language.zh.hans', 'language.zh.hant', 'language.zh.shared',
                                      'language.zh.undetermined'])
    """),
    ("semantic", "lean4 catalog token has roles", """
        select count(*) from lean4_tokens c
        where not exists (
            select 1 from lean4_token_roles r where r.token_text = c.token_text
        )
    """),
    ("semantic", "lean4 qwen4 origin has match", """
        select count(*) from lean4_tokens c
        where c.origin = 'qwen4'
          and not exists (
              select 1 from lean4_token_matches m where m.token_text = c.token_text
          )
    """),
    ("semantic", "lean4 supplemental origin has no match", """
        select count(*) from lean4_tokens c
        where c.origin = 'supplemental'
          and exists (
              select 1 from lean4_token_matches m where m.token_text = c.token_text
          )
    """),
    ("semantic", "lean4 match text normalized", """
        select count(*) from lean4_token_matches m join tokens t using (token_id)
        where regexp_replace(regexp_replace(t.token_text, '^\\s+', ''), '\\s+$', '') <> m.token_text
    """),
    ("semantic", "lean4 tags require programming.lean", """
        select count(*) from token_tags tt
        where starts_with(tt.tag_id, 'lean4.')
          and not exists (
              select 1 from token_tags p
              where p.token_id = tt.token_id and p.tag_id = 'programming.lean'
          )
    """),
    ("semantic", "lean4 tags have catalog match", """
        select count(*) from token_tags tt
        where starts_with(tt.tag_id, 'lean4.')
          and not exists (
              select 1 from lean4_token_matches m
              join lean4_token_roles r
                on r.token_text = m.token_text and r.tag_id = tt.tag_id
              where m.token_id = tt.token_id
          )
    """),
    ("semantic", "lean4 matches have tags", """
        select count(*) from lean4_token_matches m
        join lean4_token_roles r using (token_text)
        where not exists (
            select 1 from token_tags tt
            where tt.token_id = m.token_id and tt.tag_id = r.tag_id
        )
    """),
    ("semantic", "lean4 root nonassignable", """
        select count(*) from tags where tag_id = 'lean4' and assignable
    """),
    ("semantic", "lean4 tags in lean4 dimension", """
        select count(*) from tags
        where (tag_id = 'lean4' or starts_with(tag_id, 'lean4.'))
          and dimension_id <> 'lean4'
    """),
    ("semantic", "lean4 child parent", """
        select count(*) from tags
        where starts_with(tag_id, 'lean4.') and parent_tag_id <> 'lean4'
    """),
    ("semantic", "trim normalization idempotent", """
        select count(*) from tokens
        where token_text is not null
          and regexp_replace(regexp_replace(regexp_replace(regexp_replace(token_text, '^\\s+', ''), '\\s+$', ''), '^\\s+', ''), '\\s+$', '')
              <> regexp_replace(regexp_replace(token_text, '^\\s+', ''), '\\s+$', '')
    """),
    ("semantic", "trim covers all text tokens", """
        select count(*) from tokens t
        where t.token_text is not null
          and t.source_rank is not null
          and not exists (select 1 from trim_token_variants v where v.token_id = t.token_id)
    """),
    ("semantic", "trim canonical is variant", """
        select count(*) from trim_tokens c
        where not exists (
            select 1 from trim_token_variants v
            where v.trim_id = c.trim_id and v.token_id = c.canonical_token_id
        )
    """),
    ("semantic", "trim canonical exact preferred", """
        select count(*) from trim_tokens c
        where c.canonical_kind = 'surface'
          and exists (
              select 1 from trim_token_variants v join tokens t USING (token_id)
              where v.trim_id = c.trim_id and t.token_text = c.token_text
          )
    """),
    ("semantic", "trim canonical kind matches text", """
        select count(*) from trim_tokens c join tokens t ON t.token_id = c.canonical_token_id
        where (c.canonical_kind = 'exact' and t.token_text <> c.token_text)
           or (c.canonical_kind = 'surface' and t.token_text = c.token_text)
    """),
    ("semantic", "trim source rank is minimum", """
        select count(*) from trim_tokens c
        join trim_token_variants v USING (trim_id)
        join tokens t USING (token_id)
        where c.source_rank > t.source_rank
    """),
    ("semantic", "trim variant count matches", """
        select count(*) from trim_tokens c
        where c.variant_count <> (
            select count(*) from trim_token_variants v where v.trim_id = c.trim_id
        )
    """),
    ("semantic", "trim variant text normalized", """
        select count(*) from trim_tokens c
        join trim_token_variants v USING (trim_id)
        join tokens t USING (token_id)
        where t.token_text is null
           or (case when regexp_replace(regexp_replace(t.token_text, '^\\s+', ''), '\\s+$', '') = ''
                    then t.token_text
                    else regexp_replace(regexp_replace(t.token_text, '^\\s+', ''), '\\s+$', '')
               end) <> c.token_text
    """),
    ("semantic", "trim tags are semantic", """
        select count(*) from trim_token_tags x join tags t USING (tag_id)
        where t.evidence_class = 'derived'
    """),
    ("semantic", "evidence source and locator not null", "select count(*) from tag_evidence where source is null or locator is null"),
    ("semantic", "evidence scope matches tag", """
        select count(*) from tag_evidence e join tags t using (tag_id)
        where e.scope <> t.scope
    """),
    ("semantic", "keyword tags have generic keyword", """
        select count(*) from tag_evidence e
        where e.method = 'keyword'
          and e.tag_id like 'programming.%'
          and e.tag_id <> 'programming.keyword'
          and not exists (
              select 1 from token_tags g
              where g.token_id = e.token_id and g.tag_id = 'programming.keyword'
          )
    """),
    ("semantic", "semantic coverage range", """
        select count(*) from semantic_coverage
        where eligible_tokens <= 0
           or covered_tokens > eligible_tokens
           or coverage_rate < 0 or coverage_rate > 1
    """),
    ("semantic", "meta version keys", """
        select count(*) from (values ('schema_version'), ('catalog_version'))
            as expected(key)
        where not exists (select 1 from meta where meta.key = expected.key)
    """),
    ("semantic", "operator language dimensions", """
        select count(*) from operator_specs s join tags t on t.tag_id = s.language_tag_id
        where t.dimension_id <> 'programming'
    """),
    ("semantic", "operator category dimensions", """
        select count(*) from operator_specs s join tags t on t.tag_id = s.category_tag_id
        where t.dimension_id <> 'operator'
    """),
    ("semantic", "operator arity/fixity compatible", """
        select count(*) from operator_specs
        where not (
            (arity = 'unary' and fixity in ('prefix', 'postfix'))
            or (arity = 'binary' and fixity = 'infix')
            or (arity = 'ternary' and fixity = 'infix')
            or arity = 'variadic'
        )
    """),
    ("semantic", "operator token tags have specs", """
        select count(*) from token_tags tt
        where starts_with(tt.tag_id, 'operator.')
          and not exists (
              select 1 from tokens t join operator_specs s
                on s.category_tag_id = tt.tag_id
               and s.symbol = regexp_replace(t.token_text, '^\\s+', '')
              where t.token_id = tt.token_id
          )
    """),
    ("semantic", "operator token tags have evidence", """
        select count(*) from token_tags tt
        where starts_with(tt.tag_id, 'operator.')
          and not exists (
              select 1 from tag_evidence e
              where e.token_id = tt.token_id and e.tag_id = tt.tag_id
          )
    """),
    ("semantic", "operator category tags are in operator dimension", """
        select count(*) from tags
        where starts_with(tag_id, 'operator.') and dimension_id <> 'operator'
    """),
    ("semantic", "ascii tags match character classes", """
        with expected(tag_id, pattern) as (values
            ('ascii.control', '[[:cntrl:]]'),
            ('ascii.space', ' '),
            ('ascii.punctuation', '[[:punct:]]'),
            ('ascii.digit', '[[:digit:]]'),
            ('ascii.uppercase', '[[:upper:]]'),
            ('ascii.lowercase', '[[:lower:]]'),
            ('ascii.whitespace', '[[:space:]]'),
            ('ascii.printable', '[[:print:]]'),
            ('ascii.letter', '[[:alpha:]]'),
            ('ascii.alphanumeric', '[[:alnum:]]'),
            ('ascii.hex_digit', '[[:xdigit:]]')
        )
        select count(*) from token_tags tt
        join expected e using (tag_id)
        join tokens t using (token_id)
        where t.token_text is null
           or length(t.token_text) <> 1
           or unicode(t.token_text) >= 128
           or not regexp_matches(t.token_text, e.pattern)
    """),
    ("semantic", "ascii tags are known", """
        select count(*) from token_tags
        where starts_with(tag_id, 'ascii.')
          and tag_id not in ('ascii.control', 'ascii.space', 'ascii.punctuation',
                             'ascii.digit', 'ascii.uppercase', 'ascii.lowercase',
                             'ascii.whitespace', 'ascii.printable', 'ascii.letter',
                             'ascii.alphanumeric', 'ascii.hex_digit')
    """),
    ("semantic", "leading_space tags have leading whitespace", """
        select count(*) from token_tags tt join tokens t using (token_id)
        where tt.tag_id = 'form.leading_space'
          and (t.token_text is null
               or not regexp_matches(t.token_text, '^\\s')
               or regexp_replace(t.token_text, '^\\s+', '') = '')
    """),
    ("semantic", "trailing_space tags have trailing whitespace", """
        select count(*) from token_tags tt join tokens t using (token_id)
        where tt.tag_id = 'form.trailing_space'
          and (t.token_text is null
               or not regexp_matches(t.token_text, '\\s$')
               or regexp_replace(t.token_text, '\\s+$', '') = '')
    """),
    ("semantic", "whitespace form tags are not in form exclusion group", """
        select count(*) from tag_exclusion_members
        where group_id = 'form'
          and tag_id in ('form.leading_space', 'form.trailing_space')
    """),
    ("semantic", "variants have canonical semantic tags", """
        select count(*) from token_variants v
        join token_tags ct on ct.token_id = v.canonical_token_id
        join tags t on t.tag_id = ct.tag_id
        where t.evidence_class <> 'derived'
          and not exists (
              select 1 from token_tags vt
              where vt.token_id = v.variant_token_id and vt.tag_id = ct.tag_id)
    """),
    ("semantic", "variants have no extra semantic tags", """
        select count(*) from token_variants v
        join token_tags vt on vt.token_id = v.variant_token_id
        join tags t on t.tag_id = vt.tag_id
        where t.evidence_class <> 'derived'
          and not exists (
              select 1 from token_tags ct
              where ct.token_id = v.canonical_token_id and ct.tag_id = vt.tag_id)
    """),
    ("semantic", "compound suffix kind and level", """
        select count(*) from compound_suffixes
        where (kind in ('place.province', 'place.city', 'place.county', 'place.town',
                        'place.village') and level is null)
           or (kind in ('place.street', 'org.university', 'org.school', 'org.company',
                        'org.hospital', 'org.government', 'org.research') and level is not null)
           or kind not in ('place.province', 'place.city', 'place.county', 'place.town',
                           'place.village', 'place.street',
                           'org.university', 'org.school', 'org.company', 'org.hospital',
                           'org.government', 'org.research')
    """),
    ("semantic", "token compound parts resolve", """
        select count(*) from token_compounds c
        left join tokens f on f.token_id = c.token_id
        left join tokens p on p.token_id = c.part_token_id
        where f.token_id is null or p.token_id is null
    """),
    ("semantic", "token compound decomposition", """
        with parts as (
            select token_id,
                   max(case when role = 'prefix' then part_token_id end) as prefix_id,
                   max(case when role = 'suffix' then part_token_id end) as suffix_id
            from token_compounds group by 1
        )
        select count(*) from parts
        join tokens f on f.token_id = parts.token_id
        join tokens p on p.token_id = parts.prefix_id
        join tokens s on s.token_id = parts.suffix_id
        where regexp_replace(regexp_replace(f.token_text, '^\\s+', ''), '\\s+$', '')
            <> regexp_replace(regexp_replace(p.token_text, '^\\s+', ''), '\\s+$', '')
               || regexp_replace(regexp_replace(s.token_text, '^\\s+', ''), '\\s+$', '')
    """),
    ("semantic", "suffix classifier tags in suffix table", """
        select count(*) from token_tags tt
        where starts_with(tt.tag_id, 'formation.suffix.')
          and not exists (
              select 1 from compound_suffixes cs where cs.suffix_token_id = tt.token_id)
    """),
    ("semantic", "phrase tags have prefix parts", """
        select count(*) from token_tags tt
        where starts_with(tt.tag_id, 'formation.phrase.')
          and not exists (
              select 1 from token_compounds c
              where c.token_id = tt.token_id and c.role = 'prefix')
    """),
    ("semantic", "punctuation cjk only on punctuation base", """
        select count(*) from token_tags p
        where p.tag_id = 'punctuation.cjk'
          and not exists (
              select 1 from token_tags b
              where b.token_id = p.token_id and b.tag_id = 'base.punctuation')
    """),
    ("semantic", "punctuation cjk characters in fixed set", """
        with chars(ch) as (values ('。'), ('，'), ('、'), ('；'), ('：'), ('！'), ('？'),
            ('“'), ('”'), ('‘'), ('’'), ('（'), ('）'), ('【'), ('】'), ('《'), ('》'),
            ('〈'), ('〉'), ('…'), ('—'), ('·'), ('「'), ('」'), ('『'), ('』'), ('〔'),
            ('〕'), ('［'), ('］'), ('％'), ('＆'), ('＊'), ('－'), ('／'), ('＠'), ('＿'),
            ('｡'), ('｢'), ('｣'), ('､'))
        select count(*) from token_tags p join tokens t using (token_id)
        where p.tag_id = 'punctuation.cjk'
          and (t.token_text is null or length(t.token_text) = 0
               or not list_has_all((select list(ch) from chars), string_split(t.token_text, '')))
    """),
    ("semantic", "english has complete word", """
        select count(*) from token_tags e
        where e.tag_id = 'language.en'
          and not exists (
              select 1 from token_tags c
              where c.token_id = e.token_id and c.tag_id = 'form.complete_word')
    """),
    ("semantic", "english word implies language", """
        select count(*) from token_tags w
        where w.tag_id = 'language.en.word'
          and not exists (
              select 1 from token_tags l
              where l.token_id = w.token_id and l.tag_id = 'language.en')
    """),
    ("semantic", "english word implies complete word", """
        select count(*) from token_tags w
        where w.tag_id = 'language.en.word'
          and not exists (
              select 1 from token_tags c
              where c.token_id = w.token_id and c.tag_id = 'form.complete_word')
    """),
    ("semantic", "english word is not fragment", """
        select count(*) from token_tags w
        where w.tag_id = 'language.en.word'
          and exists (
              select 1 from token_tags f
              where f.token_id = w.token_id and f.tag_id = 'form.word_fragment')
    """),
    ("semantic", "phrase tags are not entity or compound", """
        select count(*) from token_tags tt
        where starts_with(tt.tag_id, 'formation.phrase.')
          and (exists (select 1 from token_tags x where x.token_id = tt.token_id and x.tag_id like 'entity.%%')
               or exists (select 1 from token_tags x where x.token_id = tt.token_id
                          and x.tag_id in ('formation.compound', 'formation.compound.noun')))
    """),
]

ALLOWED_EVIDENCE_CLASSES = {"derived", "lexical", "contextual"}
ALLOWED_SCOPES = {"universal", "en", "zh", "ja", "ko", "code", "json"}
ALLOWED_REVIEW_STATUSES = {"tagged", "excluded", "needs_review"}
ALLOWED_ORIGINS = {"qwen4", "supplemental"}
ALLOWED_MATCH_KINDS = {"exact", "leading_space", "trailing_space", "both"}
ALLOWED_CANONICAL_KINDS = {"exact", "surface"}


@dataclass
class Result:
    category: str
    name: str
    ok: bool
    detail: str = ""


def normalize_type(value: str) -> str:
    value = value.lower().replace('"', "")
    value = re.sub(r"\\s+", " ", value)
    value = re.sub(r"\\s*,\\s*", ",", value)
    return value.strip()


def schema_results(con: duckdb.DuckDBPyConnection) -> list[Result]:
    results: list[Result] = []
    catalog = con.execute("""
        select table_name, column_name, data_type, is_nullable
        from information_schema.columns
        where table_schema = 'main'
        order by table_name, ordinal_position
    """).fetchall()
    columns: dict[str, list[tuple[str, str, bool]]] = {}
    for table, column, data_type, nullable in catalog:
        columns.setdefault(table, []).append((column, data_type, nullable == "YES"))

    for table_name, spec in SCHEMA.items():
        actual = columns.get(table_name)
        if actual is None:
            results.append(Result("catalog", f"{table_name} exists", False, "missing table"))
            continue
        expected_names = [name for name, *_ in spec["columns"]]
        actual_names = [row[0] for row in actual]
        results.append(Result(
            "catalog", f"{table_name} columns",
            actual_names == expected_names,
            "" if actual_names == expected_names else f"expected {expected_names}, got {actual_names}",
        ))
        for (name, expected_type, expected_nullable), row in zip(spec["columns"], actual):
            _, actual_type, actual_nullable = row
            ok = normalize_type(actual_type) == normalize_type(expected_type) and actual_nullable == expected_nullable
            results.append(Result(
                "catalog", f"{table_name}.{name}", ok,
                f"type {actual_type!r}, nullable {actual_nullable}",
            ))

    constraints = con.execute("""
        select table_name, constraint_type, constraint_column_names,
               referenced_table, referenced_column_names
        from duckdb_constraints()
        where schema_name = 'main'
    """).fetchall()
    actual_pk: dict[str, tuple[str, ...]] = {}
    actual_unique: set[tuple[str, tuple[str, ...]]] = set()
    actual_fk: set[tuple[str, tuple[str, ...], str, tuple[str, ...]]] = set()
    for table, kind, names, ref_table, ref_names in constraints:
        if kind == "PRIMARY KEY":
            actual_pk[table] = tuple(names)
        elif kind == "UNIQUE":
            actual_unique.add((table, tuple(names)))
        elif kind == "FOREIGN KEY":
            actual_fk.add((table, tuple(names), ref_table, tuple(ref_names)))
    expected_pk = {name: tuple(spec["primary_key"]) for name, spec in SCHEMA.items()}
    expected_unique = {
        (name, tuple(unique)) for name, spec in SCHEMA.items() for unique in spec["unique"]
    }
    results.append(Result("catalog", "primary keys", actual_pk == expected_pk, f"expected {expected_pk}, got {actual_pk}"))
    results.append(Result("catalog", "unique keys", actual_unique == expected_unique, f"expected {expected_unique}, got {actual_unique}"))
    results.append(Result("catalog", "foreign keys", actual_fk == FOREIGN_KEYS, f"expected {FOREIGN_KEYS}, got {actual_fk}"))

    actual_views = {
        row[0] for row in con.execute("select view_name from duckdb_views() where not internal").fetchall()
    }
    results.append(Result("catalog", "views", actual_views == set(VIEWS), f"expected {sorted(VIEWS)}, got {sorted(actual_views)}"))
    for view, expected_columns in VIEWS.items():
        actual_columns = [row[0] for row in columns.get(view, [])]
        results.append(Result("catalog", f"{view} columns", actual_columns == expected_columns, f"expected {expected_columns}, got {actual_columns}"))
    return results


def data_results(con: duckdb.DuckDBPyConnection) -> list[Result]:
    results: list[Result] = []
    for category, name, query in DATA_CHECKS:
        (count,) = con.execute(query).fetchone()
        results.append(Result(category, name, count == 0, f"{count:,}"))

    for table, column, allowed in (
        ("tags", "evidence_class", ALLOWED_EVIDENCE_CLASSES),
        ("tags", "scope", ALLOWED_SCOPES),
        ("tag_evidence", "scope", ALLOWED_SCOPES),
        ("token_reviews", "status", ALLOWED_REVIEW_STATUSES),
        ("lean4_tokens", "origin", ALLOWED_ORIGINS),
        ("english_lowercase_tokens", "origin", ALLOWED_ORIGINS),
        ("common_alpha_tokens", "origin", ALLOWED_ORIGINS),
        ("domain_lexicon_tokens", "origin", ALLOWED_ORIGINS),
        ("lean4_token_matches", "match_kind", ALLOWED_MATCH_KINDS),
        ("trim_token_variants", "match_kind", ALLOWED_MATCH_KINDS),
        ("trim_tokens", "canonical_kind", ALLOWED_CANONICAL_KINDS),
    ):
        values = {row[0] for row in con.execute(f"select distinct {column} from {table}").fetchall()}
        extra = values - allowed
        results.append(Result("semantic", f"{table}.{column} values", not extra, f"unexpected {sorted(extra)}"))
    return results


def print_report(results: list[Result]) -> None:
    width = max(len(result.name) for result in results)
    print(f"{'category':<10} {'check':<{width}} {'result':<6} detail")
    print("-" * (10 + width + 8 + 20))
    for result in results:
        print(f"{result.category:<10} {result.name:<{width}} {'PASS' if result.ok else 'FAIL':<6} {result.detail}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("--schema-only", action="store_true", help="skip semantic data checks")
    args = parser.parse_args()

    with duckdb.connect(str(args.database), read_only=True) as con:
        results = schema_results(con)
        if not args.schema_only:
            results.extend(data_results(con))
    print_report(results)

    failed = [result for result in results if not result.ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
    if failed:
        print("failed:", ", ".join(result.name for result in failed))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
