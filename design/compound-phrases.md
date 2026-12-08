# 复合词与短语分类（PDCA）

**状态** v5 已实施（PDCA 5 轮）  
**形式化证明** [formalization/CompoundClassification.lean](../formalization/CompoundClassification.lean)

本方案按 PDCA 迭代：先分解后缀复合名，再补短语类型，每轮检查误报并收敛。

## 表

### `compound_suffixes`

| 字段 | 类型 | 用途 |
| --- | --- | --- |
| `suffix_token_id` | `INTEGER` | 主键，后缀 token。 |
| `kind` | `VARCHAR` | `place.*` 或 `org.*`。 |
| `level` | `VARCHAR` | 行政区级别；道路/机构为空。 |

当前 44 个后缀，12 种 kind：省、市、县、镇、乡、村、道路、大学、学校、公司、医院、政府、研究。

### `token_compounds`

| 字段 | 类型 | 用途 |
| --- | --- | --- |
| `token_id` | `INTEGER` | 完整 token。 |
| `part_token_id` | `INTEGER` | 前缀或后缀 token。 |
| `role` | `VARCHAR` | `prefix` 或 `suffix`。 |

当前 446 条部件记录，覆盖 223 个复合 token。

## 标签

- `formation.suffix.*`：12 个后缀分类器，标在后缀 token 上。
- `formation.phrase.*`：介词、动词、限定/代词、连词、功能词、形容词短语。
- `entity.place.admin.town_level`、`village_level`、`entity.place.street`。
- `entity.organization.school`、`company`、`hospital`、`government`、`research`。

短语标签与 `formation.compound`、entity 标签互斥；短语不产生 entity。

## PDCA 轮次

| 轮次 | Plan / Do | Check | Act |
| --- | --- | --- | --- |
| 1 | 建立 44 个后缀分类器；分解已有行政区/大学名；标记介词、限定/代词、连词短语 | 56 条短语标签（限定 30、介词 20、连词 6）；发现 `他乡`、`其道` 是词化词 | 加入短语停用词 |
| 2 | 增加动词、形容词短语；动词限于位移动词，形容词限于机构后缀 | 71 条短语标签；发现 `回道` 和 `投资公司`、`管理部` 等活动动词复合词误报 | 移除活动动词前缀；加入 `回道` 停用词 |
| 3 | 按调整后的规则重跑 | 63 条短语标签；剩余候选 0 | 稳定 |
| 4 | 增加活动/领域前缀 + 机构后缀的复合词；给短语规则加 `pos.*` 词性守卫 | 43 个复合词；短语仍 63 条；无 entity；无活动动词误报 | 保持结构复合，不标 entity |
| 5 | 按最终规则重跑稳定性检查 | 短语候选 0；活动复合候选 0 | 稳定 |

最终短语分布：

| 标签 | 数量 |
| --- | ---: |
| `formation.phrase.determiner` | 28 |
| `formation.phrase.prepositional` | 20 |
| `formation.phrase.conjunctive` | 6 |
| `formation.phrase.adjectival` | 6 |
| `formation.phrase.verbal` | 3 |
| 合计 | 63 |

最终结果：

| 项 | 数量 |
| --- | ---: |
| 后缀分类器 | 44 |
| `formation.compound` token | 295 |
| `token_compounds` 部件 | 446 |
| 复合 token（有部件） | 223（117 名称 + 63 短语 + 43 活动复合） |
| 语义覆盖 token | 76,838 |
| 语义覆盖率 | 30.98% |
| 语义关联 | 266,402 |

## 规则

- 后缀分类器只标后缀 token，不标 entity。
- 已有 entity 证据的行政区/大学名，补 `formation.compound`、`compound.noun` 和 `token_compounds`。
- 短语候选要求：前缀/后缀都是 token，后缀在 `compound_suffixes`，完整 token 无 `form.complete_word`、无 `pos.*`、无 entity、无 `formation.compound`。
- 介词短语只匹配机构后缀或道路后缀，避免 `在市`、`在省`。
- 连词短语只匹配机构后缀，避免 `和市`、`和省`。
- 动词短语只使用位移动词，排除活动动词 `发展/管理/经营/投资/成立/建立`，避免 `投资公司`、`管理部`。
- 形容词短语只匹配机构后缀。
- 停用词排除词化词：`他乡`、`其道`、`下乡`、`坐镇`、`逛街`、`大厅`、`小区`、`新区`、`大公司`、`回道` 等。
- 活动复合要求：前缀为活动/领域词，后缀为 `org.*`，完整 token 无 `form.complete_word`、`pos.*`、entity、短语或已有复合标签；只标 `formation.compound`/`compound.noun`，不标 entity。
- 活动复合排除地名修饰语（`中国`、`北京`、`上海`、`广东`、`深圳`），避免把 `中国企业`、`中国政府` 当结构复合。

## 证据

- 后缀分类器：`rule:suffix-classifier`，locator 为后缀。
- 术语复合：复制已有 entity 证据到 `formation.compound`。
- 短语：`rule:phrase-pattern`，locator 为前缀 token，method `phrase_pattern`，scope `universal`。
- 活动复合：`rule:activity-compound`，locator 为前缀 token，method `activity_compound`，scope `universal`。

## 稳定性

第 3 轮短语候选 0；第 5 轮短语候选 0、活动复合候选 0。规则在当前证据集上收敛。

## 已知缺口

- 公司、医院、政府、研究机构、乡镇、村、道路的 entity 子类尚未赋标：缺少对应名录证据。
- `多部`、`新局`、`公立医院` 等目前只有短语标签，没有被标为 entity。
- 活动复合词（`投资公司`、`管理部`、`发展中心`）已标为结构复合，但没有名称证据，不标 entity。
- `中国企业`、`中国政府` 等地名修饰形式不进入活动复合规则，当前未标；需要名称/短语证据再处理。
- `form.complete_word` 不完整；停用词表是当前词化词的兜底。
- 下一步需要补充企业、医院、政府、乡镇、道路名录，再扩 entity 覆盖。
