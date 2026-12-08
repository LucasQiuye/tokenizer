-- Second phrase round: verb and adjective phrases with a lexical stoplist.

CREATE TEMP VIEW mig_norm AS
SELECT token_id,
       regexp_replace(regexp_replace(token_text, '^\s+', ''), '\s+$', '') AS text
FROM tokens WHERE token_text IS NOT NULL;

CREATE TEMP TABLE phrase2_prefixes(text VARCHAR, kind VARCHAR);
INSERT INTO phrase2_prefixes VALUES
    ('去','verbal'), ('上','verbal'), ('下','verbal'), ('来','verbal'), ('回','verbal'),
    ('到','verbal'), ('进','verbal'), ('出','verbal'), ('坐','verbal'), ('走','verbal'),
    ('逛','verbal'), ('参观','verbal'), ('访问','verbal'), ('离开','verbal'), ('经过','verbal'),
    ('住在','verbal'), ('位于','verbal'), ('属于','verbal'), ('成为','verbal'), ('参加','verbal'),
    ('举行','verbal'), ('召开','verbal'),
    ('进入','verbal'),
    ('前往','verbal'), ('抵达','verbal'), ('到达','verbal'),
    ('大','adjectival'), ('小','adjectival'), ('新','adjectival'), ('老','adjectival'),
    ('好','adjectival'), ('坏','adjectival'), ('高','adjectival'), ('低','adjectival'),
    ('长','adjectival'), ('短','adjectival'), ('多','adjectival'), ('少','adjectival'),
    ('国际','adjectival'), ('国内','adjectival'), ('本地','adjectival'), ('外国','adjectival'),
    ('大型','adjectival'), ('小型','adjectival'), ('重点','adjectival'), ('普通','adjectival'),
    ('著名','adjectival'), ('公立','adjectival'), ('私立','adjectival');

CREATE TEMP TABLE phrase2_stoplist(text VARCHAR);
INSERT INTO phrase2_stoplist VALUES
    ('上街'), ('上路'), ('下乡'), ('出局'), ('出路'), ('出道'), ('坐镇'), ('逛街'),
    ('上学'), ('上班'), ('下班'), ('回家'), ('出国'), ('回国'), ('开学'),
    ('大厅'), ('大街'), ('大院'), ('小区'), ('小镇'), ('老乡'), ('老区'), ('老店'),
    ('老街'), ('新区'), ('新村'), ('新路'), ('新乡'), ('大公司'), ('大企业'), ('小企业'), ('回道');

CREATE TEMP TABLE phrase2_candidates AS
SELECT DISTINCT f.token_id, p.token_id AS prefix_id, s.token_id AS suffix_id, pp.kind
FROM mig_norm f
JOIN phrase2_prefixes pp ON starts_with(f.text, pp.text) AND length(f.text) > length(pp.text)
JOIN mig_norm pn ON pn.text = pp.text
JOIN tokens p ON p.token_id = pn.token_id
JOIN compound_suffixes cs ON true
JOIN tokens s ON s.token_id = cs.suffix_token_id
JOIN mig_norm sn ON sn.token_id = s.token_id
WHERE f.text = pp.text || sn.text
  AND ((pp.kind = 'verbal' AND (cs.kind LIKE 'org.%' OR cs.kind = 'place.street'))
       OR (pp.kind = 'adjectival' AND cs.kind LIKE 'org.%'))
  AND NOT EXISTS (SELECT 1 FROM token_tags x WHERE x.token_id = f.token_id
                  AND x.tag_id LIKE 'formation.phrase.%')
  AND NOT EXISTS (SELECT 1 FROM token_tags x WHERE x.token_id = f.token_id AND x.tag_id = 'form.complete_word')
  AND NOT EXISTS (SELECT 1 FROM token_tags x WHERE x.token_id = f.token_id AND x.tag_id LIKE 'pos.%')
  AND NOT EXISTS (SELECT 1 FROM token_tags x WHERE x.token_id = f.token_id AND x.tag_id LIKE 'entity.%')
  AND NOT EXISTS (SELECT 1 FROM token_tags x WHERE x.token_id = f.token_id
                  AND x.tag_id IN ('formation.compound', 'formation.compound.noun'))
  AND NOT EXISTS (SELECT 1 FROM phrase2_stoplist sp WHERE sp.text = f.text);

INSERT OR IGNORE INTO token_tags
SELECT token_id, 'formation.phrase.' || kind FROM phrase2_candidates;

INSERT OR IGNORE INTO token_compounds
SELECT token_id, prefix_id, 'prefix' FROM phrase2_candidates
UNION ALL
SELECT token_id, suffix_id, 'suffix' FROM phrase2_candidates;

INSERT OR IGNORE INTO tag_evidence
SELECT pc.token_id, 'formation.phrase.' || pc.kind,
       'rule:phrase-pattern:' || pc.kind, 'rule:phrase-pattern', p.token_text,
       'phrase_pattern', 'zh', json_object('kind', pc.kind, 'prefix', p.token_text)
FROM phrase2_candidates pc JOIN tokens p ON p.token_id = pc.prefix_id;
