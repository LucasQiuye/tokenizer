# DuckDB 语义标签覆盖率

**状态** v7.5

语义覆盖以 `semantic_coverage` 视图为准：可语义判定的 token 为 `base.mixed`、`base.letter`、`base.han_ideograph`，共 **244,331** 个；其中 **131,814** 个有至少一个非派生语义标签，覆盖率 **53.95%**，共有 **363,496** 条非派生的打标关联。

分母排除了标点、空白、符号、数字、组合标记、字节片段和特殊 token；这些 token 不是词义单位。若仍按全部普通 token 248,044 计算，比率为 53.14%，但不再作为主指标。

| 维度 | 去重命中 |
| --- | ---: |
| 人类语言 | 82,401 |
| 词形 | 137,511 |
| 词性 | 42,637 |
| 操作符 | 154 |
| 实体 | 1,533 |
| 词汇构成 | 402 |
| 领域 | 23 |
| 数据格式 | 4 |
| 编程语言 | 1,367 |
| Lean 4 语法 | 422 |
| 中文标点 | 104 |

v5 增加复合词分解、短语标签和活动复合词；v6 将 `programming.*` 扩展到 138 个标签，并按 tokenizer 词表的语言名称/别名/语法关键字赋 2210 条关联、覆盖 1017 个 token。v6.3 将 53,598 个高置信前导空白 ASCII 子词片段标为 `form.word_fragment`；v6.6 再按系统词典边界补 646 个 `base.letter` 子词片段；v6.7 用中国行政区划名录补 36 个行政区划实体；v6.8 用国务院、国资委、中科院名录给 26 个现有 token 补政府/央企/研究机构标签。v7.0 把 560 个泛化中文变体按 CC-CEDICT 优先级回填到 `hans`/`hant`；用英文功能词、WordNet 屈折表和系统词典补 8,472 个 `language.en` token；新增 `punctuation.cjk` 派生标签覆盖 104 个纯中文标点 token。v7.1 新增 `language.en.word`，用功能词、WordNet 屈折例外和 WordNet 义项计数标记 22,206 个合法英文单词，与宽 `language.en` 的 39,658 个 token 区分。v7.2 新增 `lean4` 维度；v7.3 补入乘法符号 `×`；v7.4 新增 `lean4.math` 数学符号分组。当前 459 个 Lean 4 目录 token 中 210 个为 Qwen4 原生、249 个为补充目录；422 个 Qwen4 token 获得 456 条 `lean4.*` 关联，并同时补 `programming.lean`。`semantic_coverage` 视图返回 `eligible_tokens`、`covered_tokens`、`links` 和 `coverage_rate`。逐标签的直接命中和子类展开见 `tag_coverage` 视图：

v7.5 为大小写配对和 Lean 4 大写 token 补充 `language.en.word`，并为 `i` 及其空白变体补齐 `language.en`、`form.complete_word`、`language.en.length.1`；非派生关联增至 363,496，覆盖 131,814 个 token。

v7.7 新增派生目录 `common_alpha_tokens`（27,328 项）和 `domain_lexicon_tokens`（771 项），仅供历史选择性 tokenizer 使用，不写入 `tokens` / `token_tags`，因此标签语义覆盖率不变；旧选择性词表及产物已随路线切换删除。

```sql
SELECT dimension_id, tag_id, label_zh, assignable,
       direct_tokens, expanded_tokens
FROM tag_coverage
ORDER BY dimension_id, tag_id;
```

## 剩余缺口

- 实体 1,533 个（0.62%）；company 8、government 17、research 1；hospital、school、village、street 仍为 0。
- 语言维度仍只覆盖 zh/en/ja/ko；Cyrillic、Arabic、Thai、Greek、Devanagari 等脚本没有语言标签。
- `format` 仍只有 JSON，`domain` 仍只有 politics。
- 前导空白 ASCII 片段已补 `form.word_fragment`，但纯字母 token 中仍有 16,513 个没有任何非派生语义标签、45,756 个 `form.word_fragment`，需要子词/词模证据。
- `language.zh.undetermined` 仍有 5 个真正简繁冲突的单字：`么`、`宁`、`乾`、`沈`、`麽`。
- `language.en` 新增词不写 `pos.*`；英文词形仍不完整，词典未收的屈折和子词片段无法据此赋标。
- `language.en.word` 是证据可追溯的严格子集，不等于完整拼写词典：WordNet 义项计数为 0 的生僻合法词仍只保留宽 `language.en`。
