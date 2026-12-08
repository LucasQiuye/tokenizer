-- Single-letter language-name tags are ambiguous; queue them for review.

INSERT INTO token_reviews (token_id, scope, status, reason)
SELECT DISTINCT tt.token_id, 'programming', 'needs_review', 'single_letter_language_name'
FROM token_tags tt
JOIN tokens t USING (token_id)
WHERE starts_with(tt.tag_id, 'programming.')
  AND length(trim(t.token_text)) = 1
ON CONFLICT DO NOTHING;
