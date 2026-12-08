-- Label high-confidence leading-space ASCII subword fragments.
-- These are tokenizer surface fragments, not full dictionary words.

CREATE TEMP VIEW mig_norm AS
SELECT token_id,
       regexp_replace(regexp_replace(token_text, '^\s+', ''), '\s+$', '') AS text
FROM tokens WHERE token_text IS NOT NULL;

CREATE TEMP TABLE fragment_candidates AS
SELECT DISTINCT f.token_id
FROM tokens f
JOIN token_tags b ON b.token_id = f.token_id AND b.tag_id = 'base.mixed'
WHERE regexp_matches(f.token_text, '^\s')
  AND regexp_matches(trim(f.token_text), '^[A-Za-z]+$')
  AND length(trim(f.token_text)) >= 2
  AND NOT EXISTS (
      SELECT 1 FROM token_tags x
      WHERE x.token_id = f.token_id AND x.tag_id = 'form.complete_word')
  AND NOT EXISTS (
      SELECT 1 FROM token_tags x JOIN tags t USING (tag_id)
      WHERE x.token_id = f.token_id AND t.evidence_class <> 'derived');

CREATE TEMP TABLE fragment_canonicals AS
SELECT DISTINCT v.canonical_token_id AS token_id
FROM token_variants v
JOIN fragment_candidates f ON f.token_id = v.variant_token_id;

CREATE TEMP TABLE fragment_all AS
SELECT token_id FROM fragment_candidates
UNION
SELECT token_id FROM fragment_canonicals
UNION
SELECT v.variant_token_id
FROM token_variants v
JOIN fragment_canonicals c ON c.token_id = v.canonical_token_id;

INSERT OR IGNORE INTO token_tags
SELECT token_id, 'form.word_fragment' FROM fragment_all;

INSERT OR IGNORE INTO tag_evidence
SELECT token_id, 'form.word_fragment',
       'tokenizer-surface:leading-space-ascii-fragment',
       'tokenizer-vocabulary',
       trim(token_text),
       'leading_space_ascii_fragment',
       'universal',
       json_object('rule', 'leading_space_ascii_fragment')
FROM fragment_all JOIN tokens USING (token_id);
