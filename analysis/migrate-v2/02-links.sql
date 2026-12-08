ATTACH 'token-tags.duckdb' AS old (READ_ONLY);
-- Links: structural and semantic fixes
CREATE TEMP TABLE links_v2 (token_id INTEGER, tag_id VARCHAR, PRIMARY KEY (token_id, tag_id));

INSERT INTO links_v2
SELECT o.token_id, o.tag_id
FROM old.token_tags AS o
WHERE o.tag_id <> 'lexical.proper_noun'
  AND o.tag_id NOT LIKE 'programming.%'
  AND NOT (o.tag_id = 'format.json' AND EXISTS (
      SELECT 1 FROM old.token_tags AS e, unnest(e.evidence) AS u(ev)
      WHERE e.token_id = o.token_id AND e.tag_id = 'format.json'
        AND ev.method = 'json_literal'))
  AND NOT (o.tag_id = 'form.word_fragment' AND EXISTS (
      SELECT 1 FROM old.token_tags AS x
      WHERE x.token_id = o.token_id AND x.tag_id = 'form.complete_word'))
  AND NOT (o.tag_id = 'pos.verb' AND EXISTS (
      SELECT 1 FROM old.token_tags AS x
      WHERE x.token_id = o.token_id AND x.tag_id = 'language.ja')
      AND EXISTS (
      SELECT 1 FROM old.token_tags AS x
      WHERE x.token_id = o.token_id AND x.tag_id = 'pos.noun'))
  AND NOT (o.tag_id = 'language.ja' AND NOT EXISTS (
      SELECT 1 FROM old.token_tags AS x
      WHERE x.token_id = o.token_id
        AND x.tag_id IN ('script.hiragana', 'script.katakana', 'script.han')))
  AND NOT (o.tag_id LIKE 'language.en.length.%' AND EXISTS (
      SELECT 1 FROM old.token_tags AS e, unnest(e.evidence) AS u(ev)
      WHERE e.token_id = o.token_id AND e.tag_id = o.tag_id
        AND ev.method = 'english_camel_case_word_count'));

DELETE FROM links_v2
WHERE tag_id LIKE 'pos.%' AND NOT EXISTS (
    SELECT 1 FROM links_v2 AS x
    WHERE x.token_id = links_v2.token_id AND x.tag_id LIKE 'language.%');
DELETE FROM links_v2
WHERE tag_id = 'form.complete_word' AND NOT EXISTS (
    SELECT 1 FROM links_v2 AS x
    WHERE x.token_id = links_v2.token_id AND x.tag_id LIKE 'language.%');

UPDATE links_v2 SET tag_id = 'language.zh.undetermined'
WHERE tag_id = 'language.zh' AND NOT EXISTS (
    SELECT 1 FROM links_v2 AS x
    WHERE x.token_id = links_v2.token_id
      AND x.tag_id IN ('language.zh.hans', 'language.zh.hant', 'language.zh.shared'));
DELETE FROM links_v2 WHERE tag_id = 'language.zh';

INSERT INTO links_v2
SELECT DISTINCT o.token_id, 'language.ko'
FROM old.token_tags AS o
WHERE o.tag_id LIKE 'language.ko.length.%'
  AND NOT EXISTS (
      SELECT 1 FROM links_v2 AS x
      WHERE x.token_id = o.token_id AND x.tag_id = 'language.ko');
INSERT INTO links_v2
SELECT DISTINCT o.token_id, 'language.ja'
FROM old.token_tags AS o
WHERE o.tag_id LIKE 'language.ja.length.%'
  AND NOT EXISTS (
      SELECT 1 FROM links_v2 AS x
      WHERE x.token_id = o.token_id AND x.tag_id = 'language.ja');
INSERT INTO links_v2
SELECT DISTINCT o.token_id, 'form.compound_word'
FROM old.token_tags AS o, unnest(o.evidence) AS u(ev)
WHERE o.tag_id LIKE 'language.en.length.%'
  AND ev.method = 'english_camel_case_word_count'
  AND NOT EXISTS (
      SELECT 1 FROM links_v2 AS x
      WHERE x.token_id = o.token_id AND x.tag_id = 'form.compound_word');

INSERT INTO token_tags SELECT token_id, tag_id FROM links_v2;

