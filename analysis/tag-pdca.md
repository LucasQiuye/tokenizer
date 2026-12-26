# Token 打标 PDCA 记录

> 本文件记录 v1 的盘点与 PDCA 过程。v2 表结构和迁移结果见 [design/tag-database.md](../design/tag-database.md) 与 [design/tagging-scheme.md](../design/tagging-scheme.md)。

Plan 阶段按词典词条、编译器或格式规范、Unicode 字符属性补足已有分类。Do 阶段逐组写入证据。Check 阶段核对引用、证据和基础标签唯一性。首轮实体覆盖不变，Act 阶段补查 WordNet 明确标为实例的专名。再重跑各组规则，比较新增关联、证据和维度覆盖。

| 轮次 | 规则组 | 新增标签关联 | 新增证据 |
| ---: | --- | ---: | ---: |
| 1 | 词典和术语证据 | 48,384 | 50,872 |
| 1 | 编程语言、JSON 和词片段 | 342 | 471 |
| 1 | 英文词典词性 | 41,664 | 41,664 |
| 1 | Unicode 文字系统 | 373,283 | 373,283 |
| 2 | 词典和术语证据 | 0 | 0 |
| 2 | 编程语言、JSON 和词片段 | 0 | 0 |
| 2 | 英文词典词性 | 0 | 0 |
| 2 | Unicode 文字系统 | 0 | 0 |
| 2 | 专名实例补查 | 2,664 | 2,664 |
| 3 | 词典和术语证据 | 0 | 0 |
| 3 | 编程语言、JSON 和词片段 | 0 | 0 |
| 3 | 英文词典词性 | 0 | 0 |
| 3 | Unicode 文字系统 | 0 | 0 |
| 3 | 专名实例补查 | 0 | 0 |
| 4 | 词典和术语证据 | 0 | 0 |
| 4 | 编程语言、JSON 和词片段 | 0 | 0 |
| 4 | 英文词典词性 | 0 | 0 |
| 4 | Unicode 文字系统 | 0 | 0 |
| 4 | 专名实例补查 | 0 | 0 |

已达到固定输入下的收敛条件。最后两轮均没有新增标签、证据或维度覆盖变化。

| 维度 | 运行前命中 | 已命中 | 当前规则未获证据 | 不适用 |
| --- | ---: | ---: | ---: | ---: |
| 人类语言 | 74,363 | 75,983 | 171,117 | 1,220 |
| 基础类别 | 248,320 | 248,320 | 0 | 0 |
| 实体 | 166 | 1,469 | 245,631 | 1,220 |
| 数据格式 | 6 | 10 | 247,090 | 1,220 |
| 文字系统 | 0 | 247,100 | 0 | 1,220 |
| 编程语言 | 123 | 276 | 246,824 | 1,220 |
| 词形 | 30,377 | 42,164 | 204,936 | 1,220 |
| 词性 | 0 | 42,058 | 205,042 | 1,220 |
| 词汇属性 | 166 | 1,469 | 245,631 | 1,220 |
| 词汇构成 | 70 | 250 | 246,850 | 1,220 |
| 领域 | 5 | 23 | 247,077 | 1,220 |

文字系统是字符属性。Latin、Han 等属性可以缩小待评估集合，语言标签依赖独立证据。

`token_dimension_assessment` 视图可按原始 token 和维度查到三个评估状态。`no_evidence` 表示本批已加载的证据没有匹配到该维度，后续词典和语料可继续扩展覆盖。


## v2 复合词与短语

v2 的复合词/短语 PDCA 见 [design/compound-phrases.md](../design/compound-phrases.md)。5 轮后短语候选和活动复合候选均为 0；最终 63 条短语标签、295 个 `formation.compound` token、446 条复合部件记录、76,838 个 token 有语义标签。


## v6 编程语言目录

`programming` 维度从 4 个标签扩展到 138 个，覆盖软件、脚本、GPU/着色器、硬件描述、标记、数据、查询、构建语言和通用语法关键字。修正：这里的 token 是 tokenizer 词表 token，不是语料出现位置，因此按 token 文本的语言名称/别名/关键字赋标，不要求代码语料。当前 1017 个 token 带 2210 条关联；标签为 `lexical` / `scope = universal`。v6.3 另给 53,598 个前导空白 ASCII 子词片段加 `form.word_fragment`，补 4 个索引，并把单字母语言名加入复核队列。详见 [design/programming-languages.md](../design/programming-languages.md)。


## v6.4 ASCII 单字符

`ascii.*` 从“token 中任意位置包含 ASCII 字符”改为“token 本身只有一个 ASCII 字符”。ASCII 标签从 168,923 个 token 收敛到 128 个单字符 token（365 条关联）；多字符 token 不再带 `ascii.*`。该维度是派生属性，不影响语义覆盖率。


## v6.5 边界空白

`form.leading_space` / `form.trailing_space` 从“仅 canonical 变体”扩展为“所有有前导/尾随空白的非空 token”。前导空白 token 从 26,331 增至 106,149；尾随空白仍为 0。`token_variants` 保留为有 canonical 的 26,331 个子集关系。英语非复合词中无前后空白的 token 现在可直接用标签筛出：8,804 个。


## v6.6 词典片段与实体复核

按 `/usr/share/dict/words` 的边界出现次数，给 646 个高置信 `base.letter` 子词片段补 `form.word_fragment`；`form.word_fragment` 达到 54,244。另将 87 个多实体类型或常见词实体名加入 `entity` 复核队列。语义覆盖 131,404 / 244,331 = 53.78%。


## v6.7 行政区划名录

用 `modood/Administrative-divisions-of-China` 的 `pcas-code.json` 对词表做精确名称匹配，给 143 个 token 补 province/city/county/town 行政区划标签。实体覆盖从 1,472 增至 1,508；town 3 个，village 0 个，street 0 个。语义覆盖 131,407 / 244,331 = 53.78%。


## v6.8 机构名录

用国务院组织机构、国务院国资委央企名录、中国科学院机构名录，对现有词表 token 做精确/官方简称匹配，补 17 个 government、8 个 company、1 个 research 标签。实体覆盖 1,533；语义覆盖 131,417 / 244,331 = 53.79%。


## v7.0 简繁、英文与中文标点

简繁：CC-CEDICT 多形式词头按 `hans`/`hant`/`shared`/`undetermined` 优先级收敛。`{hans, shared}` → `hans`，`{hant, shared}` → `hant`，`{hans, hant}` → `undetermined`。560 个泛化 `language.zh.undetermined` 重新分配；剩余 5 个真正冲突单字（`么`、`宁`、`乾`、`沈`、`麽`）。

英文：功能词（NLTK stopwords ∩ 系统词典，单字母仅 `a`/`I`）、WordNet 不规则屈折、系统词典常见词（长度 ≥ 4，聚合最小 `source_rank` ≤ 100000）和全大写缩写（自身 rank ≤ 100000）。新增 8,472 个 token；`language.en` 39,658，`form.complete_word` 51,204，`form.word_fragment` 降到 46,075。

中文标点：新增 `punctuation` 维度和派生标签 `punctuation.cjk`，规则为 `base.punctuation` 且每个字符属于固定 41 个 CJK/全角标点码位；覆盖 104 个 token（41 单字符 + 63 组合）。不写证据，不计入语义覆盖率。

门禁：`check_schema.py` 129/129；`check_tokenizer_gate.py` 9/9；Lean 8/8（新增 `PunctuationClassification.lean`）。语义覆盖 131,709 / 244,331 = 53.91%。


## v7.1 合法英文单词

新增 `language.en.word`，作为宽 `language.en` 的严格子标签。证据为：NLTK stopwords ∩ 系统词典的功能词、WordNet 屈折例外表、WordNet `cntlist.rev` 义项计数 > 0。要求 token 表面非空且全为 ASCII 字母，同时带 `language.en` 与 `form.complete_word`，不得与 `form.word_fragment` 并存。

结果：`language.en` 39,658 个，其中 `language.en.word` 22,206 个，17,452 个有英文证据但不是合法词。新增 22,603 条证据行；语义覆盖率不变（53.91%），非派生关联从 340,349 增至 362,555。

证明：新增 `formalization/EnglishWordClassification.lean`，证明 `Valid` 必须来自三类证据之一，`Partial → ¬ Valid`，并给出 `the`/`dog`/`run`/`ion`/`ate` 与 `er`/`le`/`ar`/`al`/`ing`/`ent`/`com`/`per` 的正反例。Schema 门禁 132/132，Lean 9/9。


## v7.5 英文大小写配对补充

30 号迁移为 21 个 canonical source token 及 23 个空白变体补 `language.en.word`：`i`、`char`、`fin`、`variables`、`kernel`、`eq`、`vars`、`sigma`、`mod`、`option`，以及 Lean 4 大写 token `Mod`、`Char`、`Option`、`Fin`、`Variables`、`Kernel`、`Eq`、`Vars`、`Thunk`、`Sigma`、`Founded`。其中 `i` 及其两个空白变体同时补 `language.en`、`form.complete_word`、`language.en.length.1`；`injection`、`binder` 是 Qwen4 词表外的 Lean 4 extension，由选择性词表的 `strict_english_word` 选择器显式纳入。

结果：`language.en` 39,661 个，`language.en.word` 22,250 个（22,647 条证据行），17,411 个有英文证据但不是合法词。语义覆盖变为 131,814 / 244,331 = 53.95%，非派生关联 363,496 条；Schema 门禁 181/181，选择性 tokenizer 总 ID 12,760（`strict_english_word` 6,482）。


## v7.6 英文小写补充词表

31 号迁移新增派生目录 `english_lowercase_tokens`：对 475 个没有 Qwen4 源小写配对的 `language.en.word` 大写 token 生成小写形式（含 `referred`、`implied`、`gop`、`trod` 等），不写入 `tokens` / `token_tags`。选择性配置新增非 protected 的 `english_lowercase` catalog，并以 `catalog` 条件纳入 `strict_english_word`。

结果：选择性 tokenizer 总 ID 13,235（source 12,392 + extension 658 + byte 152 + special 33）；`strict_english_word` 6,957；extension 658 = Lean 4 目录 183 + 英文小写 475；protected 339。所有大写开头的 `strict_english_word` token 都有小写 counterpart。`check_selective_tokenizer.py` PASS。


## v7.7 常见字母与领域词表目录

32 号迁移新增两张派生目录表，不写入 `tokens` / `token_tags`：

- `common_alpha_tokens`（27,328 项）：直接从 `tokens` 生成的 Qwen4 源 token 子集，规则为纯 ASCII 字母、无边界空白、`source_rank ≤ 100000`，排除 20 个 Lean 4 拆分目录项字符串；覆盖常见词、技术术语、缩写（`pid`、`nano`、`src`）与代码标识符（`ViewController`）；由新选择器 `common_alpha_word` 纳入。
- `domain_lexicon_tokens`（771 项）：人工复核的软件/ML（416）、物理（244）和单字符符号（111）词表；320 项命中源 token，451 项物化为 extension（33 项复用已有 `english_lowercase` / `lean4` extension origin）；由新选择器 `domain_lexicon` 纳入。

结果：选择性 tokenizer 总 ID 34,569（source 33,308 + extension 1,076 + byte 152 + special 33）；`common_alpha_word` 27,328、`domain_lexicon` 771；protected 339。语义标签覆盖率不变（131,814 / 244,331 = 53.95%，非派生关联 363,496）。`check_schema.py` 206/206、`check_tokenizer_gate.py` 9/9、`check_selective_tokenizer.py` PASS（19 个 roundtrip 样例）。

> **历史说明**：选择性 tokenizer 路线、生成脚本、配置、词表产物与检查脚本已删除；以上 v7.5–v7.7 记录仅作为历史标签库变更日志保留。当前 tokenizer 路线见 `design/byte-level-lm.md` 与 `typed_tokenizer/`。
