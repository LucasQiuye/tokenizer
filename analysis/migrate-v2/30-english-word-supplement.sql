-- Supplement `language.en.word` for English case variants and uppercase
-- Lean 4 tokens left behind by the dictionary pass in 25-english-word.sql.
--
-- Covered gaps:
--   * lowercase counterparts `char`, `fin`, `variables`, `kernel`, `eq`,
--     `vars`, `sigma` and their uppercase tokens, plus uppercase Lean 4
--     tokens `Mod`, `Char`, `Option`, `Fin`, `Variables`, `Kernel`, `Eq`,
--     `Vars`, `Thunk`, `Sigma`, `Founded`;
--   * single-letter `i`, which also needs the required `language.en` and
--     `form.complete_word` tags (and the conventional length tag).
--
-- The extension tokens `injection` and `binder` are absent from Qwen4 and
-- therefore have no `token_tags` row; configs/qwen4-selective.toml lists
-- them explicitly in the strict_english_word selector.

CREATE TEMP TABLE english_word_supplement (
    token_text VARCHAR,
    paired_token VARCHAR,
    reason VARCHAR
);

INSERT INTO english_word_supplement VALUES
    ('i', 'I', 'lowercase_counterpart'),
    ('char', 'Char', 'lowercase_counterpart'),
    ('fin', 'Fin', 'lowercase_counterpart'),
    ('variables', 'Variables', 'lowercase_counterpart'),
    ('kernel', 'Kernel', 'lowercase_counterpart'),
    ('eq', 'Eq', 'lowercase_counterpart'),
    ('vars', 'Vars', 'lowercase_counterpart'),
    ('sigma', 'Sigma', 'lowercase_counterpart'),
    ('mod', 'Mod', 'lowercase_counterpart'),
    ('option', 'Option', 'lowercase_counterpart'),
    ('Mod', 'mod', 'uppercase_lean4_token'),
    ('Char', 'char', 'uppercase_lean4_token'),
    ('Option', 'option', 'uppercase_lean4_token'),
    ('Fin', 'fin', 'uppercase_lean4_token'),
    ('Variables', 'variables', 'uppercase_lean4_token'),
    ('Kernel', 'kernel', 'uppercase_lean4_token'),
    ('Eq', 'eq', 'uppercase_lean4_token'),
    ('Vars', 'vars', 'uppercase_lean4_token'),
    ('Thunk', 'thunk', 'uppercase_lean4_token'),
    ('Sigma', 'sigma', 'uppercase_lean4_token'),
    ('Founded', 'founded', 'uppercase_lean4_token');

INSERT OR IGNORE INTO token_tags
SELECT t.token_id, 'language.en.word'
FROM english_word_supplement AS s
JOIN tokens AS t USING (token_text)
WHERE t.source_rank IS NOT NULL;

INSERT OR IGNORE INTO tag_evidence
SELECT t.token_id, 'language.en.word',
       'manual_english_word_supplement_v1',
       'manual review: uppercase/lowercase English word coverage',
       t.token_text,
       'english_word_case_variant_supplement',
       'en',
       json_object('paired_token', s.paired_token, 'reason', s.reason)
FROM english_word_supplement AS s
JOIN tokens AS t USING (token_text)
WHERE t.source_rank IS NOT NULL;

-- Whitespace variants carry the same non-derived semantic tags as their
-- canonical token, so propagate the supplement through token_variants.
INSERT OR IGNORE INTO token_tags
SELECT v.variant_token_id, 'language.en.word'
FROM english_word_supplement AS s
JOIN tokens AS c
  ON c.token_text = s.token_text AND c.source_rank IS NOT NULL
JOIN token_variants AS v ON v.canonical_token_id = c.token_id;

INSERT OR IGNORE INTO tag_evidence
SELECT v.variant_token_id, 'language.en.word',
       'manual_english_word_supplement_v1',
       'manual review: uppercase/lowercase English word coverage',
       vt.token_text,
       'english_word_case_variant_supplement',
       'en',
       json_object('paired_token', s.paired_token, 'reason', s.reason,
                   'canonical_token', c.token_text)
FROM english_word_supplement AS s
JOIN tokens AS c
  ON c.token_text = s.token_text AND c.source_rank IS NOT NULL
JOIN token_variants AS v ON v.canonical_token_id = c.token_id
JOIN tokens AS vt ON vt.token_id = v.variant_token_id;

CREATE TEMP TABLE english_word_supplement_i_tags (
    tag_id VARCHAR,
    scope VARCHAR
);

INSERT INTO english_word_supplement_i_tags VALUES
    ('language.en', 'en'),
    ('form.complete_word', 'universal'),
    ('language.en.length.1', 'en');

INSERT OR IGNORE INTO token_tags
SELECT t.token_id, x.tag_id
FROM tokens AS t
CROSS JOIN english_word_supplement_i_tags AS x
WHERE t.source_rank IS NOT NULL
  AND t.token_text = 'i';

INSERT OR IGNORE INTO tag_evidence
SELECT t.token_id, x.tag_id,
       'manual_english_word_supplement_v1',
       'manual review: uppercase/lowercase English word coverage',
       t.token_text,
       'english_word_case_variant_supplement',
       x.scope,
       json_object('paired_token', 'I', 'reason', 'lowercase_counterpart')
FROM tokens AS t
CROSS JOIN english_word_supplement_i_tags AS x
WHERE t.source_rank IS NOT NULL
  AND t.token_text = 'i';

INSERT OR IGNORE INTO token_tags
SELECT v.variant_token_id, x.tag_id
FROM tokens AS c
JOIN token_variants AS v ON v.canonical_token_id = c.token_id
CROSS JOIN english_word_supplement_i_tags AS x
WHERE c.source_rank IS NOT NULL
  AND c.token_text = 'i';

INSERT OR IGNORE INTO tag_evidence
SELECT v.variant_token_id, x.tag_id,
       'manual_english_word_supplement_v1',
       'manual review: uppercase/lowercase English word coverage',
       vt.token_text,
       'english_word_case_variant_supplement',
       x.scope,
       json_object('paired_token', 'I', 'reason', 'lowercase_counterpart',
                   'canonical_token', 'i')
FROM tokens AS c
JOIN token_variants AS v ON v.canonical_token_id = c.token_id
JOIN tokens AS vt ON vt.token_id = v.variant_token_id
CROSS JOIN english_word_supplement_i_tags AS x
WHERE c.source_rank IS NOT NULL
  AND c.token_text = 'i';

UPDATE tags
SET catalog_version = 14
WHERE tag_id = 'language.en.word';

UPDATE meta SET value = '14' WHERE key = 'catalog_version';
