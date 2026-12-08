-- Derived CJK punctuation tag. It is a derived attribute like ascii.*:
-- no evidence rows, no semantic coverage contribution.
--
-- Tag a token only when its base class is `base.punctuation` and every
-- character belongs to the fixed 41-code-point CJK/fullwidth punctuation set.
-- Fullwidth symbols (＋＜＝＞＾｀｜～￥) and ideographic space are excluded.

INSERT INTO dimensions VALUES
    ('punctuation', '标点', '中文/全角标点派生分类', 10);

INSERT INTO tags VALUES
    ('punctuation.cjk', '中文标点（派生）', 'punctuation', NULL, true,
     'derived', 'universal',
     'token 的每个字符都属于固定 CJK/全角标点码位集合，且 base 为 base.punctuation',
     1, 10);

CREATE TEMP TABLE punct_chars (ch VARCHAR);
INSERT INTO punct_chars VALUES ('。'), ('，'), ('、'), ('；'), ('：'), ('！'), ('？'), ('“'), ('”'), ('‘'), ('’'), ('（'), ('）'), ('【'), ('】'), ('《'), ('》'), ('〈'), ('〉'), ('…'), ('—'), ('·'), ('「'), ('」'), ('『'), ('』'), ('〔'), ('〕'), ('［'), ('］'), ('％'), ('＆'), ('＊'), ('－'), ('／'), ('＠'), ('＿'), ('｡'), ('｢'), ('｣'), ('､');

INSERT INTO token_tags
SELECT t.token_id, 'punctuation.cjk'
FROM tokens t
WHERE t.token_text IS NOT NULL AND length(t.token_text) > 0
  AND EXISTS (SELECT 1 FROM token_tags b
              WHERE b.token_id = t.token_id AND b.tag_id = 'base.punctuation')
  AND list_has_all((SELECT list(ch) FROM punct_chars), string_split(t.token_text, ''));

UPDATE meta SET value = '10' WHERE key = 'catalog_version';
