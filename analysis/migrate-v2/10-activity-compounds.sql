-- Third compound round: activity/field prefix + organization suffix noun compounds.
-- Structural compound only: no entity tags without a name registry.

CREATE TEMP VIEW mig_norm AS
SELECT token_id,
       regexp_replace(regexp_replace(token_text, '^\s+', ''), '\s+$', '') AS text
FROM tokens WHERE token_text IS NOT NULL;

CREATE TEMP TABLE activity_prefixes(text VARCHAR);
INSERT INTO activity_prefixes VALUES
    ('发展'), ('管理'), ('经营'), ('投资'), ('建设'), ('成立'), ('建立'),
    ('服务'), ('科技'), ('教育'), ('医疗'), ('文化'), ('交通'), ('能源'),
    ('金融'), ('贸易'), ('制造'), ('物流'), ('信息'), ('网络'), ('研究'),
    ('设计'), ('咨询'), ('培训'), ('旅游'), ('酒店'), ('房地产'), ('汽车'),
    ('电子'), ('机械'), ('化工'), ('医药'), ('食品'), ('农业'), ('林业'),
    ('水利'), ('电力'), ('环保'), ('安全'), ('质量'), ('检测'), ('认证'),
    ('工程'), ('技术');

CREATE TEMP TABLE activity_candidates AS
SELECT DISTINCT f.token_id, p.token_id AS prefix_id, s.token_id AS suffix_id,
       pp.text AS prefix, sn.text AS suffix, cs.kind
FROM mig_norm f
JOIN activity_prefixes pp ON starts_with(f.text, pp.text) AND length(f.text) > length(pp.text)
JOIN mig_norm pn ON pn.text = pp.text
JOIN tokens p ON p.token_id = pn.token_id
JOIN compound_suffixes cs ON true
JOIN tokens s ON s.token_id = cs.suffix_token_id
JOIN mig_norm sn ON sn.token_id = s.token_id
WHERE f.text = pp.text || sn.text
  AND cs.kind LIKE 'org.%'
  AND NOT EXISTS (SELECT 1 FROM token_tags x WHERE x.token_id = f.token_id AND x.tag_id = 'form.complete_word')
  AND NOT EXISTS (SELECT 1 FROM token_tags x WHERE x.token_id = f.token_id AND x.tag_id LIKE 'pos.%')
  AND NOT EXISTS (SELECT 1 FROM token_tags x WHERE x.token_id = f.token_id AND x.tag_id LIKE 'entity.%')
  AND NOT EXISTS (SELECT 1 FROM token_tags x WHERE x.token_id = f.token_id AND x.tag_id LIKE 'formation.phrase.%')
  AND NOT EXISTS (SELECT 1 FROM token_tags x WHERE x.token_id = f.token_id
                  AND x.tag_id IN ('formation.compound', 'formation.compound.noun'));

INSERT OR IGNORE INTO token_tags
SELECT token_id, 'formation.compound' FROM activity_candidates
UNION ALL
SELECT token_id, 'formation.compound.noun' FROM activity_candidates;

INSERT OR IGNORE INTO token_compounds
SELECT token_id, prefix_id, 'prefix' FROM activity_candidates
UNION ALL
SELECT token_id, suffix_id, 'suffix' FROM activity_candidates;

INSERT OR IGNORE INTO tag_evidence
SELECT c.token_id, ft.tag_id,
       'rule:activity-compound', 'rule:activity-compound', c.prefix,
       'activity_compound', 'universal',
       json_object('prefix', c.prefix, 'suffix', c.suffix, 'kind', c.kind)
FROM activity_candidates c
CROSS JOIN (VALUES ('formation.compound'), ('formation.compound.noun')) ft(tag_id);
