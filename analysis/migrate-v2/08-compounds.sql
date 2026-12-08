-- Compound suffix classifiers, decomposition links, and first-round phrase tags.

INSERT INTO tags VALUES
    ('formation.suffix', '后缀分类', 'formation', NULL, false, 'lexical', 'universal',
     '复合词后缀分类器', 1, 5);
INSERT INTO tags VALUES
    ('formation.suffix.place.province', '省级后缀', 'formation', 'formation.suffix', true, 'lexical', 'universal', '省、自治区等', 1, 5),
    ('formation.suffix.place.city', '市级后缀', 'formation', 'formation.suffix', true, 'lexical', 'universal', '市、州、盟等', 1, 5),
    ('formation.suffix.place.county', '县级后缀', 'formation', 'formation.suffix', true, 'lexical', 'universal', '县、区、旗等', 1, 5),
    ('formation.suffix.place.town', '乡镇后缀', 'formation', 'formation.suffix', true, 'lexical', 'universal', '镇、乡等', 1, 5),
    ('formation.suffix.place.village', '村级后缀', 'formation', 'formation.suffix', true, 'lexical', 'universal', '村等', 1, 5),
    ('formation.suffix.place.street', '道路后缀', 'formation', 'formation.suffix', true, 'lexical', 'universal', '路、街、道、巷、弄、胡同等', 1, 5),
    ('formation.suffix.org.university', '高校后缀', 'formation', 'formation.suffix', true, 'lexical', 'universal', '大学、学院', 1, 5),
    ('formation.suffix.org.school', '学校后缀', 'formation', 'formation.suffix', true, 'lexical', 'universal', '学校、中学、小学、幼儿园', 1, 5),
    ('formation.suffix.org.company', '公司后缀', 'formation', 'formation.suffix', true, 'lexical', 'universal', '公司、集团、企业、工厂', 1, 5),
    ('formation.suffix.org.hospital', '医院后缀', 'formation', 'formation.suffix', true, 'lexical', 'universal', '医院、卫生院、诊所', 1, 5),
    ('formation.suffix.org.government', '机关后缀', 'formation', 'formation.suffix', true, 'lexical', 'universal', '政府、局、厅、部、委、机关、法院等', 1, 5),
    ('formation.suffix.org.research', '研究机构后缀', 'formation', 'formation.suffix', true, 'lexical', 'universal', '中心、研究院、研究所、实验室、基地', 1, 5);

INSERT INTO tags VALUES
    ('formation.phrase', '短语', 'formation', NULL, false, 'contextual', 'zh',
     '句法短语，不是词汇化复合词', 1, 5);
INSERT INTO tags VALUES
    ('formation.phrase.prepositional', '介词短语', 'formation', 'formation.phrase', true, 'contextual', 'zh', '介词 + 名词性成分', 1, 5),
    ('formation.phrase.verbal', '动词短语', 'formation', 'formation.phrase', true, 'contextual', 'zh', '动词 + 名词性成分', 1, 5),
    ('formation.phrase.determiner', '限定/代词短语', 'formation', 'formation.phrase', true, 'contextual', 'zh', '限定词/代词 + 名词性成分', 1, 5),
    ('formation.phrase.conjunctive', '连词短语', 'formation', 'formation.phrase', true, 'contextual', 'zh', '连词 + 名词性成分', 1, 5),
    ('formation.phrase.functional', '功能词短语', 'formation', 'formation.phrase', true, 'contextual', 'zh', '功能词 + 名词性成分', 1, 5),
    ('formation.phrase.adjectival', '形容词短语', 'formation', 'formation.phrase', true, 'contextual', 'zh', '形容词 + 名词性成分', 1, 5);

INSERT INTO tags VALUES
    ('entity.place.admin.town_level', '乡镇级区划', 'entity', 'entity.place.admin', true, 'lexical', 'universal', '镇、乡级行政区划', 1, 5),
    ('entity.place.admin.village_level', '村级区划', 'entity', 'entity.place.admin', true, 'lexical', 'universal', '村级行政区划', 1, 5),
    ('entity.place.street', '道路名', 'entity', 'entity.place', true, 'lexical', 'universal', '路、街、道、巷等道路名', 1, 5),
    ('entity.organization.school', '学校名', 'entity', 'entity.organization.education', true, 'lexical', 'universal', '中小学、幼儿园等学校名', 1, 5),
    ('entity.organization.company', '公司名', 'entity', 'entity.organization', true, 'lexical', 'universal', '公司、集团、企业、工厂名', 1, 5),
    ('entity.organization.hospital', '医院名', 'entity', 'entity.organization', true, 'lexical', 'universal', '医院、卫生院、诊所名', 1, 5),
    ('entity.organization.government', '政府机关名', 'entity', 'entity.organization', true, 'lexical', 'universal', '政府、局、厅、部、委、法院等', 1, 5),
    ('entity.organization.research', '研究机构名', 'entity', 'entity.organization', true, 'lexical', 'universal', '研究院、研究所、实验室、中心等', 1, 5);

CREATE TEMP VIEW mig_norm AS
SELECT token_id,
       regexp_replace(regexp_replace(token_text, '^\s+', ''), '\s+$', '') AS text
FROM tokens WHERE token_text IS NOT NULL;

CREATE TEMP TABLE suffix_values(text VARCHAR, kind VARCHAR, level VARCHAR);
INSERT INTO suffix_values VALUES
    ('省','place.province','province'), ('市','place.city','city'),
    ('州','place.city','city'), ('盟','place.city','city'),
    ('区','place.county','county'), ('县','place.county','county'), ('旗','place.county','county'),
    ('镇','place.town','town'), ('乡','place.town','town'), ('村','place.village','village'),
    ('路','place.street',NULL), ('街','place.street',NULL), ('道','place.street',NULL),
    ('巷','place.street',NULL), ('弄','place.street',NULL), ('胡同','place.street',NULL),
    ('大学','org.university',NULL), ('学院','org.university',NULL),
    ('学校','org.school',NULL), ('中学','org.school',NULL), ('小学','org.school',NULL), ('幼儿园','org.school',NULL),
    ('公司','org.company',NULL), ('集团','org.company',NULL), ('企业','org.company',NULL), ('工厂','org.company',NULL),
    ('医院','org.hospital',NULL), ('卫生院','org.hospital',NULL), ('诊所','org.hospital',NULL),
    ('政府','org.government',NULL), ('法院','org.government',NULL), ('检察院','org.government',NULL),
    ('公安局','org.government',NULL), ('派出所','org.government',NULL),
    ('局','org.government',NULL), ('厅','org.government',NULL), ('部','org.government',NULL),
    ('委','org.government',NULL), ('机关','org.government',NULL),
    ('中心','org.research',NULL), ('研究院','org.research',NULL), ('研究所','org.research',NULL),
    ('实验室','org.research',NULL), ('基地','org.research',NULL);

INSERT INTO compound_suffixes
SELECT n.token_id, v.kind, v.level
FROM suffix_values v JOIN mig_norm n ON n.text = v.text;

INSERT OR IGNORE INTO token_tags
SELECT suffix_token_id, 'formation.suffix.' || kind FROM compound_suffixes;

INSERT OR IGNORE INTO tag_evidence
SELECT suffix_token_id, 'formation.suffix.' || kind,
       'rule:suffix-classifier', 'rule:suffix-classifier', kind,
       'suffix_classifier', 'universal',
       json_object('kind', kind, 'level', level)
FROM compound_suffixes;

-- Existing admin/university names get decomposition and formation tags.
CREATE TEMP TABLE compound_names AS
SELECT DISTINCT e.token_id, p.token_id AS prefix_id, s.token_id AS suffix_id, cs.kind
FROM token_tags e
JOIN mig_norm f ON f.token_id = e.token_id
JOIN compound_suffixes cs ON true
JOIN tokens s ON s.token_id = cs.suffix_token_id
JOIN mig_norm sn ON sn.token_id = s.token_id
JOIN tokens p ON p.token_id <> f.token_id
JOIN mig_norm pn ON pn.token_id = p.token_id
WHERE (e.tag_id LIKE 'entity.place.admin.%' OR e.tag_id = 'entity.organization.university')
  AND length(f.text) > length(sn.text)
  AND right(f.text, length(sn.text)) = sn.text
  AND pn.text = left(f.text, length(f.text) - length(sn.text));

INSERT OR IGNORE INTO token_compounds
SELECT token_id, prefix_id, 'prefix' FROM compound_names
UNION ALL
SELECT token_id, suffix_id, 'suffix' FROM compound_names;

INSERT OR IGNORE INTO token_tags
SELECT token_id, 'formation.compound' FROM compound_names
UNION ALL
SELECT token_id, 'formation.compound.noun' FROM compound_names;

INSERT OR IGNORE INTO tag_evidence
SELECT cn.token_id, ft.tag_id, e.source_id, e.source, e.locator, e.method, e.scope, e.details
FROM compound_names cn
JOIN token_tags et ON et.token_id = cn.token_id
JOIN tag_evidence e ON e.token_id = cn.token_id AND e.tag_id = et.tag_id
JOIN (VALUES ('formation.compound'), ('formation.compound.noun')) ft(tag_id) ON true
WHERE et.tag_id LIKE 'entity.%';

-- First phrase round: preposition, determiner/pronoun, conjunction.
CREATE TEMP TABLE phrase_prefixes(text VARCHAR, kind VARCHAR);
INSERT INTO phrase_prefixes VALUES
    ('在','prepositional'), ('于','prepositional'), ('从','prepositional'), ('到','prepositional'),
    ('向','prepositional'), ('往','prepositional'), ('对','prepositional'), ('为','prepositional'),
    ('给','prepositional'), ('跟','prepositional'), ('由','prepositional'), ('被','prepositional'),
    ('把','prepositional'), ('将','prepositional'), ('用','prepositional'), ('以','prepositional'),
    ('因','prepositional'), ('关于','prepositional'), ('对于','prepositional'), ('根据','prepositional'),
    ('通过','prepositional'), ('按照','prepositional'), ('随着','prepositional'), ('沿着','prepositional'), ('朝','prepositional'),
    ('这','determiner'), ('那','determiner'), ('该','determiner'), ('本','determiner'),
    ('我','determiner'), ('你','determiner'), ('他','determiner'), ('她','determiner'), ('它','determiner'),
    ('我们','determiner'), ('你们','determiner'), ('他们','determiner'), ('她们','determiner'), ('它们','determiner'),
    ('其','determiner'), ('此','determiner'), ('每','determiner'), ('各','determiner'), ('某','determiner'),
    ('所有','determiner'), ('全体','determiner'), ('一家','determiner'), ('两家','determiner'),
    ('一所','determiner'), ('两所','determiner'),
    ('和','conjunctive'), ('与','conjunctive'), ('及','conjunctive'), ('以及','conjunctive'),
    ('或','conjunctive'), ('或者','conjunctive'), ('但','conjunctive'), ('但是','conjunctive'),
    ('而','conjunctive'), ('而且','conjunctive'), ('因为','conjunctive'), ('所以','conjunctive'),
    ('如果','conjunctive'), ('虽然','conjunctive');

CREATE TEMP TABLE phrase_stoplist(text VARCHAR);
INSERT INTO phrase_stoplist VALUES ('他乡'), ('其道');

CREATE TEMP TABLE phrase_candidates AS
SELECT DISTINCT f.token_id, p.token_id AS prefix_id, s.token_id AS suffix_id, pp.kind
FROM mig_norm f
JOIN phrase_prefixes pp ON starts_with(f.text, pp.text) AND length(f.text) > length(pp.text)
JOIN mig_norm pn ON pn.text = pp.text
JOIN tokens p ON p.token_id = pn.token_id
JOIN compound_suffixes cs ON true
JOIN tokens s ON s.token_id = cs.suffix_token_id
JOIN mig_norm sn ON sn.token_id = s.token_id
WHERE f.text = pp.text || sn.text
  AND (pp.kind <> 'prepositional' OR cs.kind LIKE 'org.%' OR cs.kind = 'place.street')
  AND (pp.kind <> 'conjunctive' OR cs.kind LIKE 'org.%')
  AND NOT EXISTS (SELECT 1 FROM token_tags x WHERE x.token_id = f.token_id AND x.tag_id = 'form.complete_word')
  AND NOT EXISTS (SELECT 1 FROM token_tags x WHERE x.token_id = f.token_id AND x.tag_id LIKE 'pos.%')
  AND NOT EXISTS (SELECT 1 FROM token_tags x WHERE x.token_id = f.token_id AND x.tag_id LIKE 'entity.%')
  AND NOT EXISTS (SELECT 1 FROM token_tags x WHERE x.token_id = f.token_id
                  AND x.tag_id IN ('formation.compound', 'formation.compound.noun'))
  AND NOT EXISTS (SELECT 1 FROM phrase_stoplist sp WHERE sp.text = f.text);

INSERT OR IGNORE INTO token_tags
SELECT token_id, 'formation.phrase.' || kind FROM phrase_candidates;

INSERT OR IGNORE INTO token_compounds
SELECT token_id, prefix_id, 'prefix' FROM phrase_candidates
UNION ALL
SELECT token_id, suffix_id, 'suffix' FROM phrase_candidates;

INSERT OR IGNORE INTO tag_evidence
SELECT pc.token_id, 'formation.phrase.' || pc.kind,
       'rule:phrase-pattern:' || pc.kind, 'rule:phrase-pattern', p.token_text,
       'phrase_pattern', 'zh', json_object('kind', pc.kind, 'prefix', p.token_text)
FROM phrase_candidates pc JOIN tokens p ON p.token_id = pc.prefix_id;

UPDATE meta SET value = '5' WHERE key = 'catalog_version';
