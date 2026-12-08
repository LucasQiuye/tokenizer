ATTACH 'token-tags.duckdb' AS old (READ_ONLY);
CREATE TEMP TABLE links_v2 AS SELECT token_id, tag_id FROM token_tags;
-- Evidence: explode the old nested arrays, keep only surviving links,
-- drop evidence for derived tags, and backfill source/locator.
CREATE TEMP TABLE evidence_v2 (
    token_id INTEGER, tag_id VARCHAR, source_id VARCHAR, source VARCHAR,
    locator VARCHAR, method VARCHAR, scope VARCHAR, details JSON,
    PRIMARY KEY (token_id, tag_id, source_id)
);

INSERT OR IGNORE INTO evidence_v2
SELECT o.token_id, v.tag_id, e.source_id,
       coalesce(e.source, CASE e.source_id
           WHEN 'qwen4_han_count_v1' THEN 'https://www.unicode.org/Public/16.0.0/ucd/UnicodeData.txt'
           WHEN 'manual' THEN 'manual review'
           WHEN 'pilot' THEN 'pilot review'
           ELSE 'unknown' END),
       coalesce(nullif(e.locator, ''), t.token_text, 'token_id=' || t.token_id),
       e.method,
       CASE WHEN o.tag_id LIKE 'language.en%' THEN 'en'
            WHEN o.tag_id LIKE 'language.zh%' THEN 'zh'
            WHEN o.tag_id LIKE 'language.ja%' THEN 'ja'
            WHEN o.tag_id LIKE 'language.ko%' THEN 'ko'
            WHEN o.tag_id LIKE 'programming.%' THEN 'code'
            WHEN o.tag_id LIKE 'format.%' THEN 'json'
            ELSE 'universal' END,
       e.details
FROM old.token_tags AS o
CROSS JOIN unnest(o.evidence) AS u(e)
JOIN old.tokens AS t ON t.token_id = o.token_id
JOIN links_v2 AS v ON v.token_id = o.token_id
  AND v.tag_id = CASE WHEN o.tag_id = 'language.zh'
                      THEN 'language.zh.undetermined' ELSE o.tag_id END
WHERE o.tag_id NOT LIKE 'base.%' AND o.tag_id NOT LIKE 'script.%';

INSERT OR IGNORE INTO evidence_v2
SELECT o.token_id, 'language.ko', e.source_id,
       coalesce(e.source, 'https://www.unicode.org/reports/tr24/'),
       coalesce(nullif(e.locator, ''), t.token_text, 'token_id=' || t.token_id),
       e.method, 'ko', e.details
FROM old.token_tags AS o
CROSS JOIN unnest(o.evidence) AS u(e)
JOIN old.tokens AS t ON t.token_id = o.token_id
WHERE o.tag_id LIKE 'language.ko.length.%';

INSERT OR IGNORE INTO evidence_v2
SELECT o.token_id, 'language.ja', e.source_id,
       coalesce(e.source, 'https://www.unicode.org/reports/tr24/'),
       coalesce(nullif(e.locator, ''), t.token_text, 'token_id=' || t.token_id),
       e.method, 'ja', e.details
FROM old.token_tags AS o
CROSS JOIN unnest(o.evidence) AS u(e)
JOIN old.tokens AS t ON t.token_id = o.token_id
WHERE o.tag_id LIKE 'language.ja.length.%';

INSERT OR IGNORE INTO evidence_v2
SELECT o.token_id, 'form.compound_word', e.source_id,
       coalesce(e.source, 'https://wordnetcode.princeton.edu/3.0/'),
       coalesce(nullif(e.locator, ''), t.token_text, 'token_id=' || t.token_id),
       e.method, 'universal', e.details
FROM old.token_tags AS o
CROSS JOIN unnest(o.evidence) AS u(e)
JOIN old.tokens AS t ON t.token_id = o.token_id
WHERE o.tag_id LIKE 'language.en.length.%'
  AND e.method = 'english_camel_case_word_count';

INSERT INTO tag_evidence SELECT * FROM evidence_v2;

