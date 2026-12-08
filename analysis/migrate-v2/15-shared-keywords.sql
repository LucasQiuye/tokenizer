-- Shared control-flow keywords use the generic syntax-keyword tag only.
-- Language-specific tags remain for characteristic keywords (def, fn, func, SELECT, module, ...).

CREATE TEMP TABLE shared_keyword_tokens AS
SELECT token_id
FROM tokens
WHERE regexp_replace(regexp_replace(token_text, '^\s+', ''), '\s+$', '') IN (
    'if', 'else', 'for', 'while', 'return', 'break', 'continue',
    'switch', 'case', 'default', 'try', 'catch', 'finally', 'throw'
);

DELETE FROM tag_evidence
WHERE method = 'keyword'
  AND tag_id LIKE 'programming.%'
  AND tag_id <> 'programming.keyword'
  AND token_id IN (SELECT token_id FROM shared_keyword_tokens);

DELETE FROM token_tags
WHERE tag_id LIKE 'programming.%'
  AND tag_id <> 'programming.keyword'
  AND token_id IN (SELECT token_id FROM shared_keyword_tokens);
