-- Qwen4 trim vocabulary: normalize leading/trailing whitespace and collapse
-- surface variants into one trim token.
--
-- A trim token is a derived catalog entry, not a new Qwen4 token. It keeps:
--   * the normalized text as key;
--   * the minimum source_rank of its variants as order rank;
--   * an exact Qwen4 token as canonical when one exists, otherwise the
--     lowest-ranked surface variant;
--   * all surface variants in trim_token_variants.
--
-- Whitespace-only tokens keep their original text (trim would erase them).

CREATE TABLE IF NOT EXISTS trim_tokens (
    trim_id INTEGER PRIMARY KEY,
    token_text VARCHAR NOT NULL UNIQUE,
    source_rank INTEGER NOT NULL,
    canonical_token_id INTEGER NOT NULL REFERENCES tokens(token_id),
    canonical_kind VARCHAR NOT NULL
        CHECK (canonical_kind IN ('exact', 'surface')),
    variant_count INTEGER NOT NULL CHECK (variant_count > 0)
);

CREATE TABLE IF NOT EXISTS trim_token_variants (
    trim_id INTEGER NOT NULL REFERENCES trim_tokens(trim_id),
    token_id INTEGER NOT NULL REFERENCES tokens(token_id),
    match_kind VARCHAR NOT NULL
        CHECK (match_kind IN ('exact', 'leading_space', 'trailing_space', 'both')),
    PRIMARY KEY (trim_id, token_id)
);

CREATE OR REPLACE VIEW trim_token_tags AS
SELECT DISTINCT v.trim_id, tt.tag_id
FROM trim_token_variants AS v
JOIN token_tags AS tt USING (token_id)
JOIN tags AS t USING (tag_id)
WHERE t.evidence_class <> 'derived';

CREATE TEMP TABLE trim_source AS
SELECT token_id,
       source_rank,
       token_text,
       CASE
         WHEN regexp_replace(regexp_replace(token_text, '^\s+', ''), '\s+$', '') = ''
           THEN token_text
         ELSE regexp_replace(regexp_replace(token_text, '^\s+', ''), '\s+$', '')
       END AS trim_text,
       CASE
         WHEN token_text = CASE
           WHEN regexp_replace(regexp_replace(token_text, '^\s+', ''), '\s+$', '') = ''
             THEN token_text
           ELSE regexp_replace(regexp_replace(token_text, '^\s+', ''), '\s+$', '')
         END THEN 'exact'
         WHEN regexp_matches(token_text, '^\s') AND regexp_matches(token_text, '\s$') THEN 'both'
         WHEN regexp_matches(token_text, '^\s') THEN 'leading_space'
         ELSE 'trailing_space'
       END AS match_kind
FROM tokens
WHERE token_text IS NOT NULL
  AND source_rank IS NOT NULL;

CREATE TEMP TABLE trim_keys AS
SELECT trim_text, min(source_rank) AS source_rank, count(*) AS variant_count
FROM trim_source
GROUP BY trim_text;

CREATE TEMP TABLE trim_choices AS
SELECT trim_text, token_id, source_rank, match_kind,
       row_number() OVER (
           PARTITION BY trim_text
           ORDER BY CASE WHEN match_kind = 'exact' THEN 0 ELSE 1 END, source_rank, token_id
       ) AS choice
FROM trim_source;

CREATE TEMP TABLE trim_canonical AS
SELECT k.trim_text, k.source_rank, k.variant_count,
       c.token_id AS canonical_token_id,
       CASE WHEN c.match_kind = 'exact' THEN 'exact' ELSE 'surface' END AS canonical_kind
FROM trim_keys AS k
JOIN trim_choices AS c ON c.trim_text = k.trim_text AND c.choice = 1;

CREATE TEMP TABLE trim_ids AS
SELECT trim_text,
       row_number() OVER (ORDER BY source_rank, trim_text) - 1 AS trim_id
FROM trim_keys;

INSERT INTO trim_tokens
SELECT i.trim_id, c.trim_text, c.source_rank, c.canonical_token_id,
       c.canonical_kind, c.variant_count
FROM trim_canonical AS c
JOIN trim_ids AS i USING (trim_text);

INSERT INTO trim_token_variants
SELECT i.trim_id, s.token_id, s.match_kind
FROM trim_source AS s
JOIN trim_ids AS i USING (trim_text);

CREATE INDEX IF NOT EXISTS trim_token_variants_token_idx
    ON trim_token_variants(token_id);
