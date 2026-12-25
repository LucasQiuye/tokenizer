# 分类打标方案（第二版）

**状态** v7.1 已实施（含操作符、ASCII 单字符、边界空白、复合词/短语、编程语言、语法关键字、片段、行政区划、机构、英文词典扩展、合法英文单词、中文变体修正与中文标点派生标签）  
**适用范围** `tokens`、`dimensions`、`tags`、`token_tags`、`tag_evidence` 及覆盖率报告  
**实际表结构** [tag-database.md](tag-database.md) · [schema-v2.sql](../analysis/schema-v2.sql)  
**操作符分类** [operator-tags.md](operator-tags.md)  
**ASCII 与空白变体** [whitespace-ascii-tags.md](whitespace-ascii-tags.md)  
**复合词与短语** [compound-phrases.md](compound-phrases.md)  
**常用编程语言目录** [programming-languages.md](programming-languages.md)  
**英文词典扩展** [english-lexicon.md](english-lexicon.md)  
**中文标点派生标签** [punctuation-tags.md](punctuation-tags.md)  
**形式化证明** [formalization/TokenTags.lean](../formalization/TokenTags.lean)

第一版已建立三表、11 个维度和 118 个标签。盘点发现的问题集中在三处：父标签与子标签不同步、把词典或关键词命中当成实际用法证据、同一信息重复登记。本文给出修订后的分类结构、赋标规则、证据要求和迁移步骤，现已按 v2 表结构实施。

## 迁移前问题

| 问题 | 证据 |
| --- | --- |
| 长度子标签缺父语言 | 韩文 6,807、日文 2,976、英文 camelCase 2,734，共 12,517 个 token |
| 编程语言只看关键词表 | 276 个 `programming.*` token 中 188 个同时是英文常用词 |
| 日文规则误收非日文字符 | 135 个 token，其中 93 个涉及 Greek，56 个涉及 Common，31 个涉及 Latin |
| する名词被标动词 | 日语 `pos.verb` 2,026 个中 1,886 个同时是 `pos.noun` |
| 同形词词性取并集 | `よう`、`なんか` 各命中 6 个词性 |
| 证据缺来源或位置 | 633,678 条证据中 29,107 条缺 `source` 或 `locator` |
| 专有名词与实体重复 | `lexical.proper_noun` 与 `entity.*` 均为 1,469 个，集合完全相同 |
| 完整词与词片段并存 | 730 个 `form.word_fragment` 中 624 个同时是 `form.complete_word` |
| 中文标签语义不清 | 566 个 `language.zh` 实际是“简繁未定”，不是通用中文标签 |

## 设计原则

1. **证据分级**：基础类别和文字系统是派生属性，不要求外部证据；语言、词性、词形、实体来自词典；编程语言来自 tokenizer 词表的语言名称/别名；数据格式、领域来自语料或规范。
2. **父子一致**：子标签成立时，其语义父标签必须同时成立；只能通过显式声明的分组标签例外。
3. **可追溯**：每条非派生证据必须有 `source`、`locator`、`method` 和版本或摘要。
4. **单一事实**：同一语义只保留一个维度，删除完全重复的标签。

## 标签元数据

`tags` 记录 `evidence_class`、`scope` 和 `catalog_version`。必需祖先与语言文字门禁由 `tag_requirements` 表达，不再使用布尔列；词形和中文变体的互斥由 `tag_exclusion_*` 表达。

| 字段 | 取值 | 用途 |
| --- | --- | --- |
| `evidence_class` | `derived`、`lexical`、`contextual` | 决定证据要求和覆盖率口径 |
| `scope` | `universal`、`en`、`zh`、`ja`、`ko`、`code`、`json` | 规则适用范围 |
| `catalog_version` | `INTEGER` | 标签目录版本 |

`base.*`、`script.*`、`ascii.*` 和 `punctuation.cjk` 为 `derived`；`format.*` 为 `contextual`；`programming.*` 及其余语义标签为 `lexical`。

## 维度与层级

| 维度 | 性质 | 赋标规则 |
| --- | --- | --- |
| 基础类别 | 派生，互斥 | 每个 token 恰好一个，按原始字节和字符类计算 |
| 文字系统 | 派生，可多值 | 每个原始字符的 Unicode Script，特殊 token 和字节片段不参与 |
| 人类语言 | 词典，可多值 | 必须有对应文字系统的字符；见下节 |
| 词性 | 词典 | 只用于英文、日文；标签语言中立，证据记录 `scope` |
| 词形 | 词典，互斥 | 完整词 > 复合词 > 词片段 |
| 实体 | 词典/上下文 | 人名、地名、机构名等；删除独立的「专有名词」维度 |
| 词汇构成 | 词典 | 复合词 → 复合名词 |
| 领域 | 词典 | 政治词汇等，需词表来源 |
| 编程语言 | 词汇 | token 文本是语言名称或常见别名；多义词可多标 |
| 数据格式 | 上下文 | 必须来自格式语料或完整结构 |
| 中文标点 | 派生 | 纯标点 token 的每个字符都在固定 CJK/全角标点集合内；见 [punctuation-tags.md](punctuation-tags.md) |
| Lean 4 语法 | 词汇，可多值 | Lean 4 命令、声明、策略、操作符等；来源区分 Qwen4 与补充目录；见 [lean4-tokenizer.md](lean4-tokenizer.md) |

### 人类语言层级

```
language                         分组，不可赋值
├── language.en                  可赋值
│   ├── language.en.length       分组
│   │   └── language.en.length.N
│   └── language.en.word         可赋值，合法英文单词
├── language.zh                  分组，不可赋值
│   ├── language.zh.hans         可赋值
│   ├── language.zh.hant         可赋值
│   ├── language.zh.shared       可赋值
│   ├── language.zh.undetermined 新增，承接原 language.zh 的 566 个简繁未定 token
│   └── language.zh.length       分组
│       └── language.zh.length.N
├── language.ja                  可赋值
│   └── language.ja.length       分组
│       └── language.ja.length.N
└── language.ko                  可赋值
    └── language.ko.length       分组
        └── language.ko.length.N
```

所有 `language.<lang>.length.N` 在 `tag_requirements` 中登记父语言。中文长度要求至少一个 `language.zh.hans`、`hant`、`shared` 或 `undetermined`。

### 语言与文字系统门禁

| 语言 | 允许的文字系统 | 证据 |
| --- | --- | --- |
| 英文 | Latin | WordNet lemma/例外表、系统词典词条、英文功能词表 |
| 中文 | Han | CC-CEDICT headword |
| 日文 | Hiragana、Katakana、Han | JMdict headword；含假名的 token 直接赋值 |
| 韩文 | Hangul | 含 Hangul 字符 |

语言标签与文字系统不相容时拒绝写入。拉丁或希腊写法的日语借词走显式白名单，并在证据中保留 JMdict 假名读音。

## 赋标规则

### 人类语言

- 含假名的 token 直接获得 `language.ja`，不再只依赖 JMdict。
- 含 Hangul 的 token 直接获得 `language.ko`，同时按字数写入 `language.ko.length.N`。
- 纯汉字 token 允许同时获得 `language.zh.*` 和 `language.ja`；这是真实的多语言用法，不强行二选一。
- camelCase 标识符不再写入 `language.en.length.*`，改标 `form.compound_word`。
- `language.zh` 只作分组。CC-CEDICT 的多种变体关系按以下优先级收敛为一个标签：只出现 `hans` → `hans`；只出现 `hant` → `hant`；同时出现 `hans` 和 `hant` → `undetermined`；只有 `shared` → `shared`。这样 `了`、`是`、`和` 等同时有 `hans` 与 `shared` 证据的字归入 `language.zh.hans`，不再落入泛化的 `undetermined`。
- 英文补充词源：功能词、WordNet 不规则屈折、系统词典常见词和全大写缩写；词频门槛直接使用 Qwen tokenizer 的 `source_rank`，见 [english-lexicon.md](english-lexicon.md)。
- `language.en.word` 是更严格的合法英文单词子标签：要求非空 ASCII 字母表面，并至少有功能词、WordNet 屈折例外或 WordNet 义项计数证据；同时必须带 `language.en` 与 `form.complete_word`，且不得与 `form.word_fragment` 并存。

### 词性

只使用 JMdict 词性代码和 WordNet 词性索引，不匹配英文描述文本。

| JMdict 代码 | 标签 | 说明 |
| --- | --- | --- |
| `n`、`n-suf`、`n-pref`、`n-adv` | `pos.noun` | 名词性 |
| `vs` | `pos.noun` | する名词按名词处理 |
| `v1`、`v5*`、`vk`、`vz` | `pos.verb` | 动词活用 |
| `vi`、`vt` | 不单独赋标 | 只表示及物性 |
| `adj-i`、`adj-na`、`adj-no`、`adj-t`、`adj-f` | `pos.adjective` | |
| `adv`、`adv-to` | `pos.adverb` | |
| `pn` | `pos.pronoun` | |
| `prt` | `pos.particle` | |
| `int` | `pos.interjection` | |

词性保留多值。同形词和多词性标记留待下一轮规则；当前不提供单值词性视图。

中文和韩文暂无可靠词性来源，`token_dimension_assessment` 记为 `out_of_scope`，不计入「无证据」。

### 词形

按优先级三选一：

| 标签 | 判定 | 优先级 |
| --- | --- | --- |
| `form.complete_word` | 至少一个自由独立词典义项 | 1 |
| `form.compound_word` | 由两个及以上自由词拼接，如 camelCase、闭合复合词 | 2 |
| `form.word_fragment` | 只有词缀、子词或绑定语素义项 | 3 |

v6.3 给 53,598 个前导空白 ASCII 子词片段加 `form.word_fragment`；v6.6 再按系统词典边界补 646 个 `base.letter` 子词片段，使 `form.word_fragment` 达到 54,244 个。v6.5 将 `form.leading_space` 扩展到所有有前导空白的 token（106,149 个），`form.trailing_space` 同理（当前 0）。`token_variants` 仍只表示去空白后存在 canonical 的 26,331 个子集关系。

v7.0 用系统词典、WordNet 屈折表和英文功能词表补 `language.en` + `form.complete_word`，并把对应的 `form.word_fragment` 删除。当前 `form.complete_word` 51,204 个，`form.word_fragment` 46,075 个；`the`、`this`、`was`、`you`、`dogs`、`runs`、`USA`、`CPU` 等不再标为片段。

`form.complete_word` 与 `form.word_fragment` 不得同时出现。

### 实体

删除 `词汇属性 / lexical.proper_noun`。专名统一由 `entity.*` 表示；无法细分时使用新增的 `entity.other`。需要“是否为专有名词”的调用方沿 `parent_tag_id` 展开 `entity`。

### 编程语言与数据格式

- 编程语言目录已扩展到 138 个 `programming.*` 标签：137 个语言标签和 1 个通用语法关键字标签 `programming.keyword`；详见 [programming-languages.md](programming-languages.md)。
- 这些标签描述 **tokenizer 词表 token**，不是语料中的出现位置：token 规范化后的文本等于语言名称/别名或语法关键字，就可赋标；不需要代码语料。
- 所有 `programming.*` 标签为 `lexical`、`scope = universal`。多义词 token（`python`、`shell`、`go`、`if` 等）可同时保留普通词义和其他标签；一个 token 同时是英文词和语法关键字是正常多标。
- 当前 1017 个 token 带 2210 条 `programming.*` 关联：名称部分 342 个 token；关键字部分 678 个 token；82 个标签有命中，56 个语言标签暂无 token；18 个共享控制关键字只有 `programming.keyword`。
- 共享控制流关键字（`if`、`else`、`for`、`while`、`return`、`break`、`continue`、`switch`、`case`、`default`、`try`、`catch`、`finally`、`throw`）只打通用标签；特征关键字再加具体语言标签（`def` Python、`fn` Rust、`func` Go、`SELECT` SQL、`entity` VHDL 等）。
- 名称匹配忽略大小写和首尾空白；关键字匹配保留大小写（SQL 同时收录大小写形式）。
- `format.json` 仍只保留完整 JSON 容器或 JSON 语料中的结构词元；`true`、`false`、`null`、`{}`、`[]` 单独出现不再算 JSON。

### 领域

`domain.politics` 等词表标签保留，证据必须给出词表来源和词条位置。词表来源与标签定义一并版本化。

## 证据

证据已规范化为 `tag_evidence`，每行对应一条证据：

| 字段 | 要求 |
| --- | --- |
| `source_id` | 来源名或 `来源名:摘要`，同一链接内唯一 |
| `source` | 可访问的 URL 或明确出处，不允许为空 |
| `locator` | 词条、行号、码位区间、synset offset 等，不允许为空 |
| `method` | 规则或匹配方法 |
| `scope` | `en`、`ja`、`zh`、`ko`、`universal`、`code`、`json` |
| `details` | 版本、许可证、计数、拆分结果等 |

`derived` 标签不写证据；`lexical` 和 `contextual` 标签必须满足上述要求。

## 校验

入库事务必须通过以下不变量：

1. 标签已定义；不可赋值标签不得直接出现。
2. 每个 token 恰好一个 `base.*`。
3. `evidence_class ≠ derived` 时证据非空，且每条证据的 `source`、`locator` 非空。
4. `tag_requirements` 中每个 `(tag_id, group_no)` 至少命中一个 `required_tag_id`。
5. 语言与文字系统门禁由 `tag_requirements` 表达，例如 `language.ja` 要求 kana 或 Han。
6. `pos.*` 必须伴随至少一个 `language.*`。
7. `form` 互斥组至多命中一个成员。
8. `zh_variant` 互斥组至多命中一个成员。
9. 父标签存在、同维度、无环。
10. 同一 `(token_id, tag_id)` 不重复，同一链接内 `source_id` 不重复。
11. `punctuation.cjk` 只作用于 `base.punctuation` token，且每个字符都在固定 41 个 CJK/全角标点码位内。
12. `language.en` 必须伴随 `form.complete_word`。
13. `language.en.word` 必须伴随 `language.en` 和 `form.complete_word`。
14. `language.en.word` 不得与 `form.word_fragment` 并存。

前 9 条中的结构约束已在 [formalization/TokenTags.lean](../formalization/TokenTags.lean) 中形式化，主要定理：

| 不变量 | Lean 定理 |
| --- | --- |
| 基础类别唯一覆盖 | `base_exactly_one`、`base_dimension_matched` |
| 词形互斥 | `complete_and_fragment_impossible` |
| 中文变体唯一 | `zh_variant_exclusive` |
| 中文变体解析 | `resolveZhVariant_mem`、`resolveZhVariant_hans_sound`、`resolveZhVariant_hant_sound`、`resolveZhVariant_shared_sound` |
| 中文标点派生 | `cjk_punctuation_characterization`、`cjkPunctToken_char_gt_127` |
| 合法英文单词 | `english_word_implies_language`、`english_word_evidence_complete`、`english_word_characterization` |
| 语言文字门禁 | `greek_is_not_japanese`、`han_is_not_korean` |
| 长度父标签 | `korean_length_has_language`、`japanese_length_has_language`、`chinese_length_has_variant` |
| 词性伴随语言 | `pos_implies_language` |
| 证据完整 | `lexical_evidence_complete`、`english_evidence_complete` |
| 父图同维度、无环 | `parent_dim_same`、`parent_height_lt`、`no_self_parent` |

检查命令：

```bash
cd formalization && lean TokenTags.lean && lean EnglishWordClassification.lean && lean PunctuationClassification.lean
```

## 表结构形式化与检验

v6.8 的完整 DDL 在 [schema-v2.sql](../analysis/schema-v2.sql)，包含 18 张表、7 个视图和主键/唯一键/外键/CHECK 约束。实际数据库由 [check_schema.py](../analysis/check_schema.py) 对照检查：

```bash
python3 analysis/check_schema.py --schema-only   # catalog 形状
python3 analysis/check_schema.py                 # catalog + 数据不变量
PYTHONPATH=/tmp/duckdb_py python3 analysis/check_tokenizer_gate.py \
  --database analysis/token-tags.duckdb          # tokenizer ↔ DuckDB token 门禁
```

`--schema-only` 检查列名、类型、可空性、主键、唯一键、外键和视图。完整模式还检查父图、基础类别唯一、证据完整性、要求组、互斥组、词性语言和元数据版本。

[formalization/DuckDBSchema.lean](../formalization/DuckDBSchema.lean) 形式化了第一版三表的核心形状；v2 在 `schema-v2.sql` 中实现，并由上述检查脚本验证。当前 **181/181** 通过；tokenizer 门禁 9/9 通过。迁移前 v1 的表结构检查为 25/25，完整检查报告 7 项语义缺口，已在本轮迁移中消除。

### 存储组织结构的证明

[formalization/ClassificationStorage.lean](../formalization/ClassificationStorage.lean) 把抽象分类结构与四张规范化关系互相编码，并证明：

| 结论 | 定理 |
| --- | --- |
| 四张表与抽象分类结构双射，存储无信息丢失 | `decode_encode`、`encode_decode`、`encode_injective`、`encode_surjective` |
| 去掉 `parent_tag_id` 后不存在无损解码器 | `parent_column_necessary` |
| 去掉标签的维度列后无法区分维度归属 | `dimension_column_necessary` |
| 去掉赋值关系表后无法区分 token 的标签 | `link_table_necessary` |
| 去掉 token 表后丢失 token 属性 | `token_table_necessary` |
| 去掉维度表后丢失维度属性 | `dimension_table_necessary` |
| 去掉证据后无法区分同一赋值的来源 | `evidence_necessary` |

结论：在需要保存 token 属性、维度属性和证据的前提下，`dimensions`、`tags`、`tokens`、`token_tags` 四张关系是充分且逐项必要的。若只需要裸分类关系（token ID、tag ID、父标签），可以省去维度表和 token 属性列；但只要保留这些属性，对应表或列就不可省略。

实现中的 `tag_evidence` 是 `Link.evidence` 的规范化，`token_reviews` 是复核记录的规范化，`tag_requirements` 和 `tag_exclusion_*` 是语义约束的规范化；它们不改变四张核心关系的充分性和必要性结论。

```bash
cd formalization && lean ClassificationStorage.lean
```

## 覆盖率与评估

- 覆盖率分三栏报告：派生属性、词典证据、上下文证据。
- 语义覆盖率只统计 `evidence_class ≠ derived`，不把基础类别和文字系统的 100% 计入。
- `token_dimension_assessment` 的状态为 `matched`、`no_evidence`、`not_applicable`；`out_of_scope` 待后续规则接入。
- `tag_quality` 视图按标签统计关联数和缺失证据数；父子缺口、语言文字冲突、要求组和互斥组由 `check_schema.py` 检查。

## 迁移

v2 迁移已完成，脚本在 [analysis/migrate-v2/](../analysis/migrate-v2)，驱动脚本为 [rebuild-v2.sh](../analysis/rebuild-v2.sh)。

```bash
cd analysis
DUCKDB=duckdb ./rebuild-v2.sh
python3 check_schema.py
```

迁移执行了以下变换：

1. 维度独立成表，标签增加 `dimension_id`、`evidence_class`、`scope` 和 `catalog_version`。
2. `language.zh` 改为分组，简繁未定的 566 个链接迁到 `language.zh.undetermined`。
3. 补 `language.ko` 6,807、`language.ja` 2,976；camelCase 的 2,734 个英文长度改为 `form.compound_word`。
4. 删除 135 个非日文字符的 `language.ja`，并删除其依赖的 `pos.*` 与 `form.complete_word`。
5. 删除する名词的 `pos.verb` 1,886 条。
6. 删除 276 个仅凭关键字表的 `programming.*` 链接、6 个 JSON 字面量、1,469 个 `lexical.proper_noun` 链接。
7. 删除 624 条与 `form.complete_word` 并存的 `form.word_fragment`。
8. 登记 137 个常用编程语言标签（原 4 个 + 新增 133 个）。
9. 按 tokenizer 词表的语言名称/别名，给 77 个语言标签赋 342 个 token 关联。
10. 增加 `programming.keyword` 和 333 个语法关键字，按词表赋 678 个通用关键字 token 及 1190 条语言关键字关联。
11. 给 53,598 个前导空白 ASCII 子词片段加 `form.word_fragment`；共享控制关键字只保留通用标签。
12. 将 `token_tags.evidence` 展开为 `tag_evidence`，回填缺失的 `source`/`locator`，派生标签不再保存证据。
13. 写入 `tag_requirements`、`tag_exclusion_*` 和 `meta`；补 4 个查询索引。
14. 按系统词典边界给 646 个 `base.letter` 子词片段加 `form.word_fragment`。
15. 给 87 个歧义实体名加 `entity` 复核队列。
16. 用中国行政区划名录给 143 个词表 token 补 province/city/county/town 标签，新增 36 个实体覆盖。
17. 用国务院、国资委、中科院名录给 26 个现有 token 补 government/company/research 标签。
18. 复核歧义实体名并写入 `token_reviews`。
19. 用 CC-CEDICT 的变体优先级把 560 个 `language.zh.undetermined` 重新分配到 `hans`/`hant`，保留 5 个真正简繁冲突的单字。
20. 用英文功能词、WordNet 屈折表和系统词典补 8,472 个英文 token；按 `source_rank` 门槛筛选常见词，删除对应的 `form.word_fragment`。
21. 新增 `punctuation` 维度和派生标签 `punctuation.cjk`，覆盖 104 个纯中文标点 token。
22. 新增 `language.en.word` 子标签，用功能词、WordNet 屈折例外和 WordNet 义项计数标记 22,206 个合法英文单词（后续 30 号迁移补充到 22,250）。
23. 重新生成 v2 检查结果。

## 验收指标

| 指标 | 迁移前 | 当前结果 |
| --- | ---: | ---: |
| 父标签缺失 | 12,517 | 0 |
| `language.ko` 直接命中 | 0 | 6,807 |
| 非日文字符带 `language.ja` | 135 | 0 |
| する名词带 `pos.verb` | 1,886 | 0 |
| `programming.*` 标签目录 | 4 | 138 |
| `programming.*` token 关联 | 0 | 2210 |
| 证据缺 `source`/`locator` | 29,107 | 0 |
| `proper_noun` 与 `entity` 重复 | 1,469/1,469 | 已删除 |
| `fragment ∩ complete_word` | 624 | 0 |
| `language.en` token | 30,377 | 39,661 |
| `language.en.word` token | 0 | 22,250 |
| `form.word_fragment` | 54,244 | 46,075 |
| `language.zh.undetermined` | 565 | 5 |
| `punctuation.cjk` token | 0 | 104 |
| 语义覆盖率（`semantic_coverage`） | 30.69% | 53.95% |

## 风险与取舍

- 严格文字系统门禁会损失少量拉丁或希腊写法的日语借词；用显式白名单保留，白名单本身作为证据。
- 词性保留多值，不强行压成单值；`lexical.homograph`/`lexical.multi_pos` 留待下一轮规则补齐。
- 删除 `lexical.proper_noun` 后，专名统一由 `entity.*` 表示；需要布尔属性的调用方自行展开 `entity`。
- 编程语言标签按 tokenizer 词表的名称/别名/关键字赋标；多义 token 会同时带普通词义和语法关键字标签，调用方应按任务筛选。共享关键字主要用 `programming.keyword`，语言标签覆盖有代表性的特征词。

## 待定

- 语言名称别名的扩充、各语言完整关键字表和歧义词复核。
- 实体名录：company、hospital、government、research、school、town、village、street 仍无数据，需要官方或可追溯名录。
- 语言维度仍只覆盖 zh/en/ja/ko；Cyrillic、Arabic、Thai、Greek、Devanagari 等脚本没有语言标签，需要词典或语种识别证据。
- `format` 仍只有 JSON；`domain` 仍只有 politics；需要格式/领域来源。
- 日语借词白名单的维护方式。
- `entity.other` 的判定来源。
- 词性歧义标记 `lexical.homograph`/`lexical.multi_pos` 的批量规则。