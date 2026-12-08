-- Government, central-enterprise, and research-institute registry matches.
-- Tags are added only to existing tokenizer tokens; no token is inserted.

CREATE TEMP TABLE organization_matches(
    token_id INTEGER,
    name VARCHAR,
    tag_id VARCHAR,
    source_id VARCHAR,
    source VARCHAR,
    locator VARCHAR
);

INSERT INTO organization_matches VALUES
    (101897, '国务院', 'entity.organization.government', 'registry:gov-cn-state-council', 'https://www.gov.cn/gwyzzjg/index.htm', '国务院组织机构'),
    (131225, '国务院办公厅', 'entity.organization.government', 'registry:gov-cn-state-council', 'https://www.gov.cn/gwyzzjg/index.htm', '国务院组织机构'),
    (118720, '外交部', 'entity.organization.government', 'registry:gov-cn-state-council', 'https://www.gov.cn/gwyzzjg/index.htm', '国务院组织机构'),
    (138815, '国防部', 'entity.organization.government', 'registry:gov-cn-state-council', 'https://www.gov.cn/gwyzzjg/index.htm', '国务院组织机构'),
    (109034, '教育部', 'entity.organization.government', 'registry:gov-cn-state-council', 'https://www.gov.cn/gwyzzjg/index.htm', '国务院组织机构'),
    (134941, '工业和信息化部', 'entity.organization.government', 'registry:gov-cn-state-council', 'https://www.gov.cn/gwyzzjg/index.htm', '国务院组织机构'),
    (118605, '公安部', 'entity.organization.government', 'registry:gov-cn-state-council', 'https://www.gov.cn/gwyzzjg/index.htm', '国务院组织机构'),
    (138924, '民政部', 'entity.organization.government', 'registry:gov-cn-state-council', 'https://www.gov.cn/gwyzzjg/index.htm', '国务院组织机构'),
    (138258, '司法部', 'entity.organization.government', 'registry:gov-cn-state-council', 'https://www.gov.cn/gwyzzjg/index.htm', '国务院组织机构'),
    (112796, '财政部', 'entity.organization.government', 'registry:gov-cn-state-council', 'https://www.gov.cn/gwyzzjg/index.htm', '国务院组织机构'),
    (138617, '交通运输部', 'entity.organization.government', 'registry:gov-cn-state-council', 'https://www.gov.cn/gwyzzjg/index.htm', '国务院组织机构'),
    (139268, '农业农村部', 'entity.organization.government', 'registry:gov-cn-state-council', 'https://www.gov.cn/gwyzzjg/index.htm', '国务院组织机构'),
    (116251, '商务部', 'entity.organization.government', 'registry:gov-cn-state-council', 'https://www.gov.cn/gwyzzjg/index.htm', '国务院组织机构'),
    (118861, '中国人民银行', 'entity.organization.government', 'registry:gov-cn-state-council', 'https://www.gov.cn/gwyzzjg/index.htm', '国务院组织机构'),
    (117760, '国家税务总局', 'entity.organization.government', 'registry:gov-cn-state-council', 'https://www.gov.cn/gwyzzjg/index.htm', '国务院组织机构'),
    (136165, '国家市场监督管理总局', 'entity.organization.government', 'registry:gov-cn-state-council', 'https://www.gov.cn/gwyzzjg/index.htm', '国务院组织机构'),
    (127670, '国家统计局', 'entity.organization.government', 'registry:gov-cn-state-council', 'https://www.gov.cn/gwyzzjg/index.htm', '国务院组织机构'),
    (132972, '中国石油', 'entity.organization.company', 'registry:sasac-central-enterprises', 'http://www.sasac.gov.cn/n2588045/n27271785/index.html', '央企名录'),
    (139076, '国家电网', 'entity.organization.company', 'registry:sasac-central-enterprises', 'http://www.sasac.gov.cn/n2588045/n27271785/index.html', '央企名录'),
    (127536, '中国电信', 'entity.organization.company', 'registry:sasac-central-enterprises', 'http://www.sasac.gov.cn/n2588045/n27271785/index.html', '央企名录'),
    (137287, '中国联通', 'entity.organization.company', 'registry:sasac-central-enterprises', 'http://www.sasac.gov.cn/n2588045/n27271785/index.html', '央企名录'),
    (119986, '中国移动', 'entity.organization.company', 'registry:sasac-central-enterprises', 'http://www.sasac.gov.cn/n2588045/n27271785/index.html', '央企名录'),
    (118809, '一汽', 'entity.organization.company', 'registry:sasac-central-enterprises', 'http://www.sasac.gov.cn/n2588045/n27271785/index.html', '央企名录'),
    (143506, '中国建筑', 'entity.organization.company', 'registry:sasac-central-enterprises', 'http://www.sasac.gov.cn/n2588045/n27271785/index.html', '央企名录'),
    (119257, '华润', 'entity.organization.company', 'registry:sasac-central-enterprises', 'http://www.sasac.gov.cn/n2588045/n27271785/index.html', '央企名录'),
    (118766, '中国科学院', 'entity.organization.research', 'registry:cas-institutes', 'https://www.cas.cn/zz/', '中国科学院机构');

INSERT OR IGNORE INTO token_tags
SELECT token_id, tag_id FROM organization_matches;

INSERT OR IGNORE INTO tag_evidence
SELECT token_id, tag_id, source_id, source, locator || ':' || name,
       'registry_exact_name', 'universal',
       json_object('registry', locator, 'name', name)
FROM organization_matches;
