-- ASCII table classes and whitespace-variant tags (derived attributes).

INSERT INTO dimensions VALUES ('ascii', 'ASCII', 'ASCII 字符表分类', 4);

INSERT INTO tags VALUES
    ('ascii', 'ASCII', 'ascii', NULL, false, 'derived', 'universal',
     'ASCII 字符表的筛选分组', 1, 4);

INSERT INTO tags VALUES
    ('ascii.control', '控制字符', 'ascii', 'ascii', true, 'derived', 'universal',
     'token 是单个 ASCII 控制字符 0x00–0x1F 或 0x7F', 1, 4),
    ('ascii.space', '空格', 'ascii', 'ascii', true, 'derived', 'universal',
     'token 是单个 ASCII 空格 0x20', 1, 4),
    ('ascii.punctuation', 'ASCII 标点', 'ascii', 'ascii', true, 'derived', 'universal',
     'token 是单个 ASCII 标点字符', 1, 4),
    ('ascii.digit', 'ASCII 数字', 'ascii', 'ascii', true, 'derived', 'universal',
     'token 是单个 ASCII 数字 0–9', 1, 4),
    ('ascii.uppercase', 'ASCII 大写字母', 'ascii', 'ascii', true, 'derived', 'universal',
     'token 是单个 ASCII 大写字母 A–Z', 1, 4),
    ('ascii.lowercase', 'ASCII 小写字母', 'ascii', 'ascii', true, 'derived', 'universal',
     'token 是单个 ASCII 小写字母 a–z', 1, 4),
    ('ascii.whitespace', 'ASCII 空白', 'ascii', 'ascii', true, 'derived', 'universal',
     'token 是单个 ASCII 空白字符', 1, 4),
    ('ascii.printable', 'ASCII 可打印', 'ascii', 'ascii', true, 'derived', 'universal',
     'token 是单个 ASCII 可打印字符 0x20–0x7E', 1, 4),
    ('ascii.letter', 'ASCII 字母', 'ascii', 'ascii', true, 'derived', 'universal',
     'token 是单个 ASCII 大写或小写字母', 1, 4),
    ('ascii.alphanumeric', 'ASCII 字母数字', 'ascii', 'ascii', true, 'derived', 'universal',
     'token 是单个 ASCII 字母或数字', 1, 4),
    ('ascii.hex_digit', 'ASCII 十六进制数字', 'ascii', 'ascii', true, 'derived', 'universal',
     'token 是单个 ASCII 十六进制数字 0–9、A–F 或 a–f', 1, 4);

INSERT INTO tags VALUES
    ('form.leading_space', '前导空白', 'form', NULL, true, 'derived', 'universal',
     'token 文本以一个或多个空白字符开头，且去除前导空白后非空', 1, 4),
    ('form.trailing_space', '尾随空白', 'form', NULL, true, 'derived', 'universal',
     'token 文本以一个或多个空白字符结尾，且去除尾随空白后非空', 1, 4);

-- ASCII atomic classes
INSERT OR IGNORE INTO token_tags
SELECT token_id, 'ascii.control' FROM tokens
WHERE token_text IS NOT NULL AND length(token_text) = 1 AND unicode(token_text) < 128 AND regexp_matches(token_text, '[[:cntrl:]]');
INSERT OR IGNORE INTO token_tags
SELECT token_id, 'ascii.space' FROM tokens
WHERE token_text IS NOT NULL AND length(token_text) = 1 AND unicode(token_text) < 128 AND strpos(token_text, ' ') > 0;
INSERT OR IGNORE INTO token_tags
SELECT token_id, 'ascii.punctuation' FROM tokens
WHERE token_text IS NOT NULL AND length(token_text) = 1 AND unicode(token_text) < 128 AND regexp_matches(token_text, '[[:punct:]]');
INSERT OR IGNORE INTO token_tags
SELECT token_id, 'ascii.digit' FROM tokens
WHERE token_text IS NOT NULL AND length(token_text) = 1 AND unicode(token_text) < 128 AND regexp_matches(token_text, '[[:digit:]]');
INSERT OR IGNORE INTO token_tags
SELECT token_id, 'ascii.uppercase' FROM tokens
WHERE token_text IS NOT NULL AND length(token_text) = 1 AND unicode(token_text) < 128 AND regexp_matches(token_text, '[[:upper:]]');
INSERT OR IGNORE INTO token_tags
SELECT token_id, 'ascii.lowercase' FROM tokens
WHERE token_text IS NOT NULL AND length(token_text) = 1 AND unicode(token_text) < 128 AND regexp_matches(token_text, '[[:lower:]]');

-- ASCII derived classes
INSERT OR IGNORE INTO token_tags
SELECT token_id, 'ascii.whitespace' FROM tokens
WHERE token_text IS NOT NULL AND length(token_text) = 1 AND unicode(token_text) < 128 AND regexp_matches(token_text, '[[:space:]]');
INSERT OR IGNORE INTO token_tags
SELECT token_id, 'ascii.printable' FROM tokens
WHERE token_text IS NOT NULL AND length(token_text) = 1 AND unicode(token_text) < 128 AND regexp_matches(token_text, '[[:print:]]');
INSERT OR IGNORE INTO token_tags
SELECT token_id, 'ascii.letter' FROM tokens
WHERE token_text IS NOT NULL AND length(token_text) = 1 AND unicode(token_text) < 128 AND regexp_matches(token_text, '[[:alpha:]]');
INSERT OR IGNORE INTO token_tags
SELECT token_id, 'ascii.alphanumeric' FROM tokens
WHERE token_text IS NOT NULL AND length(token_text) = 1 AND unicode(token_text) < 128 AND regexp_matches(token_text, '[[:alnum:]]');
INSERT OR IGNORE INTO token_tags
SELECT token_id, 'ascii.hex_digit' FROM tokens
WHERE token_text IS NOT NULL AND length(token_text) = 1 AND unicode(token_text) < 128 AND regexp_matches(token_text, '[[:xdigit:]]');

-- Whitespace variants with a non-empty canonical token
INSERT OR IGNORE INTO token_tags
SELECT t.token_id, 'form.leading_space'
FROM tokens AS t
WHERE t.token_text IS NOT NULL
  AND regexp_matches(t.token_text, '^\s')
  AND regexp_replace(t.token_text, '^\s+', '') <> '';

INSERT OR IGNORE INTO token_tags
SELECT t.token_id, 'form.trailing_space'
FROM tokens AS t
WHERE t.token_text IS NOT NULL
  AND regexp_matches(t.token_text, '\s$')
  AND regexp_replace(t.token_text, '\s+$', '') <> '';

UPDATE meta SET value = '4' WHERE key = 'catalog_version';
