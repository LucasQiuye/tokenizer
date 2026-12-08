-- Rebuild the classification database in the v2 normalized schema.
-- Run from analysis/: duckdb token-tags-v2.duckdb < migrate-v2.sql

.read schema-v2.sql

ATTACH 'token-tags.duckdb' AS old (READ_ONLY);

-- Dimensions
INSERT INTO dimensions
SELECT CASE dimension
           WHEN '基础类别' THEN 'base' WHEN '文字系统' THEN 'script'
           WHEN '人类语言' THEN 'language' WHEN '词性' THEN 'pos'
           WHEN '词形' THEN 'form' WHEN '实体' THEN 'entity'
           WHEN '词汇构成' THEN 'formation' WHEN '领域' THEN 'domain'
           WHEN '编程语言' THEN 'programming' WHEN '数据格式' THEN 'format'
       END,
       any_value(label_zh), any_value(label_zh), 2
FROM old.tag_definitions
WHERE dimension <> '词汇属性'
GROUP BY dimension;

-- Tags: insert roots, then repeatedly insert children whose parent exists.
CREATE TEMP TABLE tag_source AS
SELECT o.*,
       CASE o.dimension
           WHEN '基础类别' THEN 'base' WHEN '文字系统' THEN 'script'
           WHEN '人类语言' THEN 'language' WHEN '词性' THEN 'pos'
           WHEN '词形' THEN 'form' WHEN '实体' THEN 'entity'
           WHEN '词汇构成' THEN 'formation' WHEN '领域' THEN 'domain'
           WHEN '编程语言' THEN 'programming' WHEN '数据格式' THEN 'format'
       END AS dimension_id,
       CASE WHEN o.tag_id = 'language.zh' THEN false ELSE o.assignable END AS assignable_v2,
       CASE WHEN o.tag_id LIKE 'base.%' OR o.tag_id LIKE 'script.%' THEN 'derived'
            WHEN o.tag_id LIKE 'programming.%' OR o.tag_id LIKE 'format.%' THEN 'contextual'
            ELSE 'lexical' END AS evidence_class_v2,
       CASE WHEN o.tag_id LIKE 'language.en%' THEN 'en'
            WHEN o.tag_id LIKE 'language.zh%' THEN 'zh'
            WHEN o.tag_id LIKE 'language.ja%' THEN 'ja'
            WHEN o.tag_id LIKE 'language.ko%' THEN 'ko'
            WHEN o.tag_id LIKE 'programming.%' THEN 'code'
            WHEN o.tag_id LIKE 'format.%' THEN 'json'
            ELSE 'universal' END AS scope_v2
FROM old.tag_definitions AS o
WHERE o.dimension <> '词汇属性';

INSERT INTO tags
SELECT tag_id, label_zh, dimension_id, NULL, assignable_v2,
       evidence_class_v2, scope_v2, definition, definition_version, 2
FROM tag_source
WHERE parent_tag_id IS NULL;

INSERT INTO tags
SELECT tag_id, label_zh, dimension_id, parent_tag_id, assignable_v2,
       evidence_class_v2, scope_v2, definition, definition_version, 2
FROM tag_source
WHERE parent_tag_id IS NOT NULL
  AND parent_tag_id IN (SELECT tag_id FROM tags)
  AND tag_id NOT IN (SELECT tag_id FROM tags);
INSERT INTO tags
SELECT tag_id, label_zh, dimension_id, parent_tag_id, assignable_v2,
       evidence_class_v2, scope_v2, definition, definition_version, 2
FROM tag_source
WHERE parent_tag_id IS NOT NULL
  AND parent_tag_id IN (SELECT tag_id FROM tags)
  AND tag_id NOT IN (SELECT tag_id FROM tags);
INSERT INTO tags
SELECT tag_id, label_zh, dimension_id, parent_tag_id, assignable_v2,
       evidence_class_v2, scope_v2, definition, definition_version, 2
FROM tag_source
WHERE parent_tag_id IS NOT NULL
  AND parent_tag_id IN (SELECT tag_id FROM tags)
  AND tag_id NOT IN (SELECT tag_id FROM tags);
INSERT INTO tags
SELECT tag_id, label_zh, dimension_id, parent_tag_id, assignable_v2,
       evidence_class_v2, scope_v2, definition, definition_version, 2
FROM tag_source
WHERE parent_tag_id IS NOT NULL
  AND parent_tag_id IN (SELECT tag_id FROM tags)
  AND tag_id NOT IN (SELECT tag_id FROM tags);
INSERT INTO tags
SELECT tag_id, label_zh, dimension_id, parent_tag_id, assignable_v2,
       evidence_class_v2, scope_v2, definition, definition_version, 2
FROM tag_source
WHERE parent_tag_id IS NOT NULL
  AND parent_tag_id IN (SELECT tag_id FROM tags)
  AND tag_id NOT IN (SELECT tag_id FROM tags);

-- New tags introduced by the v2 taxonomy.
INSERT INTO tags VALUES
    ('language.zh.undetermined', '中文（简繁未定）', 'language', 'language.zh', true,
     'lexical', 'zh', '简繁写法未能确定的汉语 token', 1, 2),
    ('form.compound_word', '复合词形', 'form', NULL, true,
     'lexical', 'universal', '由两个及以上自由词拼接而成的词形，如 camelCase', 1, 2),
    ('entity.other', '其他专名', 'entity', 'entity', true,
     'lexical', 'universal', '无法细分为人名、地名或机构名的专名', 1, 2);

-- Tokens: the rows are the Qwen4 tokenizer vocabulary; source_rank is the
-- tokenizer rank and token_id equals it for ordinary tokens.
INSERT INTO tokens
SELECT token_id, source_rank, source_revision, token_bytes, token_text, character_classes
FROM old.tokens;

-- Reviews
INSERT INTO token_reviews
SELECT token_id, scope, status, reason FROM (
    SELECT t.token_id, review.scope, review.status, review.reason,
           row_number() OVER (PARTITION BY t.token_id, review.scope) AS rn
    FROM old.tokens AS t, unnest(t.reviews) AS u(review)
) WHERE rn = 1;

