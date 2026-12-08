-- v1 tag catalog. The v2 catalog is produced by analysis/migrate-v2/01-base.sql.
CREATE TABLE IF NOT EXISTS tag_definitions (
    tag_id VARCHAR PRIMARY KEY,
    label_zh VARCHAR NOT NULL,
    dimension VARCHAR NOT NULL,
    parent_tag_id VARCHAR,
    assignable BOOLEAN NOT NULL,
    definition VARCHAR NOT NULL,
    definition_version INTEGER NOT NULL DEFAULT 1
);

INSERT INTO tag_definitions
    (tag_id, label_zh, dimension, parent_tag_id, assignable, definition)
VALUES
    ('base.byte_fragment', '字节片段', '基础类别', NULL, true, '原始字节无法独立通过严格 UTF-8 解码'),
    ('base.combining_mark', '组合标记', '基础类别', NULL, true, '全部字符属于 Unicode 标记类'),
    ('base.han_ideograph', '汉字', '基础类别', NULL, true, '全部字符是 CJK 统一或兼容表意文字，或〇'),
    ('base.letter', '其他字母', '基础类别', NULL, true, '全部字符属于 Unicode 字母类且未归为汉字'),
    ('base.mixed', '混合文本', '基础类别', NULL, true, '包含两个或更多字符类别，含边界空白'),
    ('base.number', '数字类字符', '基础类别', NULL, true, '全部字符属于数字类，〇按汉字规则处理'),
    ('base.other', '其他字符', '基础类别', NULL, true, '全部字符落在其余类别，如部分控制字符'),
    ('base.punctuation', '标点', '基础类别', NULL, true, '全部字符属于 Unicode 标点类'),
    ('base.special_named', '已命名特殊 token', '基础类别', NULL, true, '上游 tokenizer 配置中有显式名称的特殊 ID'),
    ('base.special_reserved', '特殊保留槽', '基础类别', NULL, true, '上游实现保留区间内未配置名称的 ID'),
    ('base.symbol', '符号', '基础类别', NULL, true, '全部字符属于 Unicode 符号类'),
    ('base.whitespace', '空白', '基础类别', NULL, true, '全部字符满足 Python 的空白字符判定'),
    ('language', '人类语言', '人类语言', NULL, false, '按语种归类的筛选分组'),
    ('language.zh', '中文', '人类语言', 'language', true, '字典或语料支持整个 token 的中文用法'),
    ('language.zh.hans', '简体中文', '人类语言', 'language.zh', true, '有证据的中文用法符合简体写法'),
    ('language.zh.hant', '繁体中文', '人类语言', 'language.zh', true, '有证据的中文用法符合繁体写法'),
    ('language.zh.shared', '简繁共用', '人类语言', 'language.zh', true, '简体与繁体均有证据支持同一写法'),
    ('language.en', '英文', '人类语言', 'language', true, '英文词典或语料支持整个 token 的英文用法'),
    ('programming', '编程语言', '编程语言', NULL, false, '按编程语言归类的筛选分组'),
    ('programming.c', 'C', '编程语言', 'programming', true, 'C 语法或带语种标识的代码语料支持'),
    ('programming.cpp', 'C++', '编程语言', 'programming', true, 'C++ 语法或带语种标识的代码语料支持'),
    ('programming.rust', 'Rust', '编程语言', 'programming', true, 'Rust 语法或带语种标识的代码语料支持'),
    ('programming.typescript', 'TypeScript', '编程语言', 'programming', true, 'TypeScript 语法或带语种标识的代码语料支持'),
    ('format', '数据格式', '数据格式', NULL, false, '按数据格式归类的筛选分组'),
    ('format.json', 'JSON', '数据格式', 'format', true, 'JSON 语法或有标注的结构上下文支持'),
    ('entity', '实体', '实体', NULL, false, '实体标签的筛选分组'),
    ('entity.place', '地名', '实体', 'entity', true, '整个 token 可指称一个地理实体'),
    ('entity.place.admin', '行政区划', '实体', 'entity.place', true, '官方名录支持行政区划用法，级别可另行细分'),
    ('entity.place.admin.province_level', '省级区划', '实体', 'entity.place.admin', true, '名录或已核对用法支持省级行政区划'),
    ('entity.place.admin.city_level', '地市级区划', '实体', 'entity.place.admin', true, '名录或已核对用法支持地市级行政区划'),
    ('entity.place.admin.county_level', '区县级区划', '实体', 'entity.place.admin', true, '名录或已核对用法支持区县级行政区划'),
    ('entity.person', '人名', '实体', 'entity', true, '名录或上下文支持完整人名用法'),
    ('entity.organization', '机构名', '实体', 'entity', true, '有来源支持整个 token 为机构名称'),
    ('entity.organization.education', '教育机构名', '实体', 'entity.organization', true, '有来源支持所指机构以教育为主要职能'),
    ('entity.organization.university', '大学名', '实体', 'entity.organization.education', true, '高校名录或校方资料支持完整大学名称'),
    ('domain.politics', '政治词汇', '领域', NULL, true, '领域词表或上下文支持政治领域的用法'),
    ('lexical.proper_noun', '专有名词', '词汇属性', NULL, true, '有证据支持 token 作为特定名称的用法'),
    ('form.complete_word', '完整词', '词形', NULL, true, '词典或词法证据支持完整的词汇单位'),
    ('form.word_fragment', '词片段', '词形', NULL, true, '上下文或词法证据支持该 token 是词的一部分'),
    ('formation.compound', '复合词', '词汇构成', NULL, true, '由两个或以上具有词汇意义的成分构成'),
    ('formation.compound.noun', '复合名词', '词汇构成', 'formation.compound', true, '整体具有名词用法的复合词')
ON CONFLICT (tag_id) DO UPDATE SET
    label_zh = excluded.label_zh,
    dimension = excluded.dimension,
    parent_tag_id = excluded.parent_tag_id,
    assignable = excluded.assignable,
    definition = excluded.definition;

CREATE OR REPLACE VIEW tag_coverage AS
WITH RECURSIVE tag_tree(ancestor_id, descendant_id) AS (
    SELECT tag_id, tag_id FROM tag_definitions
    UNION
    SELECT tree.ancestor_id, child.tag_id
    FROM tag_tree AS tree
    JOIN tag_definitions AS child ON child.parent_tag_id = tree.descendant_id
), counts AS (
    SELECT tree.ancestor_id AS tag_id,
           count(DISTINCT hits.token_id) FILTER (WHERE tree.ancestor_id = tree.descendant_id) AS direct_tokens,
           count(DISTINCT hits.token_id) AS expanded_tokens
    FROM tag_tree AS tree
    LEFT JOIN token_tags AS hits ON hits.tag_id = tree.descendant_id
    GROUP BY tree.ancestor_id
)
SELECT definition.*, counts.direct_tokens, counts.expanded_tokens
FROM tag_definitions AS definition
JOIN counts USING (tag_id);
