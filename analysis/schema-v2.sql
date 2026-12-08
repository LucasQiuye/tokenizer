-- Canonical DuckDB schema for token classification.
-- Normalized storage: dimensions, tags, tokens, assignments, evidence,
-- reviews, requirements, and exclusion groups.

CREATE TABLE meta (
    key VARCHAR PRIMARY KEY,
    value VARCHAR NOT NULL
);

CREATE TABLE dimensions (
    dimension_id VARCHAR PRIMARY KEY,
    label_zh VARCHAR NOT NULL,
    description VARCHAR NOT NULL,
    catalog_version INTEGER NOT NULL
);

CREATE TABLE tags (
    tag_id VARCHAR PRIMARY KEY,
    label_zh VARCHAR NOT NULL,
    dimension_id VARCHAR NOT NULL REFERENCES dimensions(dimension_id),
    parent_tag_id VARCHAR REFERENCES tags(tag_id),
    assignable BOOLEAN NOT NULL,
    evidence_class VARCHAR NOT NULL
        CHECK (evidence_class IN ('derived', 'lexical', 'contextual')),
    scope VARCHAR NOT NULL DEFAULT 'universal'
        CHECK (scope IN ('universal', 'en', 'zh', 'ja', 'ko', 'code', 'json')),
    definition VARCHAR NOT NULL,
    definition_version INTEGER NOT NULL DEFAULT 1,
    catalog_version INTEGER NOT NULL
);

CREATE TABLE operator_specs (
    symbol VARCHAR NOT NULL,
    language_tag_id VARCHAR NOT NULL REFERENCES tags(tag_id),
    category_tag_id VARCHAR NOT NULL REFERENCES tags(tag_id),
    arity VARCHAR NOT NULL CHECK (arity IN ('unary', 'binary', 'ternary', 'variadic')),
    fixity VARCHAR NOT NULL CHECK (fixity IN ('prefix', 'infix', 'postfix')),
    precedence INTEGER NOT NULL,
    associativity VARCHAR NOT NULL CHECK (associativity IN ('left', 'right', 'none')),
    PRIMARY KEY (symbol, language_tag_id, category_tag_id, arity, fixity),
    CHECK (
        (arity = 'unary' AND fixity IN ('prefix', 'postfix'))
        OR (arity = 'binary' AND fixity = 'infix')
        OR (arity = 'ternary' AND fixity = 'infix')
        OR arity = 'variadic'
    )
);

CREATE TABLE tokens (
    token_id INTEGER PRIMARY KEY,
    source_rank INTEGER UNIQUE,
    source_revision VARCHAR NOT NULL,
    token_bytes BLOB,
    token_text VARCHAR,
    character_classes VARCHAR[] NOT NULL
);

CREATE TABLE token_tags (
    token_id INTEGER NOT NULL REFERENCES tokens(token_id),
    tag_id VARCHAR NOT NULL REFERENCES tags(tag_id),
    PRIMARY KEY (token_id, tag_id)
);

CREATE TABLE lean4_tokens (
    token_text VARCHAR PRIMARY KEY,
    origin VARCHAR NOT NULL
        CHECK (origin IN ('qwen4', 'supplemental')),
    source_id VARCHAR NOT NULL,
    source VARCHAR NOT NULL,
    locator VARCHAR NOT NULL,
    details JSON NOT NULL DEFAULT '{}'
);

CREATE TABLE lean4_token_roles (
    token_text VARCHAR NOT NULL REFERENCES lean4_tokens(token_text),
    tag_id VARCHAR NOT NULL REFERENCES tags(tag_id),
    PRIMARY KEY (token_text, tag_id)
);

CREATE TABLE lean4_token_matches (
    token_text VARCHAR NOT NULL REFERENCES lean4_tokens(token_text),
    token_id INTEGER NOT NULL REFERENCES tokens(token_id),
    match_kind VARCHAR NOT NULL
        CHECK (match_kind IN ('exact', 'leading_space', 'trailing_space', 'both')),
    PRIMARY KEY (token_text, token_id)
);

CREATE TABLE trim_tokens (
    trim_id INTEGER PRIMARY KEY,
    token_text VARCHAR NOT NULL UNIQUE,
    source_rank INTEGER NOT NULL,
    canonical_token_id INTEGER NOT NULL REFERENCES tokens(token_id),
    canonical_kind VARCHAR NOT NULL
        CHECK (canonical_kind IN ('exact', 'surface')),
    variant_count INTEGER NOT NULL CHECK (variant_count > 0)
);

CREATE TABLE trim_token_variants (
    trim_id INTEGER NOT NULL REFERENCES trim_tokens(trim_id),
    token_id INTEGER NOT NULL REFERENCES tokens(token_id),
    match_kind VARCHAR NOT NULL
        CHECK (match_kind IN ('exact', 'leading_space', 'trailing_space', 'both')),
    PRIMARY KEY (trim_id, token_id)
);

CREATE TABLE compound_suffixes (
    suffix_token_id INTEGER PRIMARY KEY REFERENCES tokens(token_id),
    kind VARCHAR NOT NULL CHECK (kind IN (
        'place.province', 'place.city', 'place.county', 'place.town',
        'place.village', 'place.street',
        'org.university', 'org.school', 'org.company', 'org.hospital',
        'org.government', 'org.research'
    )),
    level VARCHAR CHECK (level IN ('province', 'city', 'county', 'town', 'village') OR level IS NULL)
);

CREATE TABLE token_compounds (
    token_id INTEGER NOT NULL REFERENCES tokens(token_id),
    part_token_id INTEGER NOT NULL REFERENCES tokens(token_id),
    role VARCHAR NOT NULL CHECK (role IN ('prefix', 'suffix')),
    PRIMARY KEY (token_id, part_token_id, role),
    CHECK (token_id <> part_token_id)
);

CREATE TABLE tag_evidence (
    token_id INTEGER NOT NULL,
    tag_id VARCHAR NOT NULL,
    source_id VARCHAR NOT NULL,
    source VARCHAR NOT NULL,
    locator VARCHAR NOT NULL,
    method VARCHAR NOT NULL,
    scope VARCHAR NOT NULL DEFAULT 'universal'
        CHECK (scope IN ('universal', 'en', 'zh', 'ja', 'ko', 'code', 'json')),
    details JSON NOT NULL DEFAULT '{}',
    PRIMARY KEY (token_id, tag_id, source_id),
    FOREIGN KEY (token_id, tag_id) REFERENCES token_tags(token_id, tag_id)
);

CREATE TABLE token_reviews (
    token_id INTEGER NOT NULL REFERENCES tokens(token_id),
    scope VARCHAR NOT NULL,
    status VARCHAR NOT NULL CHECK (status IN ('tagged', 'excluded', 'needs_review')),
    reason VARCHAR,
    PRIMARY KEY (token_id, scope)
);

-- For a token carrying `tag_id`, each `group_no` must have at least one
-- `required_tag_id` present. Multiple members of the same group are alternatives.
CREATE TABLE tag_requirements (
    tag_id VARCHAR NOT NULL REFERENCES tags(tag_id),
    group_no INTEGER NOT NULL,
    required_tag_id VARCHAR NOT NULL REFERENCES tags(tag_id),
    PRIMARY KEY (tag_id, group_no, required_tag_id),
    CHECK (tag_id <> required_tag_id)
);

CREATE TABLE tag_exclusion_groups (
    group_id VARCHAR PRIMARY KEY,
    label_zh VARCHAR NOT NULL
);

CREATE TABLE tag_exclusion_members (
    group_id VARCHAR NOT NULL REFERENCES tag_exclusion_groups(group_id),
    tag_id VARCHAR NOT NULL REFERENCES tags(tag_id),
    PRIMARY KEY (group_id, tag_id)
);

CREATE VIEW tag_coverage AS
WITH RECURSIVE tag_tree (ancestor_id, descendant_id) AS (
    SELECT tag_id, tag_id FROM tags
    UNION
    SELECT tree.ancestor_id, child.tag_id
    FROM tag_tree AS tree
    JOIN tags AS child ON child.parent_tag_id = tree.descendant_id
),
counts AS (
    SELECT tree.ancestor_id AS tag_id,
           count(DISTINCT hits.token_id) FILTER (WHERE tree.ancestor_id = tree.descendant_id) AS direct_tokens,
           count(DISTINCT hits.token_id) AS expanded_tokens
    FROM tag_tree AS tree
    LEFT JOIN token_tags AS hits ON hits.tag_id = tree.descendant_id
    GROUP BY tree.ancestor_id
)
SELECT definition.*, counts.direct_tokens, counts.expanded_tokens
FROM tags AS definition
JOIN counts USING (tag_id);

CREATE VIEW token_dimension_assessment AS
WITH dimensions AS (SELECT dimension_id FROM dimensions),
hits AS (
    SELECT token_id, dimension_id, count(*) AS tag_count
    FROM token_tags JOIN tags USING (tag_id)
    GROUP BY token_id, dimension_id
)
SELECT t.token_id, t.source_rank, d.dimension_id, coalesce(h.tag_count, 0) AS tag_count,
       CASE WHEN h.tag_count > 0 THEN 'matched'
            WHEN t.source_rank IS NULL OR t.token_text IS NULL THEN 'not_applicable'
            ELSE 'no_evidence'
       END AS status
FROM tokens AS t CROSS JOIN dimensions AS d
LEFT JOIN hits AS h ON h.token_id = t.token_id AND h.dimension_id = d.dimension_id;


CREATE VIEW semantic_coverage AS
WITH eligible AS (
    SELECT t.token_id
    FROM tokens AS t
    JOIN token_tags AS b ON b.token_id = t.token_id
    JOIN tags AS bt ON bt.tag_id = b.tag_id
    WHERE bt.dimension_id = 'base'
      AND b.tag_id IN ('base.mixed', 'base.letter', 'base.han_ideograph')
),
covered AS (
    SELECT DISTINCT tt.token_id
    FROM token_tags AS tt
    JOIN tags AS t USING (tag_id)
    WHERE t.evidence_class <> 'derived'
),
counts AS (
    SELECT (SELECT count(*) FROM eligible) AS eligible_tokens,
           (SELECT count(*) FROM eligible AS e
            WHERE EXISTS (SELECT 1 FROM covered AS c WHERE c.token_id = e.token_id)) AS covered_tokens,
           (SELECT count(*) FROM token_tags AS tt
            JOIN tags AS t USING (tag_id)
            WHERE t.evidence_class <> 'derived') AS links
)
SELECT eligible_tokens, covered_tokens, links,
       covered_tokens::DOUBLE / nullif(eligible_tokens, 0) AS coverage_rate
FROM counts;

CREATE VIEW token_operator_specs AS
SELECT tt.token_id, s.symbol, s.language_tag_id, s.category_tag_id,
       s.arity, s.fixity, s.precedence, s.associativity
FROM token_tags AS tt
JOIN tokens AS t USING (token_id)
JOIN operator_specs AS s
  ON s.category_tag_id = tt.tag_id
 AND s.symbol = regexp_replace(t.token_text, '^\s+', '')
WHERE starts_with(tt.tag_id, 'operator.');

CREATE VIEW token_variants AS
SELECT t.token_id AS variant_token_id, c.token_id AS canonical_token_id,
       'leading' AS position
FROM tokens AS t
JOIN tokens AS c ON c.token_text = regexp_replace(t.token_text, '^\s+', '')
WHERE t.token_text IS NOT NULL
  AND regexp_matches(t.token_text, '^\s')
  AND regexp_replace(t.token_text, '^\s+', '') <> ''
  AND t.token_id <> c.token_id
UNION ALL
SELECT t.token_id, c.token_id, 'trailing'
FROM tokens AS t
JOIN tokens AS c ON c.token_text = regexp_replace(t.token_text, '\s+$', '')
WHERE t.token_text IS NOT NULL
  AND regexp_matches(t.token_text, '\s$')
  AND regexp_replace(t.token_text, '\s+$', '') <> ''
  AND t.token_id <> c.token_id;

CREATE VIEW trim_token_tags AS
SELECT DISTINCT v.trim_id, tt.tag_id
FROM trim_token_variants AS v
JOIN token_tags AS tt USING (token_id)
JOIN tags AS t USING (tag_id)
WHERE t.evidence_class <> 'derived';

CREATE VIEW tag_quality AS
SELECT t.tag_id, t.evidence_class,
       count(tt.token_id) AS links,
       count(*) FILTER (
           WHERE t.evidence_class <> 'derived'
             AND NOT EXISTS (
                 SELECT 1 FROM tag_evidence AS e
                 WHERE e.token_id = tt.token_id AND e.tag_id = tt.tag_id
             )
       ) AS missing_evidence
FROM tags AS t
LEFT JOIN token_tags AS tt USING (tag_id)
GROUP BY t.tag_id, t.evidence_class;
