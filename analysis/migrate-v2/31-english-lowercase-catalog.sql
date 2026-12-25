-- Lowercase counterparts for uppercase `language.en.word` source tokens
-- that have no lowercase token in the Qwen4 source vocabulary.
--
-- These entries exist only in the selective tokenizer's `extension` layer;
-- they are never added to `tokens` or `token_tags`. `injection` and `binder`
-- are already Lean 4 catalog extension tokens, so they are excluded here.
--
-- Provenance: each row stores the original uppercase token in `details`
-- (`paired_token`, `paired_token_id`) so the lowercase extension can be traced
-- back to its Qwen4 source token.

CREATE TABLE IF NOT EXISTS english_lowercase_tokens (
    token_text VARCHAR PRIMARY KEY,
    origin VARCHAR NOT NULL CHECK (origin IN ('qwen4', 'supplemental')),
    source_id VARCHAR NOT NULL,
    source VARCHAR NOT NULL,
    locator VARCHAR NOT NULL,
    details JSON NOT NULL DEFAULT '{}'
);

DELETE FROM english_lowercase_tokens;

INSERT INTO english_lowercase_tokens
SELECT lower(t.token_text),
       'supplemental',
       'english-lowercase-catalog-v1',
       'Lowercase counterparts of uppercase language.en.word tokens',
       lower(t.token_text),
       json_object(
           'paired_token', t.token_text,
           'paired_token_id', t.token_id
       )
FROM tokens AS t
WHERE t.source_rank IS NOT NULL
  AND t.token_text IS NOT NULL
  AND regexp_matches(t.token_text, '^[A-Z]')
  AND EXISTS (
      SELECT 1 FROM token_tags AS x
      WHERE x.token_id = t.token_id AND x.tag_id = 'language.en.word'
  )
  AND NOT EXISTS (
      SELECT 1 FROM token_tags AS x
      WHERE x.token_id = t.token_id AND x.tag_id = 'form.leading_space'
  )
  AND NOT EXISTS (
      SELECT 1 FROM token_tags AS x
      WHERE x.token_id = t.token_id AND x.tag_id = 'form.trailing_space'
  )
  AND NOT EXISTS (
      SELECT 1 FROM tokens AS lower
      WHERE lower.token_text = lower(t.token_text)
  )
  AND lower(t.token_text) NOT IN ('injection', 'binder');
