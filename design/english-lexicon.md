# 英文词典扩展

**状态** v7.7 已实施  
**迁移** [23-english-lexicon.sql](../analysis/migrate-v2/23-english-lexicon.sql) · [25-english-word.sql](../analysis/migrate-v2/25-english-word.sql) · [30-english-word-supplement.sql](../analysis/migrate-v2/30-english-word-supplement.sql) · [31-english-lowercase-catalog.sql](../analysis/migrate-v2/31-english-lowercase-catalog.sql) · [32-english-dictionary-and-domain-catalog.sql](../analysis/migrate-v2/32-english-dictionary-and-domain-catalog.sql)  
**实际库** [token-tags.duckdb](../analysis/token-tags.duckdb)

本方案补 `language.en` 与 `form.complete_word`，并删除对应的 `form.word_fragment`。词频门槛直接使用 Qwen tokenizer 的 `source_rank`，不引入外部频率语料。

## 证据来源

| 来源 | 用途 | 版本/摘要 |
| --- | --- | --- |
| `/usr/share/dict/words` | 系统词典词形、全大写缩写 | `wamerican 2020.12.07-4build1`，sha256 `9e66281f7e51445eab6857488ff6e3d768afffadb7fb1adbef5e4617bee4a53b` |
| WordNet 3.0 例外表 | 不规则屈折形（`children`、`was`、`went` 等） | sha256 `cbda5ea6eef7f36a97a43d4a75f85e07fccbb4f23657d27b4ccbc93e2646ab59` |
| NLTK Snowball stopwords | 英文功能词表 | sha256 `48c0e52d8b52546e827f53761fb30300c0ab94f70660d28bd65ba0a86270946b` |

## 赋标规则

对去首尾空白的纯 ASCII 字母 token：

1. **功能词**：NLTK stopwords 与系统词典的交集；单字母只保留 `a`、`I`。不设 rank 门槛。
2. **不规则屈折**：命中 WordNet `noun.exc`、`verb.exc`、`adj.exc`、`adv.exc` 的屈折形。不设 rank 门槛。
3. **常见词典词**：系统词典精确词形，规范形长度 ≥ 4，且同一 casefold 表面的最小 `source_rank` ≤ 100000。
4. **全大写缩写**：系统词典精确全大写词形，长度 ≥ 2，且该 token 自身的 `source_rank` ≤ 100000。

规则 3、4 使用 `source_rank` 作为常见度门槛：

- 前导空白变体与 canonical 共享同一个 casefold 规范形，取最小 rank，避免 ` the` 因表面变体被误判为低频。
- 全大写缩写使用自身 rank，避免 `ING` 这类小写片段把大写缩写一起抬进常见词。
- 通过 `token_variants` 把语义标签同步到前导/尾随空白变体。

命中后同时写入：

- `language.en`
- `form.complete_word`
- `language.en.length.1`

并删除该 token 及变体的 `form.word_fragment` 链接和证据。

## 合法英文单词

`language.en` 是“有英文证据”的宽标签，仍包含 `er`、`le`、`ar`、`al`、`es`、`ing`、`ent`、`com`、`per` 一类片段或缩写。v7.1 新增子标签：

```text
language
└── language.en
    └── language.en.word  合法英文单词
```

`language.en.word` 的条件：

1. token 去掉边界空白后是非空 ASCII 字母序列；
2. 至少命中一种独立词典证据：
   - 英文功能词：NLTK stopwords ∩ 系统词典，排除 contraction 片段，单字母只保留 `a`、`I`；
   - WordNet 3.0 屈折例外表；
   - WordNet 3.0 `cntlist.rev` 义项计数 > 0；
3. 同时带 `language.en` 和 `form.complete_word`；
4. 不得与 `form.word_fragment` 并存。

当前结果：

| 项 | 数量 |
| --- | ---: |
| `language.en` token | 39,661 |
| `language.en.word` token | 22,250 |
| 有英文证据但不是合法词 | 17,411 |
| `language.en.word` 证据行 | 22,647 |

### 大小写与 Lean 4 补充

30 号迁移补齐大小写配对和 Lean 4 大写 token 的 `language.en.word` 关联，共 21 个 canonical token 及 23 个空白变体：

- 小写形式：`i`、`char`、`fin`、`variables`、`kernel`、`eq`、`vars`、`sigma`、`mod`、`option`
- 首字母大写 / Lean 4 类型：`Mod`、`Char`、`Option`、`Fin`、`Variables`、`Kernel`、`Eq`、`Vars`、`Thunk`、`Sigma`、`Founded`

其中 `i` 及其两个空白变体原来没有任何英文标签，迁移同时补上 `language.en`、`form.complete_word` 和 `language.en.length.1`。`injection`、`binder` 是 Qwen4 词表外的 Lean 4 extension，无法写入 `token_tags`，历史上由已删除的选择性词表配置显式列出。补充证据统一记为 `manual_english_word_supplement_v1` / `english_word_case_variant_supplement`。

> **历史说明**：选择性 tokenizer 路线已删除；以下 31/32 号迁移的目录表仅保留在旧标签库中，不参与新 tokenizer 构建。

选择性词表侧，31 号迁移的 `english_lowercase_tokens` 目录为剩余 475 个没有 Qwen4 源小写形式的大写 `language.en.word` token 物化小写 extension（不写入 `tokens` / `token_tags`）；历史上由已删除的 `strict_english_word` 选择器纳入词表；每个小写 entry 的原始大写 token 与 `token_id` 保存在该表 `details` 的 `paired_token` / `paired_token_id` 字段。

32 号迁移新增 `common_alpha_tokens`（27,328 项）派生目录，直接取 Qwen4 源 token 中纯 ASCII 字母、无边界空白、`source_rank ≤ 100000` 的条目（排除 20 个 Lean 4 拆分目录项字符串），覆盖 `language.en.word` 与系统词典证据未覆盖的常见词、技术术语、缩写和代码标识符（如 `pipeline`、`software`、`algorithm`、`lines`、`Avg`、`Max`、`Std`、`GPU`、`pid`、`nano`、`src`、`ViewController`）；不改写 `language.en.word` 标签及其形式化证明。同迁移的 `domain_lexicon_tokens`（771 项）覆盖软件/ML、物理术语和单字符符号。二者均为历史选择性词表的目录，旧路线已移除。

典型反例（只有宽 `language.en`，没有 `language.en.word`）：

```text
er, le, ar, al, es, ing, ent, com, per
```

典型正例：

```text
the, dog, run, ion, ate, children, went
```

证明见 [formalization/EnglishWordClassification.lean](../formalization/EnglishWordClassification.lean)：

- `Valid` 必须来自功能词、屈折例外或义项计数之一；
- `Partial` 没有任何证据，且 `Partial → ¬ Valid`；
- 样本证明 `the`、`dog`、`run`、`ion`、`ate` 合法，`er`、`le`、`ar`、`al`、`ing`、`ent`、`com`、`per` 不合法。

## 当前结果

| 项 | 数量 |
| --- | ---: |
| 规则新增英文 token | 8,472 |
| 新增 `language.en` 关联（含空白变体闭包） | 9,281 |
| 新增 `form.complete_word` 关联 | 8,568 |
| `language.en` token | 39,661 |
| `form.complete_word` token | 51,208 |
| 纯字母 token | 104,164 |
| 纯字母 `form.word_fragment` | 45,756 |
| 纯字母无任何非派生语义标签 | 16,513 |

典型修正：

| token | 修正前 | 修正后 |
| --- | --- | --- |
| `the`、`this`、`was`、`you` | `form.word_fragment` | `language.en` + `form.complete_word` |
| `a`、`I` | 无语义标签 | `language.en` + `form.complete_word` |
| `dogs`、`runs` | `form.word_fragment` | `language.en` + `form.complete_word` |
| `USA`、`CPU`、`HTML`、`NASA` | `form.word_fragment` | `language.en` + `form.complete_word` |

## 已知限制

- `/usr/share/dict/words` 收录缩写和古旧词，`cont`、`ions`、`trans` 一类条目仍可能被标为完整词；这是词典证据的直接结果，未用启发式过滤。
- 功能词表只覆盖 NLTK stopwords 与系统词典的交集；短介词 `per`、`via` 等通过显式补充进入功能词表。
- 新增 token 不写 `pos.*`，因为该批没有可靠词性证据；`pos.*` 仍只来自 WordNet/JMdict。
- 剩余纯字母片段仍需子词/词模证据，不能用词典缺失反推词片段。

## 证明与校验

- 英文/标点结构不变量由 `analysis/check_schema.py` 检查：132/132。
- `language.en.word` 必须同时带 `language.en` 与 `form.complete_word`，且不得与 `form.word_fragment` 并存。
- `language.en` 必须伴随 `form.complete_word`。
- 英文新增标签全部有 `tag_evidence`，`source`/`locator` 非空。
