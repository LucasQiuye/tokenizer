# token-tags Constitution

<!--
  Spec Kit 初始化宪章。详细说明与当前基线见仓库根目录 CHARTER.md。
  本文件是项目治理的规范文本；与设计文档冲突时以本文件为准。
-->

## Core Principles

### I. Token 不可变性（NON-NEGOTIABLE）

`tokens` 表的行必须且只能来自 vendored Qwen4 tokenizer：普通 token 来自
`assets/qwen4-35b-a3b/tiktoken.model`，特殊/保留 token 来自
`tokenizer_config.json` 与 `tokenization_qwen4.py` 的 `num_reserved_special_tokens`。

- 不得为了补实体、语言、格式或领域覆盖新增 token 行。
- 名录中的名称不在词表时，视为词频不足，保持未标；不得插入词表外 token。
- token ID、原始字节、解码文本和 rank 与 tokenizer 逐 ID 一致；数据库只做镜像。
- tokenizer revision 变化属于重大变更，必须重建基线，不得在旧库上静默增量修补。

理由：token 词表是固定事实来源；允许为标签需求扩词会污染频率语义，使覆盖率和证据不可比较。

### II. 证据优先（NON-NEGOTIABLE）

每个非派生标签必须有可追溯证据。证据必须记录 `source`、`locator`、`method`，
并尽可能记录来源版本、摘要和许可。

- 不得用关键词表、名称模式或上下文猜测冒充词典/名录证据。
- `derived` 标签由字符属性或 token 结构直接计算，不写证据，不计入语义覆盖率。
- 名录匹配只接受精确名称或明确标注的官方简称；匹配不到不得编造。
- 没有证据时保留 `no_evidence`；需要人工判断时记 `needs_review`，不得静默通过。

理由：标签库的价值来自可复核的证据链；没有证据的高覆盖只是噪声。

### III. Token 级多标与可追溯

标签描述 token 的语义，不描述语料中的一次出现。一个 token 可以同时是英文词、
语法关键字、语言名称、实体名或领域词，多标是正常状态。

- 每个标签必须属于唯一维度，并满足父子、互斥和要求组约束。
- 专名统一由 `entity.*` 表达；不得恢复独立的 `lexical.proper_noun` 布尔维度。
- 同一语义只保留一个维度；重复标签必须删除，而不是并存。
- 覆盖率、维度计数和证据数必须能由数据库视图或门禁复算。

### IV. 门禁发布（NON-NEGOTIABLE）

任何数据库或标签变更发布前，必须依次通过：

1. Tokenizer gate：`check_tokenizer_gate.py` 9/9；
2. Schema gate：`check_schema.py` 132/132；
3. Lean gate：全部 Lean 文件编译通过；
4. 文档链接检查：无断链；
5. Token 不可变性：与基线相比 `tokens` 行数、ID、字节、文本不变；
6. 复核状态：`needs_review` 已解决，或在发布说明中列为已知例外。

任一门禁失败即阻断发布。不得删除检查、放宽阈值或跳过来通过。

理由：门禁把 token 事实、结构不变量和分类证明固定在发布前，避免“先发布再补证据”。

### V. PDCA 与最小变更

变更采用 Plan-Do-Check-Act，每次只解决一个可验证的问题。

- Plan：写明问题、影响维度、证据来源、验收指标和回退条件。
- Do：新增带编号的迁移；只修改现有 token 的标签、证据、复核或索引。
- Check：对比变更前后的标签、证据、覆盖率、实体数和误报样例。
- Act：保留有效规则，回退误报规则，更新设计文档和覆盖率报告。

已发布的迁移不重写；新变更追加新编号。每次数据库变更必须同步更新
`analysis/semantic-coverage.md`、`analysis/tag-pdca.md` 和对应设计文档；
新增不变量必须同步加入 `check_schema.py`。

## Additional Constraints

### 覆盖率口径

主指标使用 `semantic_coverage.coverage_rate`：

- 分母：`base.mixed`、`base.letter`、`base.han_ideograph`；
- 分子：至少有一个非派生语义标签的 token；
- 不把标点、空白、符号、数字、组合标记、字节片段和特殊 token 混入主分母；
- 不能通过添加词表外 token 提高覆盖率；
- 实体覆盖单独报告，不并入语义覆盖率主指标。

### 已确认规则

- `ascii.*` 只作用于单个 ASCII 字符 token。
- `form.leading_space` / `form.trailing_space` 标记所有有对应边界空白的非空 token，
  不要求存在 canonical；`token_variants` 只表示有 canonical 的子集关系。
- `form.word_fragment` 只给有子词/词缀证据支持的 token；片段标签必须覆盖
  canonical 和空白变体，保持变体语义一致。
- 后缀分类器只标后缀 token；没有名称证据不得把结构复合词升级为 entity。
- 语言名称/关键字标签只作用于已有 token；共享控制关键字只打
  `programming.keyword`，语言特定标签留给特征关键字。
- 实体名录必须精确匹配已有 token；匹配不到保持 0，不补 token。

### 数据与许可

所有外部数据必须记录来源 URL、版本或摘要和许可。不得引入无法追溯来源的实体、
语言或领域名单。Qwen4 tokenizer 文件、词典、名录和语料的使用方式必须符合各自许可。

## Development Workflow

1. 从固定 Qwen4 revision 和当前数据库建立可审阅基线。
2. 在 `analysis/migrate-v2/` 追加迁移；不在迁移中修改 token 行。
3. 运行 Tokenizer gate、Schema gate、Lean gate 和链接检查。
4. 对比变更前后指标，检查至少一组正例和反例。
5. 更新设计文档、覆盖率报告和 PDCA 记录。
6. 用 selective commit 提交数据库、迁移、文档和证明；不夹带无关改动。

### 复核

- `token_reviews` 记录 scope、status、reason；它不替代证据。
- `needs_review` 可以保留标签，但发布时必须列出数量、scope 和原因。
- `excluded` 只表示该 scope 不采用，不自动删除其他维度标签。
- 无法修复的缺口写入“已知缺口”，不得用假标签填充。

### 非目标

- 不训练、替换或扩展 Qwen4 tokenizer。
- 不给语料中的每次出现打上下文标签。
- 不因为某个实体“应该存在”而新增词表 token。
- 不把派生属性计入语义覆盖率主指标。

## Governance

本宪章是项目治理的规范文本，优先于设计文档和实现细节。设计文档负责解释规则，
迁移和门禁负责执行规则；冲突时以本宪章为准。

### 修订程序

1. 提出变更理由、影响范围、证据和回退方案。
2. 按语义化版本决定版本号：
   - MAJOR：删除或重定义不可变原则；
   - MINOR：新增原则或实质性扩展治理规则；
   - PATCH：澄清、措辞和非语义修正。
3. 更新本文件、`CHARTER.md` 和相关设计文档。
4. 重跑受影响的 Lean 证明和全部发布门禁。
5. 由项目批准者确认后生效。
6. 批准前保持草案状态；批准后更新 `Ratified` / `Last Amended` 日期。

### 合规审查

每次发布必须核对：

- tokenizer gate 与 schema gate 均通过；
- token 行未增加、未改写；
- 非派生标签有证据；
- 覆盖率口径未被绕过；
- `needs_review` 和已知缺口已披露；
- 文档与数据库版本一致。

**Version**: 1.0.0 | **Ratified**: 2026-12-05 | **Last Amended**: 2026-12-05
