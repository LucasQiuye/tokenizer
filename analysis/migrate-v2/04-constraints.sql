ATTACH 'token-tags.duckdb' AS old (READ_ONLY);
-- Requirements: one group per tag; multiple members are alternatives.
INSERT OR IGNORE INTO tag_requirements
SELECT tag_id, 1, 'language.en' FROM tags WHERE tag_id LIKE 'language.en.length.%'
UNION ALL
SELECT tag_id, 1, 'language.ja' FROM tags WHERE tag_id LIKE 'language.ja.length.%'
UNION ALL
SELECT tag_id, 1, 'language.ko' FROM tags WHERE tag_id LIKE 'language.ko.length.%'
UNION ALL
SELECT tag_id, 1, required
FROM tags, (VALUES ('language.zh.hans'), ('language.zh.hant'),
                   ('language.zh.shared'), ('language.zh.undetermined')) AS v(required)
WHERE tag_id LIKE 'language.zh.length.%'
UNION ALL
SELECT 'formation.compound.noun', 1, 'formation.compound'
UNION ALL
SELECT 'language.en', 1, 'script.latin'
UNION ALL
SELECT 'language.zh.hans', 1, 'script.han'
UNION ALL
SELECT 'language.zh.hant', 1, 'script.han'
UNION ALL
SELECT 'language.zh.shared', 1, 'script.han'
UNION ALL
SELECT 'language.zh.undetermined', 1, 'script.han'
UNION ALL
SELECT 'language.ja', 1, 'script.hiragana'
UNION ALL
SELECT 'language.ja', 1, 'script.katakana'
UNION ALL
SELECT 'language.ja', 1, 'script.han'
UNION ALL
SELECT 'language.ko', 1, 'script.hangul';

-- Exclusion groups: at most one member per group per token.
INSERT INTO tag_exclusion_groups VALUES
    ('form', '词形互斥'),
    ('zh_variant', '中文变体互斥');
INSERT OR IGNORE INTO tag_exclusion_members VALUES
    ('form', 'form.complete_word'),
    ('form', 'form.compound_word'),
    ('form', 'form.word_fragment'),
    ('zh_variant', 'language.zh.hans'),
    ('zh_variant', 'language.zh.hant'),
    ('zh_variant', 'language.zh.shared'),
    ('zh_variant', 'language.zh.undetermined');

-- Meta
INSERT INTO meta VALUES
    ('schema_version', '2'),
    ('catalog_version', '2'),
    ('source_revision', (SELECT any_value(source_revision) FROM old.tokens)),
    ('source_hashes', '{"tiktoken.model":"0962a705e31bbe4a227efd28017240ad97378a5aeb16ea0fa0b818048dda7315","tokenization_qwen4.py":"ce4252e2cbc736892abbb28b20270c3aa72246c42699367d926de1128e6eaa18","tokenizer_config.json":"905ca410d792e6ac350c8b3047f49ea51ab5e9a2e83f054226a68cf458112d15"}'),
    ('built_at', now()::VARCHAR),
    ('duckdb_version', version());

DETACH old;
CHECKPOINT;
