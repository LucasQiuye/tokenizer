# token-tags 项目宪章

**状态** 历史标签库宪章（选择性 tokenizer 已移除；新路线见 `design/byte-level-lm.md`）  
**适用范围** `token-tags.duckdb`、`analysis/` 门禁、`formalization/` 证明、`design/` 方案  
**效力** 本文收敛项目硬约束，供审阅和展开细节；规范文本以 `.specify/memory/constitution.md` 为准。

> **Spec Kit 正式宪章**：`.specify/memory/constitution.md`（v1.0.0）。  
> 本文件是详细说明与草案；两者冲突时以 Spec Kit 宪章为准。

## 1. 目的

本项目的目标不是给语料打标，而是给 **Qwen4 tokenizer 的固定词表 token** 建立可追溯、可复现、可验证的语义标签库。

宪章回答四个问题：

1. 哪些 token 可以存在；
2. 什么证据可以产生标签；
3. 什么变更可以进入数据库；
4. 什么状态才算可以发布。

## 2. 基本定义

| 术语 | 含义 |
| --- | --- |
| token | Qwen4 tokenizer 的一个固定 ID，包含原始字节、文本和 rank |
| 标签 | 对 token 可表示语义的分类，允许一个 token 多标 |
| 证据 | 支持标签的词典、名录、规则、语料或人工复核记录 |
| 派生标签 | 由字符属性或 token 结构直接计算的标签，不写证据 |
| 语义标签 | 除 `base.*`、`script.*`、`ascii.*` 等派生属性外，计入语义覆盖的标签 |
| 门禁 | 发布前必须通过、失败即阻断的自动检查 |
| 迁移 | 在固定源库上按编号顺序执行的 SQL 变更 |

## 3. Token 事实来源与不可变性

1. `tokens` 表的行只能来自 vendored Qwen4 tokenizer：
   - 普通 token：`assets/qwen4-35b-a3b/tiktoken.model`；
   - 特殊/保留 token：`tokenizer_config.json` 与 `tokenization_qwen4.py` 的 `num_reserved_special_tokens`。
2. **不得为了补实体、语言或领域覆盖新增 token。**
   - 名录中的名称如果不在词表，说明词频不足，应保持未标，不得插入新的 token 行。
   - 标签可以加在已有 token 上；token 行本身不可由标签需求产生。
3. 当前词表固定为：
   - 普通 token：248,044
   - 特殊/保留 token：276
   - 总计：248,320
4. token ID、原始字节和文本以 tokenizer 为准；数据库只做镜像，不做规范化改写。
5. 上游 tokenizer revision 变化属于重大变更，必须重新建立基线，不能增量修补旧库。

## 4. 标签原则

1. **以 token 为单位，不以语料出现位置为单位。** 同一个 token 同时是英文词、语法关键字、实体名是正常多标，不做上下文消歧。
2. **一义一标。** 不把同一语义拆成多个重复维度；专名统一由 `entity.*` 表示。
3. **证据分级。**
   - `derived`：由字符属性或 token 结构直接计算，不写证据；
   - `lexical`：词典、名录、token 文本规则；
   - `contextual`：需要语料、上下文或完整结构支持。
4. **证据可追溯。** 非派生标签必须有 `source`、`locator`、`method`，数据源需记录版本或摘要。
5. **不猜。** 没有证据时保留 `no_evidence` 或 `needs_review`，不得用启发式规则冒充词典/名录证据。
6. **不新增 token 换覆盖。** 覆盖率不能通过添加词表外名称提高。

## 5. 已确认的硬规则

以下规则已经过讨论，未走宪章修订流程不得回退：

| 规则 | 约束 |
| --- | --- |
| ASCII | `ascii.*` 只作用于单个 ASCII 字符 token；多字符 token 不带 ASCII 类 |
| 边界空白 | `form.leading_space` / `form.trailing_space` 标记所有有对应边界空白的非空 token，不要求存在 canonical |
| 片段 | `form.word_fragment` 只给子词/词缀证据支持的 token；片段标签要覆盖 canonical 和空白变体 |
| 复合词 | 后缀分类器只标后缀 token；没有名称证据不得升级为 entity |
| 编程语言 | 语言名称/关键字标签只作用于已有 token；共享控制关键字只打 `programming.keyword` |
| 实体 | 名录必须精确匹配已有 token；匹配不到不补 token |
| 覆盖率 | 主指标使用 `semantic_coverage.coverage_rate`，分母是 `base.mixed`、`base.letter`、`base.han_ideograph` |
| 多标 | 同一 token 可同时具有英文、词性、编程关键字、实体等标签 |

## 6. 发布门禁

任何数据库或标签变更发布前，必须依次通过：

| 序号 | 门禁 | 通过标准 |
| ---: | --- | --- |
| 1 | Tokenizer gate | `check_tokenizer_gate.py` 9/9 |
| 2 | Schema gate | `check_schema.py` 181/181 |
| 3 | Lean gate | 全部 `.lean` 文件编译通过 |
| 4 | 文档链接 | 无断链 |
| 5 | Token 不可变性 | 与基线相比 `tokens` 行数不变，token ID/字节/文本不变 |
| 6 | 复核状态 | `needs_review` 要么解决，要么在发布说明中列为已知例外 |

命令示例：

```bash
PYTHONPATH=/tmp/duckdb_py python3 analysis/check_tokenizer_gate.py \
  --database analysis/token-tags.duckdb
PYTHONPATH=/tmp/duckdb_py python3 analysis/check_schema.py \
  --database analysis/token-tags.duckdb
cd formalization
lean TokenTags.lean
lean DuckDBSchema.lean
lean ClassificationStorage.lean
lean OperatorClassification.lean
lean WhitespaceAsciiClassification.lean
lean CompoundClassification.lean
lean ProgrammingLanguageClassification.lean
lean EnglishWordClassification.lean
lean PunctuationClassification.lean
```

任一门禁失败即阻断发布；不得用删除检查、放宽阈值或跳过门禁的方式通过。

## 7. 变更流程

采用 PDCA，且每次变更只做一件事：

1. **Plan**：写明要解决的问题、影响维度、证据来源和验收指标。
2. **Do**：新增迁移脚本；只修改当前数据库的标签/证据/索引，不修改 token 行。
3. **Check**：运行门禁；对比变更前后标签、证据、覆盖率和实体数；检查误报样例。
4. **Act**：保留有效规则，回退误报规则，更新设计文档和覆盖率报告。

附加约束：

- 新分类方案或语义规则必须先有形式化证明或明确的反例分析。
- 已发布的迁移文件不重写；新变更追加新编号。
- 每次数据库变更必须同步更新：
  - `analysis/semantic-coverage.md`
  - `analysis/tag-pdca.md`
  - 对应的 `design/*.md`
  - `analysis/check_schema.py`（如有新不变量）
- 发布提交使用 selective commit，只包含本次变更。

## 8. 证据与来源

| 证据类型 | 要求 |
| --- | --- |
| 词典 | 记录词典名、版本或下载摘要、许可 |
| 名录 | 记录官方 URL、发布日期或摘要；只接受精确名称匹配 |
| 规则 | 规则必须可复现，locator 指向 token 或字符模式 |
| 人工复核 | 记录 scope、status、reason；`needs_review` 不等于已确认 |
| 语料 | 记录语料名、版本、许可和抽样范围；不得把语料出现当成 token 语义的唯一证据 |

数据源许可必须允许当前使用方式；不引入来源不明的实体或语言名单。

## 9. 复核与例外

- `token_reviews` 是复核记录，不替代证据。
- `needs_review` 的标签可以保留，但发布时必须列出数量、scope 和原因。
- `excluded` 只表示该 token 在该 scope 下不采用，不自动删除其他维度的标签。
- 无法修复的缺口写入“已知缺口”，不得用假标签填充。
- 例外必须记录原因、影响范围和后续条件，不能静默跳过门禁。

## 10. 版本与发布

| 版本字段 | 用途 |
| --- | --- |
| `schema_version` | 表结构版本 |
| `catalog_version` | 标签目录版本 |
| `definition_version` | 单个标签定义版本 |
| `source_revision` | Qwen4 tokenizer 上游 revision |
| `source_hashes` | tokenizer 源文件摘要 |

发布物包括：

1. 可重建的 SQL 迁移；
2. 通过门禁的 DuckDB 数据库；
3. 设计文档与覆盖率报告；
4. 对应的 Lean 证明；
5. 一条说明变更范围和验证结果的提交。

## 11. 非目标

- 不训练、替换或扩展 Qwen4 tokenizer。
- 不给语料中的每次出现打上下文标签。
- 不因为某个实体“应该存在”而新增词表 token。
- 不用关键词表冒充语言或实体证据。
- 不把派生属性计入语义覆盖率主指标。

## 12. 当前基线

| 指标 | 当前值 |
| --- | ---: |
| token 总数 | 248,320 |
| 普通 token | 248,044 |
| 特殊/保留 token | 276 |
| 语义覆盖 token | 131,709 |
| 可语义判定 token | 244,331 |
| 语义覆盖率 | 53.91% |
| 实体覆盖 token | 1,533 |
| Schema 门禁 | 181/181 |
| Tokenizer 门禁 | 9/9 |
| Lean 文件 | 9/9 |

## 13. 修订

本宪章是草案。修订需要：

1. 提出变更理由和影响范围；
2. 更新本文件版本；
3. 重跑受影响的证明与门禁；
4. 由项目批准者确认后生效。

未批准的草案不覆盖既有设计文档；批准后，冲突以宪章为准。
