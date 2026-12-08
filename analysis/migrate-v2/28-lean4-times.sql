-- Add the multiplication sign to the Lean 4 catalog.
--
-- 26-lean4-tokens.sql is generated from the catalog and now includes this
-- token; this migration makes existing databases converge without rebuilding.
-- It is idempotent for rebuilds that already applied the updated 26.

INSERT OR IGNORE INTO lean4_tokens VALUES (
    '×', 'qwen4', 'lean4-catalog-v1',
    'Lean 4 parser token table + Mathlib tactic vocabulary',
    '×',
    '{"catalog": "analysis/lean4-token-catalog.json", "version": 1}'
);

INSERT OR IGNORE INTO lean4_token_roles VALUES ('×', 'lean4.operator');

INSERT OR IGNORE INTO lean4_token_matches
SELECT '×', t.token_id,
       CASE
         WHEN t.token_text = '×' THEN 'exact'
         WHEN regexp_matches(t.token_text, '^\s') AND regexp_matches(t.token_text, '\s$') THEN 'both'
         WHEN regexp_matches(t.token_text, '^\s') THEN 'leading_space'
         ELSE 'trailing_space'
       END
FROM tokens AS t
WHERE t.token_text IS NOT NULL
  AND t.source_rank IS NOT NULL
  AND regexp_replace(regexp_replace(t.token_text, '^\s+', ''), '\s+$', '') = '×';

UPDATE lean4_tokens
SET origin = 'qwen4'
WHERE token_text = '×'
  AND EXISTS (SELECT 1 FROM lean4_token_matches m WHERE m.token_text = '×');

INSERT OR IGNORE INTO token_tags
SELECT DISTINCT m.token_id, 'programming.lean'
FROM lean4_token_matches AS m
WHERE m.token_text = '×';

INSERT OR IGNORE INTO tag_evidence
SELECT DISTINCT m.token_id, 'programming.lean',
       'lean4-catalog-v1', 'Lean 4 parser token table + Mathlib tactic vocabulary',
       '×', 'lean4_catalog', 'universal',
       json_object('catalog', 'analysis/lean4-token-catalog.json',
                   'token_text', '×', 'origin', 'qwen4')
FROM lean4_token_matches AS m
WHERE m.token_text = '×';

INSERT OR IGNORE INTO token_tags
SELECT DISTINCT m.token_id, 'lean4.operator'
FROM lean4_token_matches AS m
WHERE m.token_text = '×';

INSERT OR IGNORE INTO tag_evidence
SELECT DISTINCT m.token_id, 'lean4.operator',
       'lean4-catalog-v1', 'Lean 4 parser token table + Mathlib tactic vocabulary',
       '×', 'lean4_catalog', 'code',
       json_object('catalog', 'analysis/lean4-token-catalog.json',
                   'category', 'lean4.operator', 'token_text', '×', 'origin', 'qwen4')
FROM lean4_token_matches AS m
WHERE m.token_text = '×';
