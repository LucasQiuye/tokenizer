-- Run from the repository root against an empty DuckDB session.
CREATE TEMP TABLE qwen4_tokens AS
WITH ranks AS (
    SELECT source_rank, from_base64(token_base64) AS token_bytes
    FROM read_csv(
        'assets/qwen4-35b-a3b/tiktoken.model',
        delim = ' ',
        header = false,
        columns = {'token_base64': 'VARCHAR', 'source_rank': 'INTEGER'}
    )
)
SELECT source_rank, token_bytes, TRY(decode(token_bytes)) AS token_text
FROM ranks;

-- Character properties are evidence for tagging. Han and ASCII letters are
-- shared by multiple languages. An invalid UTF-8 token still has its bytes.
CREATE TEMP VIEW token_properties AS
SELECT
    source_rank,
    token_bytes,
    octet_length(token_bytes) = 1 AS single_byte,
    token_text IS NULL AS utf8_fragment,
    coalesce(regexp_full_match(token_text, '\p{Han}+'), false) AS han_only,
    coalesce(regexp_full_match(token_text, '[A-Za-z]+'), false) AS ascii_letters_only,
    coalesce(regexp_matches(token_text, '^[[:space:]\p{Z}\x{85}]'), false) AS leading_whitespace
FROM qwen4_tokens;

-- Small, manually reviewed example set for testing exact lookup and multi-tag
-- assignment. IDs here are pilot labels pending the full classification catalog.
CREATE TEMP VIEW pilot_lexicon AS
SELECT token_text AS surface, unnest(tag_ids) AS tag_id
FROM read_json_auto('analysis/pilot-token-tags.json');

CREATE TEMP VIEW pilot_token_tags AS
SELECT token.source_rank, token.token_text, entry.tag_id
FROM qwen4_tokens AS token
JOIN pilot_lexicon AS entry ON token.token_text = entry.surface;

SELECT
    count(*) AS tokens,
    count(DISTINCT source_rank) AS distinct_ranks,
    count(DISTINCT token_bytes) AS distinct_byte_sequences,
    min(source_rank) AS first_rank,
    max(source_rank) AS last_rank,
    count(*) FILTER (WHERE single_byte) AS single_byte_tokens,
    count(*) FILTER (WHERE utf8_fragment) AS utf8_fragments,
    count(*) FILTER (WHERE han_only) AS han_only_tokens,
    count(*) FILTER (WHERE han_only AND source_rank < 32768) AS han_only_first_32k,
    count(*) FILTER (WHERE ascii_letters_only) AS ascii_letters_only_tokens,
    count(*) FILTER (WHERE leading_whitespace) AS leading_whitespace_tokens
FROM token_properties;

SELECT
    entry.surface,
    token.source_rank,
    list(entry.tag_id ORDER BY entry.tag_id) AS candidate_tags
FROM pilot_lexicon AS entry
LEFT JOIN qwen4_tokens AS token ON token.token_text = entry.surface
GROUP BY entry.surface, token.source_rank
ORDER BY token.source_rank NULLS LAST, entry.surface;

-- Example: select tokens that carry both tags, ordered by upstream rank.
SELECT source_rank, min(token_text) AS token_text
FROM pilot_token_tags
WHERE tag_id IN ('entity.organization.university', 'lexical.proper_noun')
GROUP BY source_rank
HAVING count(DISTINCT tag_id) = 2
ORDER BY source_rank;
