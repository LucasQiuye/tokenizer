# DuckDB 标签库表结构

**状态** v2 已实施

一个 DuckDB 文件保存规范化后的分类数据。`tokens` 保存 Qwen4 词表，`trim_tokens` / `trim_token_variants` 保存按空白规范化后的派生目录，`dimensions` 和 `tags` 保存分类目录，`token_tags` 保存赋值，`tag_evidence` 保存逐条证据。操作符元数据在 `operator_specs`；Lean 4 目录与 Qwen4 来源隔离在 `lean4_tokens`、`lean4_token_roles`、`lean4_token_matches`；英文小写补充目录在 `english_lowercase_tokens`，常见字母目录在 `common_alpha_tokens`，软件/物理/符号领域目录在 `domain_lexicon_tokens`，它们只供已删除的历史选择性 tokenizer 使用；约束、复核和覆盖统计由 `tag_requirements`、`tag_exclusion_*`、`token_reviews` 及视图表达。

完整 DDL 见 [schema-v2.sql](../analysis/schema-v2.sql)，实际库检查见 [check_schema.py](../analysis/check_schema.py)。

## 数据流向

Qwen4 tokenizer 文件（`tiktoken.model`、`tokenizer_config.json`、`tokenization_qwen4.py`）→ `tokens`；分类目录 → `dimensions`、`tags`；词典与规则证据 → `token_tags`、`tag_evidence`；人工复核 → `token_reviews`。

- `tiktoken.model` 提供普通 token 的原始字节和 rank。
- `tokenizer_config.json` 提供已命名特殊 token 的 ID 和文本。
- `tokenization_qwen4.py` 提供特殊保留区间。
- 标签目录、依赖和互斥组由分类方案登记，迁移时写入。

## 表

### `tokens`

| 字段 | 类型 | 用途 |
| --- | --- | --- |
| `token_id` | `INTEGER` | 主键，Qwen4 原始 ID。 |
| `source_rank` | `INTEGER` | 普通 token 的原始 rank，非空值唯一。 |
| `source_revision` | `VARCHAR` | 上游词表版本。 |
| `token_bytes` | `BLOB` | 普通 token 的原始字节。 |
| `token_text` | `VARCHAR` | 严格 UTF-8 解码后的文本；字节片段留空。 |
| `character_classes` | `VARCHAR[]` | 可解码 token 的字符类型集合。 |

### `trim_tokens`

| 字段 | 类型 | 用途 |
| --- | --- | --- |
| `trim_id` | `INTEGER` | 主键，按 `source_rank, token_text` 排序的派生 ID。 |
| `token_text` | `VARCHAR` | 规范化后的文本；纯空白 token 保留原文。 |
| `source_rank` | `INTEGER` | 组内最小 `source_rank`。 |
| `canonical_token_id` | `INTEGER` | 外键，关联 `tokens`；优先 exact，否则最小 rank 变体。 |
| `canonical_kind` | `VARCHAR` | `exact` 或 `surface`。 |
| `variant_count` | `INTEGER` | 组内 Qwen4 token 数。 |

`trim_tokens` 是派生目录，不向 `tokens` 插入新行。

### `trim_token_variants`

| 字段 | 类型 | 用途 |
| --- | --- | --- |
| `trim_id` | `INTEGER` | 外键，关联 `trim_tokens`。 |
| `token_id` | `INTEGER` | 外键，关联 Qwen4 `tokens`。 |
| `match_kind` | `VARCHAR` | `exact`、`leading_space`、`trailing_space` 或 `both`。 |

主键为 `(trim_id, token_id)`。`trim_token_tags` 视图取组内成员的非派生标签并集。

### `dimensions`

| 字段 | 类型 | 用途 |
| --- | --- | --- |
| `dimension_id` | `VARCHAR` | 主键，例如 `language`。 |
| `label_zh` | `VARCHAR` | 中文名称。 |
| `description` | `VARCHAR` | 维度说明。 |
| `catalog_version` | `INTEGER` | 目录版本。 |

### `tags`

| 字段 | 类型 | 用途 |
| --- | --- | --- |
| `tag_id` | `VARCHAR` | 主键，稳定标签 ID。 |
| `label_zh` | `VARCHAR` | 中文名称。 |
| `dimension_id` | `VARCHAR` | 外键，所属维度。 |
| `parent_tag_id` | `VARCHAR` | 自外键，上级标签。 |
| `assignable` | `BOOLEAN` | 是否允许直接赋给 token。 |
| `evidence_class` | `VARCHAR` | `derived`、`lexical` 或 `contextual`。 |
| `scope` | `VARCHAR` | `universal`、`en`、`zh`、`ja`、`ko`、`code` 或 `json`。 |
| `definition` | `VARCHAR` | 标签定义及判定依据。 |
| `definition_version` | `INTEGER` | 定义版本。 |
| `catalog_version` | `INTEGER` | 目录版本。 |

### `compound_suffixes`

| 字段 | 类型 | 用途 |
| --- | --- | --- |
| `suffix_token_id` | `INTEGER` | 主键，后缀 token。 |
| `kind` | `VARCHAR` | `place.*` 或 `org.*`。 |
| `level` | `VARCHAR` | 行政区级别；道路/机构为空。 |

### `token_compounds`

| 字段 | 类型 | 用途 |
| --- | --- | --- |
| `token_id` | `INTEGER` | 完整 token。 |
| `part_token_id` | `INTEGER` | 前缀或后缀 token。 |
| `role` | `VARCHAR` | `prefix` 或 `suffix`。 |

### `operator_specs`

| 字段 | 类型 | 用途 |
| --- | --- | --- |
| `symbol` | `VARCHAR` | 归一化后的操作符符号。 |
| `language_tag_id` | `VARCHAR` | 外键，`programming.c` 等。 |
| `category_tag_id` | `VARCHAR` | 外键，`operator.*`。 |
| `arity` | `VARCHAR` | `unary`、`binary`、`ternary` 或 `variadic`。 |
| `fixity` | `VARCHAR` | `prefix`、`infix` 或 `postfix`。 |
| `precedence` | `INTEGER` | 数值越大结合越紧。 |
| `associativity` | `VARCHAR` | `left`、`right` 或 `none`。 |

主键为 `(symbol, language_tag_id, category_tag_id, arity, fixity)`。同一符号可有多个类别或多个 arity/fixity，例如 `+` 同时是一元正号和二元加法。

### `token_tags`

| 字段 | 类型 | 用途 |
| --- | --- | --- |
| `token_id` | `INTEGER` | 外键，关联 `tokens`。 |
| `tag_id` | `VARCHAR` | 外键，关联 `tags`。 |

主键为 `(token_id, tag_id)`。基础类别每个 token 恰好一条。

### `lean4_tokens`

| 字段 | 类型 | 用途 |
| --- | --- | --- |
| `token_text` | `VARCHAR` | 主键，Lean 4 目录的规范化 token 文本。 |
| `origin` | `VARCHAR` | `qwen4` 或 `supplemental`。 |
| `source_id` | `VARCHAR` | 来源标识。 |
| `source` | `VARCHAR` | 来源说明，不能为空。 |
| `locator` | `VARCHAR` | 目录位置或 token 文本。 |
| `details` | `JSON` | 目录版本等元数据。 |

`origin = 'qwen4'` 表示该目录项在 Qwen4 词表中有匹配；`origin = 'supplemental'` 表示这是 Lean 4 补充目录项，**不会写入 `tokens`，也不会写入 `token_tags`**。这样可以在同一个 Lean 4 目录里区分 Qwen4 原生 token 和我们补充的 token。

### `lean4_token_roles`

| 字段 | 类型 | 用途 |
| --- | --- | --- |
| `token_text` | `VARCHAR` | 外键，关联 `lean4_tokens`。 |
| `tag_id` | `VARCHAR` | 外键，关联 `lean4.*` 标签。 |

主键为 `(token_text, tag_id)`。一个目录项可有多个角色，例如 `by` 同时是 term 和 tactic。

### `lean4_token_matches`

| 字段 | 类型 | 用途 |
| --- | --- | --- |
| `token_text` | `VARCHAR` | 外键，关联 `lean4_tokens`。 |
| `token_id` | `INTEGER` | 外键，关联 `tokens`。 |
| `match_kind` | `VARCHAR` | `exact`、`leading_space`、`trailing_space` 或 `both`。 |

主键为 `(token_text, token_id)`。这里只记录 Qwen4 词表中实际存在的 token；`supplemental` 目录项没有匹配行。

### `english_lowercase_tokens`

| 字段 | 类型 | 用途 |
| --- | --- | --- |
| `token_text` | `VARCHAR` | 主键，大写 `language.en.word` token 的小写形式。 |
| `origin` | `VARCHAR` | 固定为 `supplemental`。 |
| `source_id` | `VARCHAR` | 来源标识，固定为 `english-lowercase-catalog-v1`。 |
| `source` | `VARCHAR` | 来源说明，不能为空。 |
| `locator` | `VARCHAR` | 小写 token 文本。 |
| `details` | `JSON` | 配对的大写 token 文本与 token id。 |

这些行是选择性 tokenizer 的派生目录，**不会写入 `tokens`，也不会写入 `token_tags`**。由迁移 31 生成，覆盖无 Qwen4 源小写配对的 `language.en.word` 大写 token；`injection`、`binder` 由 Lean 4 目录提供，不在此表。

### `common_alpha_tokens`

| 字段 | 类型 | 用途 |
| --- | --- | --- |
| `token_text` | `VARCHAR` | 主键，Qwen4 源 token 文本。 |
| `origin` | `VARCHAR` | 固定为 `qwen4`。 |
| `source_id` | `VARCHAR` | 固定为 `qwen4-common-alpha-v1`。 |
| `source` | `VARCHAR` | 规则说明，不能为空。 |
| `locator` | `VARCHAR` | token 文本。 |
| `details` | `JSON` | `source_rank`、`token_id`、`rule`。 |

这些行是选择性 tokenizer 的派生目录，**不会写入 `tokens`，也不会写入 `token_tags`**。由迁移 32 直接从 `tokens` 生成：纯 ASCII 字母、无边界空白、`source_rank ≤ 100000`，并排除 20 个 Lean 4 拆分目录项字符串，共 27,328 项；它补齐 `language.en.word` 与系统词典证据未覆盖的常见词、技术术语、缩写和代码标识符（如 `pid`、`nano`、`src`、`ViewController`）。

### `domain_lexicon_tokens`

| 字段 | 类型 | 用途 |
| --- | --- | --- |
| `token_text` | `VARCHAR` | 主键，领域术语或单字符符号。 |
| `domain` | `VARCHAR` | `software`、`physics` 或 `symbols`。 |
| `origin` | `VARCHAR` | `qwen4`（命中源 token）或 `supplemental`（extension）。 |
| `source_id` | `VARCHAR` | 固定 `domain-lexicon-v1`。 |
| `source` | `VARCHAR` | 来源说明，不能为空。 |
| `locator` | `VARCHAR` | 条目文本。 |
| `details` | `JSON` | `domain`、`kind`、`version`，命中源 token 时含 `source_rank`。 |

这些行是选择性 tokenizer 的派生目录，**不会写入 `tokens`，也不会写入 `token_tags`**。由迁移 32 生成，共 771 项（软件/ML 416、物理 244、符号 111）：320 项命中 Qwen4 源 token，451 项在选择性词表中物化为 extension（其中 33 项已由 `english_lowercase` / `lean4` 目录物化）。

### `tag_evidence`

| 字段 | 类型 | 用途 |
| --- | --- | --- |
| `token_id` | `INTEGER` | 复合外键，关联 `token_tags`。 |
| `tag_id` | `VARCHAR` | 复合外键，关联 `token_tags`。 |
| `source_id` | `VARCHAR` | 来源标识，例如 `cc_cedict:<sha256>`。 |
| `source` | `VARCHAR` | URL 或明确出处，不能为空。 |
| `locator` | `VARCHAR` | 词条、行号、码位或 token 文本位置，不能为空。 |
| `method` | `VARCHAR` | 规则或匹配方法。 |
| `scope` | `VARCHAR` | 证据适用范围。 |
| `details` | `JSON` | 版本、许可证、计数等。 |

主键为 `(token_id, tag_id, source_id)`。派生标签不写证据。

### `token_reviews`

| 字段 | 类型 | 用途 |
| --- | --- | --- |
| `token_id` | `INTEGER` | 外键，关联 `tokens`。 |
| `scope` | `VARCHAR` | 复核范围。 |
| `status` | `VARCHAR` | `tagged`、`excluded` 或 `needs_review`。 |
| `reason` | `VARCHAR` | 复核原因，可空。 |

### `tag_requirements`

| 字段 | 类型 | 用途 |
| --- | --- | --- |
| `tag_id` | `VARCHAR` | 触发标签，外键 `tags`。 |
| `group_no` | `INTEGER` | 要求组编号。 |
| `required_tag_id` | `VARCHAR` | 同组内至少命中一个的标签，外键 `tags`。 |

同一 `(tag_id, group_no)` 的成员是「或」关系；不同组之间是「与」关系。长度标签的父语言、语言与文字系统门禁都由该表表达。

### `tag_exclusion_groups` / `tag_exclusion_members`

| 字段 | 类型 | 用途 |
| --- | --- | --- |
| `group_id` | `VARCHAR` | 互斥组主键。 |
| `label_zh` | `VARCHAR` | 组名称。 |
| `tag_id` | `VARCHAR` | 组成员，外键 `tags`。 |

同一 token 在同一互斥组内至多命中一个成员。当前有 `form` 和 `zh_variant` 两组。

### `meta`

`key` / `value` 保存 `schema_version`、`catalog_version`、`source_revision`、`source_hashes`、`built_at` 和 `duckdb_version`。

## 视图

- `tag_coverage`：按 `parent_tag_id` 展开子类，返回 `direct_tokens` 和 `expanded_tokens`。
- `token_dimension_assessment`：每个 token 和维度返回 `matched`、`no_evidence` 或 `not_applicable`。
- `tag_quality`：按标签统计关联数和缺失证据数。
- `semantic_coverage`：按词形 token 返回 `eligible_tokens`、`covered_tokens`、`links`、`coverage_rate`。
- `trim_token_tags`：按 trim 组返回组内语义标签并集；派生标签不继承。
- `token_operator_specs`：把 `operator.*` 标签还原为带语言、arity、fixity、precedence 的操作符实例。
- `token_variants`：前导/尾随空白变体到 canonical token 的派生关系。

## 索引

v6.3 增加了 4 个 ART 索引：`token_tags(tag_id)`、`tag_evidence(tag_id)`、`tag_evidence(source_id)`、`token_compounds(part_token_id)`，用于按标签、证据来源和复合部件查询。

## 校验

- 主键、唯一键、外键和 `CHECK` 由 DDL 强制。
- 写入事务额外检查：父子同维度、无环、只使用可赋值标签、基础类别唯一、派生标签无证据、非派生标签有证据、要求组满足、互斥组满足、词性伴随语言、证据 scope 与标签一致、关键字标签伴随通用 `programming.keyword`、`semantic_coverage` 范围合法。
- [check_schema.py](../analysis/check_schema.py) 对照 catalog 和数据执行上述检查；当前 181/181 通过。
- [check_tokenizer_gate.py](../analysis/check_tokenizer_gate.py) 对照 Qwen4 的 `tiktoken.model`、特殊 token 配置和 DuckDB `tokens` 表；当前 9/9 通过。

## 重建与迁移

DuckDB 不入 git。`analysis/token-tags*.duckdb` 和 `analysis/.cache/` 已加入 `.gitignore`。

从源码直接生成最新库：

```bash
pip install duckdb==2.0.1 regex tiktoken
python3 analysis/fetch_v1_inputs.py --cache analysis/.cache/tokenizer
./analysis/build_latest_db.sh
```

`build_latest_db.sh` 会依次：

1. 下载并校验固定版本的 CC-CEDICT、WordNet、JMdict、Scripts、TokenKinds、scanner、Rust keywords；
2. 用 `build_token_tags.py` 生成 v1；
3. 运行 `batch_semantic_tags.py`、`tag_chinese_length.py`、`tag_language_lengths.py`、`refine_token_tags.py`；
4. 用 `rebuild-v2.sh` 执行 `01`–`29` 静态迁移；
5. 运行 `check_schema.py`、`check_tokenizer_gate.py`；
6. 导出历史标签浏览器的 `web/server/data/tokens.json.gz`（选择性 tokenizer 产物已不再生成）。

v2/v3 迁移仍可由 [rebuild-v2.sh](../analysis/rebuild-v2.sh) 单独执行：

```bash
cd analysis
DUCKDB=duckdb SOURCE=<v1.duckdb> TARGET=<latest.duckdb> ./rebuild-v2.sh
python3 check_schema.py --database <latest.duckdb>
python3 check_tokenizer_gate.py --database <latest.duckdb>
```

迁移脚本在 [migrate-v2/](../analysis/migrate-v2)：

1. `01-base.sql`：建表、维度、标签、token、复核。
2. `02-links.sql`：赋值关系及语义修正。
3. `03-evidence.sql`：证据展开、来源回填。
4. `04-constraints.sql`：要求组、互斥组、元数据。
5. `05-operators.sql`：操作符目录、标签、token 赋值和参考证据。
6. `06-whitespace-ascii.sql`：ASCII 类与空白变体标签。
7. `07-variant-semantics.sql`：空白变体的语义标签和证据回填。
8. `08-compounds.sql`：后缀分类器、复合分解、第一轮短语。
9. `09-compound-phrases.sql`：第二轮动词/形容词短语与停用词。
10. `10-activity-compounds.sql`：活动/领域前缀 + 机构后缀的结构复合词。
11. `11-programming-languages.sql`：常用软件、脚本、GPU、硬件、标记、数据、查询和构建语言目录。
12. `12-programming-name-tokens.sql`：按 tokenizer 词表的语言名称/别名赋标。
13. `13-programming-keywords.sql`：按 tokenizer 词表的语法关键字赋标。
14. `14-fragments.sql`：前导空白 ASCII 子词片段。
15. `15-shared-keywords.sql`：共享控制关键字只保留通用标签。
16. `16-indexes.sql`：标签、证据和复合部件索引。
17. `17-programming-reviews.sql`：单字母语言名复核队列。
18. `18-letter-fragments.sql`：按系统词典边界补 `base.letter` 子词片段。
19. `19-entity-reviews.sql`：歧义实体名复核队列。
20. `20-admin-registry.sql`：中国行政区划名录的精确 token 匹配。
21. `21-organization-registry.sql`：国务院、央企、研究机构名录的现有 token 匹配。
22. `22-zh-variant-fix.sql`：按 CC-CEDICT 变体优先级重分配中文变体。
23. `23-english-lexicon.sql`：英文功能词、WordNet 屈折与系统词典常见词。
24. `24-punctuation-cjk.sql`：新增 `punctuation` 维度与 `punctuation.cjk` 派生标签。
25. `25-english-word.sql`：新增 `language.en.word`，按功能词、WordNet 屈折和义项计数标记合法英文单词。
26. `26-lean4-tokens.sql`：Lean 4 目录、角色、Qwen4/supplemental 来源隔离与标签。
27. `27-trim-tokens.sql`：Qwen4 trim 派生目录、变体映射和语义标签视图。
28. `28-lean4-times.sql`：Lean 4 目录补充乘号 `×`。
29. `29-lean4-math.sql`：Lean 4 数学符号组 `lean4.math`。
30. `30-english-word-supplement.sql`：为大小写配对和 Lean 4 大写 token 补充 `language.en.word`，并传播到空白变体。
31. `31-english-lowercase-catalog.sql`：生成 `english_lowercase_tokens` 派生目录，为 475 个无源小写配对的大写 token 提供选择性词表的小写 extension。
32. `32-english-dictionary-and-domain-catalog.sql`：生成 `common_alpha_tokens`（27,328 项）和 `domain_lexicon_tokens`（771 项）派生目录，补齐 Qwen4 常见字母词、软件/物理领域术语与单字符符号。

分段执行是为了避开 DuckDB 1.5.0 在单连接长事务中的崩溃；每段都通过 CLI 独立运行。

规范化把证据拆到 `tag_evidence`，当前文件约 280 MB，大于 v1 的单文件 91 MB；换取了外键、NOT NULL、逐条证据查询和 ASCII/操作符的细粒度派生标签。

表结构的 Lean 形式化见 [DuckDBSchema.lean](../formalization/DuckDBSchema.lean)，存储结构的充分性证明见 [ClassificationStorage.lean](../formalization/ClassificationStorage.lean)，Lean 4 来源隔离证明见 [Lean4Classification.lean](../formalization/Lean4Classification.lean)，trim 目录证明见 [TrimTokenClassification.lean](../formalization/TrimTokenClassification.lean)，设计说明见 [分类打标方案（第二版）](tagging-scheme.md#表结构形式化与检验)。