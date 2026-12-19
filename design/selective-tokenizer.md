# 选择性小词表 Tokenizer 设计

**状态** v1.7 已确认并生成（含 Emoji、Lean 4 独立词表、日文假名与标点、math 分组与 Qwen4 命名特殊标记）  
**目标** 从 Qwen4 原词表中按选择器取并集，默认保持原始 `source_rank` 顺序；Emoji 可用 `order_rank` 覆盖，生成连续的新 ID。  
**相关** [qwen4-small-tokenizer.md](qwen4-small-tokenizer.md) · [tagging-scheme.md](tagging-scheme.md)  
**配置** [qwen4-selective.toml](../configs/qwen4-selective.toml) · **构建** [build_selective_tokenizer.py](../analysis/build_selective_tokenizer.py)

## 1. 选择器

选择器互相独立；一个 token 可以同时命中多个选择器。最终词表按 `token_id` 去重，再按 `order_rank` 升序排列（默认等于 `source_rank`，Emoji 可覆盖）。选择器只决定“是否入选”，不改变顺序。

### 1.1 严格英文单词

基础条件：

```text
language.en.word
```

两个口径：

| 口径 | 额外条件 | token 数 |
| --- | --- | ---: |
| canonical | 排除 `form.leading_space`、`form.trailing_space` | 6,459 |
| surface | 不排除边界空白变体 | 22,206 |

**已选：canonical 6,459。** 排除前导/尾随空白变体；surface 22,206 作为备选，适合需要直接复用 ` word` 形态的场景。

### 1.2 ASCII 单符号

`ascii.*` 只作用于单字符 ASCII token，因此不需要额外长度条件。

| 口径 | 规则 | token 数 |
| --- | --- | ---: |
| all | `any_tag_prefix = ["ascii."]` | 128 |
| printable | `ascii.printable` | 95 |
| punctuation | `ascii.punctuation` | 32 |

**已选：all 128。** 如果“单符号”严格指标点/符号，可改用 punctuation 32；其余 ASCII token 仍会由字节回退补入。

### 1.2b Lean 4 独立词表

```toml
[[selectors]]
id = "lean4_independent"
label = "Lean 4 独立词表"
source = "lean4"
```

选择器顺序位于 ASCII 之后。

- `lean4_tokens` 目录共 459 项。
- 177 项在 Qwen4 中有 exact token，作为普通 token 入选。
- 33 项只有前导/尾随空白 surface，没有 exact token；为保留规范化文本，作为 exact token 加入。
- 249 项不在 Qwen4 中，作为 exact token 加入。
- 以上 282 个 exact token 都不拆分、不进入 BPE merge。
- Qwen4 原生 token 按原 `order_rank` 排序；exact token 的 ID 位于普通 token 和 33 个命名特殊 token 之后。
- 由于 tiktoken 的特殊 token 匹配会优先匹配前缀（例如 `#check` 会截断 `#check_assertions`），exact token 使用 [selective_tokenizer_runtime.py](../analysis/selective_tokenizer_runtime.py) 的最长匹配包装器，而不是直接塞进 tiktoken `special_tokens`。

**已选：全部 382 项，不拆连接词/复合词。**

### 1.3 中文字符（单字符）

```text
base.han_ideograph
char_length = 1
```

两种口径：

| 口径 | 额外条件 | token 数 |
| --- | --- | ---: |
| all Han | 无 | 5,425 |
| Chinese | `any_tag_prefix = ["language.zh."]` | 5,253 |

**已选：all Han 5,425。** 比 Chinese 5,253 多 172 个，主要是日文专用汉字（如 `読`、`広`）或未进入 CC-CEDICT 的字；该口径把“所有汉字字形”都纳入词表。

### 1.4 简体中文（单字符）

```text
base.han_ideograph
char_length = 1
any_tags = ["language.zh.hans", "language.zh.shared"]
```

| 口径 | 条件 | token 数 |
| --- | --- | ---: |
| usable | `hans` 或 `shared` | 4,269 |
| strict | 只 `hans` | 1,854 |

**已选：usable 4,269。** `shared` 是简繁同形字（如 `中`、`人`），在简体文本中同样合法；只取 `hans` 会漏掉大量常用字。

### 1.5 Emoji

```text
unicode_property = "Emoji_Presentation"
strip_leading_space = true
rank_mode = "min_surface_variant"
```

Qwen4 原词表有 11 个 `Emoji_Presentation` token，去掉前导空格并去重后为 **7 个**。这 7 个 token 只在词表中保留无空格形式；其中 3 个使用前导空格变体的较早 `source_rank` 作为排序用的 `order_rank`。详见第 8 节。

### 1.6 日文假名（单字符）

```text
char_length = 1
unicode_ranges = [[0x3040, 0x309F], [0x30A0, 0x30FF]]
```

选择 Qwen4 中只含一个字符、且落在平假名/片假名 Unicode 区的 token，共 **166 个**（U+3040–309F 81 个，U+30A0–30FF 85 个）。不按 `script.hiragana`/`script.katakana` 标签选择：该标签还会命中 18 个半角片假名，并漏掉标记为 `script.common` 的 `゜`、`・`、`ー`。

### 1.7 日文常用标点

```text
texts = ["。", "、", "「", "」", "『", "』", "？", "！", "（", "）", "【", "】", "…", "‥", "〜", "～", "々"]
```

精确选择 **17 个** Qwen4 单字符 token。`・`、`ー` 已包含在 1.6 的假名区；`ゝ`、`ヾ` 不在 Qwen4 词表中。`々` 是叠写符而非 Unicode 标点，也按日文常用标点一并纳入。

## 2. 并集规模

以下数量是选择器命中数，不含字节回退和特殊 token：

| 组合 | 命中 token |
| --- | ---: |
| 严格英文 canonical + ASCII all + Chinese 单字 + 简体 usable | 11,838（备选） |
| 严格英文 surface + ASCII all + Chinese 单字 + 简体 usable | 27,585（备选） |
| 严格英文 canonical + ASCII all + all Han + 简体 usable + Emoji | 12,017（旧版） |
| 上述 + Lean 4 独立词表 | 12,120（旧版） |
| **上述 + Lean 4 独立词表 + 日文假名与标点** | **12,303（已选）** |

说明：

- 英文与 ASCII 有 2 个重叠（`a`、`I`），已去重。
- 简体 usable 是 all Han 的子集，不增加并集大小，只作为归因标签。
- Emoji 选择器增加 7 个去重后的无前导空格 token。
- 日文假名选择器增加 166 个 token，日文常用标点选择器增加 17 个 token；两者与已有选择器无重叠。
- 若 ASCII 只取 punctuation 32，命中数会减少，但字节回退仍会补入其余 ASCII 字节。

### 2.1 选择器重叠对最终词表的影响

- ASCII all 是 256 单字节回退的子集。ASCII 选择器取 all 还是 punctuation **不改变最终普通 token 集合**，只改变 `selectors` 归因。因为字节回退始终补入 256 个单字节。
- 简体单字是 all Han 的子集。`hans` 还是 `hans+shared` **不改变最终普通 token 集合**，只改变“简体”归因。all Han 选择器已经包含全部 5,425 个 token，简体 4,269 是它的子集。
- 真正改变最终词表的选择器只有：
  - 英文 canonical（6,459）还是 surface（22,206）；
  - 中文单字 Chinese（5,253）还是 all Han（5,425）。当前已选 all Han。
- Emoji 选择器只增加 7 个 token；其中 3 个使用前导空格变体的较早 rank 作为 `order_rank`，详见第 8 节。
- 日文假名选择器增加 166 个 token；日文常用标点选择器增加 17 个 token。
- Lean 4 选择器增加 459 个目录项：177 个 Qwen4 exact token、33 个 Qwen4 surface-only exact token、249 个 supplemental exact token；并集净增 103 个普通 token。
- `merge_closure` 会额外补入 BPE 合并依赖：加入日文假名与标点后净增 7 个 2 字节前缀 token（`e380`、`e381`、`e382`、`e383`、`efbc`、`efbd`、`e280`），因此最终数量以构建结果为准。

## 3. 字节回退与 BPE 依赖

### 3.1 字节回退

byte-level BPE 必须保留全部 **256 个单字节 token**。ASCII all 已包含 128 个，因此普通 token 实际会增加 **128 个非 ASCII 单字节 token**。

| 模式 | 选择器命中 | 加上 256 字节后的普通 token | 普通 + 特殊 + exact |
| --- | ---: | ---: | ---: |
| canonical + Chinese（备选） | 11,838 | 11,966 | 11,971 |
| surface + Chinese（备选） | 27,585 | 27,713 | 27,718 |
| canonical + all Han（未含 Emoji） | 12,010 | 12,138 | 12,143 |
| canonical + all Han + Emoji（旧版） | 12,017 | 12,145 | 12,150 |
| canonical + all Han + Emoji + Lean 4（旧版） | 12,120 | 12,248 | 17,329 |
| **canonical + all Han + Emoji + Lean 4 + 日文假名与标点（已选）** | **12,303** | **12,431** | **17,519** |

### 3.2 BPE 合并依赖

有两种模式：

| 模式 | 行为 | 适用 |
| --- | --- | --- |
| `bytes_only` | 只补 256 个单字节 | 词表分析、演示；不保证多字节 token 能被 BPE 生成 |
| `merge_closure` | 补选中 token 的 BPE 合并前序依赖 | **已选**，可运行 tokenizer |

`merge_closure` 会增加入选 token 数，必须在 manifest 中记录每个补入 token 的原因：`selector`、`byte_fallback`、`merge_dependency`。

## 4. 配置

```toml
schema_version = 1
name = "qwen4-selective-v1"
algorithm = "byte_level_bpe"

[source]
repo_id = "Qwen/Qwen4-35B-A3B"
revision = "849378c8db0d4537b7c6731738147378729d8920"
mergeable_ranks_file = "assets/qwen4-35b-a3b/tiktoken.model"
mergeable_ranks_sha256 = "0962a705e31bbe4a227efd28017240ad97378a5aeb16ea0fa0b818048dda7315"

[vocabulary]
selection = "selectors"
order = "order_rank"
dedupe = "token_id"
byte_fallback = "all_256"
dependency_mode = "merge_closure"
include_special_tokens = true
special_tokens_after_ordinary = true

[[selectors]]
id = "strict_english_word"
label = "严格英文单词"
any_tags = ["language.en.word"]
not_tags = ["form.leading_space", "form.trailing_space"] # canonical
# surface 模式删除 not_tags

[[selectors]]
id = "ascii_single"
label = "ASCII 单符号"
any_tag_prefix = ["ascii."]
# 只要标点：any_tags = ["ascii.punctuation"]

[[selectors]]
id = "lean4_independent"
label = "Lean 4 独立词表"
source = "lean4"
# 382 项目录；138 Qwen4 exact + 33 surface-only exact + 211 supplemental exact

[[selectors]]
id = "han_single"
label = "中文字符（单字符）"
base = ["han_ideograph"]
char_length = 1
# 全部汉字；如只要中文字符，加 any_tag_prefix = ["language.zh."]

[[selectors]]
id = "emoji_presentation"
label = "Emoji"
unicode_property = "Emoji_Presentation"
strip_leading_space = true
rank_mode = "min_surface_variant"

[[selectors]]
id = "zh_hans_single"
label = "简体中文（单字符）"
base = ["han_ideograph"]
char_length = 1
any_tags = ["language.zh.hans", "language.zh.shared"]
# strict：any_tags = ["language.zh.hans"]

[[selectors]]
id = "ja_kana_single"
label = "日文假名（单字符）"
char_length = 1
unicode_ranges = [[0x3040, 0x309F], [0x30A0, 0x30FF]]

[[selectors]]
id = "ja_punctuation"
label = "日文常用标点"
texts = ["。", "、", "「", "」", "『", "』", "？", "！", "（", "）", "【", "】", "…", "‥", "〜", "～", "々"]
```

## 5. 输出

1. 普通 token 按 `order_rank` 升序（默认等于 `source_rank`）。
2. 新 ID 从 0 连续分配；`order_rank` 必须严格递增。`source_rank` 在 Emoji rank override 项上可能不递增。
3. 特殊 token 排在所有普通 token 之后，保持既有相对顺序。
4. 输出：
   - `vocab.jsonl`：`new_id`、`source_rank`、`order_rank`、`source_token_id`、`bytes_hex`、`text`、`selectors`、`reasons`
   - `manifest.json`：来源 revision/hash、选择器统计、去重数、字节回退数、依赖补入数、最终总数
   - `lean4.jsonl`：459 个 Lean 4 目录项及其 `new_id`、roles、origin、external 标记
   - 新 tokenizer 配置：预切分规则、特殊 token、普通 token 数、exact token 映射
5. 每个入选 token 至少有一个 `reason`：
   - `selector:<id>`
   - `byte_fallback`
   - `merge_dependency`
6. 重复运行相同配置必须得到相同的集合、顺序和 ID。

## 5.1 已生成结果

已按本方案生成：

```text
configs/qwen4-selective.toml
analysis/build_selective_tokenizer.py
analysis/out/qwen4-selective/tiktoken.model
analysis/out/qwen4-selective/vocab.jsonl
analysis/out/qwen4-selective/manifest.json
analysis/out/qwen4-selective/runtime.json
analysis/out/qwen4-selective/lean4.jsonl
analysis/selective_tokenizer_runtime.py
analysis/check_selective_tokenizer.py
```

| 项 | 数量 |
| --- | ---: |
| strict_english_word（canonical） | 6,459 |
| ascii_single | 128 |
| lean4_independent（459 项） | 177 Qwen4 exact + 33 Qwen4 surface-only + 249 supplemental exact |
| han_single（all Han） | 5,425 |
| emoji_presentation（去重后） | 7 |
| zh_hans_single（hans+shared） | 4,269 |
| ja_kana_single | 166 |
| ja_punctuation | 17 |
| 选择器并集 | 12,303 |
| 256 单字节回退后 | 12,431 |
| merge_closure 补入 | 4,773 |
| 普通 token | 17,204 |
| 特殊 token | 33 个命名特殊 token |
| exact Lean 4 token | 282 |
| 总 token | 17,519 |

构建脚本对普通入选多字节 token 做单 token BPE 可达性检查；exact Lean 4 token 不走 BPE，由 `SelectiveTokenizer` 最长匹配。`tiktoken.model` 按 `order_rank` 排序，`order_rank` 严格递增，普通 `new_id` 连续。运行方式：

```bash
PYTHONPATH=/tmp/duckdb_py python3 analysis/build_selective_tokenizer.py
```

生成的模型应通过 `SelectiveTokenizer` 加载；底层普通 token 仍是 tiktoken：

```python
from pathlib import Path
from analysis.selective_tokenizer_runtime import SelectiveTokenizer

out = Path("analysis/out/qwen4-selective")
enc = SelectiveTokenizer.load(out)
```

`SelectiveTokenizer` 负责最长匹配 exact Lean 4 token，其余文本交给底层 tiktoken。

注意：原 `Qwen4Tokenizer` 类硬编码 `248320` 和 276 个特殊槽，不能直接加载这个小词表；直接构造 `tiktoken.Encoding` 也只覆盖普通 token 和特殊 token，不会识别 exact Lean 4 token。

运行运行时检查：

```bash
python3 analysis/check_selective_tokenizer.py
```

当前结果：

```text
vocab: 17,519
roundtrip samples: 10
selected tokens checked as single ids: 12,303
special tokens checked: 33
exact Lean 4 tokens: 282
PASS
```

### 5.2 `text = null` 的字节 token

`vocab.jsonl` 当前有 **509 条** `text = null`：

| 字节长度 | 数量 | 示例 |
| --- | ---: | --- |
| 1 字节 | 128 | `a1`、`a2`、`ff` |
| 2 字节 | 380 | `bbbf`、`82ac`、`f09f` |
| 3 字节 | 1 | `f09f98` |
| **合计** | **509** | |

原因：

- 这些字节单独不能严格 UTF-8 解码，例如 `a1` 是 continuation byte，`f09f` 是 emoji 的 UTF-8 前缀。
- 它们不是文本 token，`bytes_hex` 才是权威内容。
- 它们是 byte-level BPE 的必要组成：
  - 1 字节项来自 `byte_fallback`：保留全部 256 个单字节 token；
  - 2/3 字节项来自 `merge_closure`：多字节 token 的合并前序片段。

生成原因分布：

| `reasons` | 数量 |
| --- | ---: |
| `merge_dependency` | 381 |
| `byte_fallback` + `merge_dependency` | 78 |
| `byte_fallback` | 50 |
| **合计** | **509** |

这些记录：

- `selectors = []`，不是分类器选中的语义 token；
- 没有重复 `bytes_hex`；
- 不能删除，否则会破坏任意字节编码、非法 UTF-8 处理和部分多字节 token 的 BPE 可达性。

展示时建议显示 `\xA1`、`\xF0\x9F` 等字节形式，而不是显示 `null` 或空字符串。

## 6. 验收

- 选择器命中数与上表一致。
- 并集去重后按 `order_rank` 严格递增；`source_rank` 对 Emoji rank override 项可能不递增。
- 256 个单字节 token 全部存在。
- `merge_closure` 下，选中的多字节 token 都可由 BPE 生成。
- 中文、英文、日文、代码、表情、空白往返测试通过。
- 特殊 token ID 连续、唯一，位于普通 token 之后；exact Lean 4 token 位于特殊 token 之后，且每个都能单 ID 编解码。

## 7. 已确认口径

| 项 | 已选结果 |
| --- | --- |
| 英文 | canonical 6,459 |
| ASCII | all 128 |
| 中文单字 | all Han 5,425 |
| Emoji | 无前导空格、去重 7 个；rank 取前导空格变体的较小值 |
| 简体单字 | `hans + shared` 4,269 |
| 日文假名 | 单字符 166 个；Unicode 区 U+3040–309F、U+30A0–30FF |
| 日文标点 | 精确 17 个；含叠写符 `々` |
| Lean 4 | 459 项目录；177 Qwen4 exact + 33 surface-only exact + 249 supplemental exact；math 分组 136 个；不拆分 |
| BPE 依赖 | `merge_closure` |

最终生成结果：

```text
选择器并集             12,303
+ 256 单字节回退       12,431
+ merge_closure         4,773
= 普通 token            17,204
+ 特殊 token               33
+ exact Lean 4 token       282
= 总 token              17,519
```

配置、构建脚本、运行时检查和生成结果均已落盘；`analysis/check_selective_tokenizer.py` 的运行时检查为 PASS。

## 8. Emoji

Emoji 已纳入选择器，规则是：

- Unicode property：`Emoji_Presentation`
- 去掉前导空格
- 按去空格后的文本去重
- rank 取同文本各变体中的**最小 `source_rank`**

Qwen4 原词表有 11 个 `Emoji_Presentation` token：

```text
🙂 😉 😀 ✅ ✨ ⭐ 😊
 🙂  😉  😀  ✅
```

去空格后去重为 **7 个**：

| emoji | source_rank | order_rank | 说明 |
| --- | ---: | ---: | --- |
| `🙂` | 169,171 | 26,594 | 使用 ` 🙂` 的较早 rank |
| `😉` | 169,371 | 54,062 | 使用 ` 😉` 的较早 rank |
| `😀` | 169,706 | 87,209 | 使用 ` 😀` 的较早 rank |
| `✅` | 169,286 | 169,286 | 无空格版本 rank 更小 |
| `✨` | 169,379 | 169,379 | 无变体 |
| `⭐` | 169,575 | 169,575 | 无变体 |
| `😊` | 169,638 | 169,638 | 无变体 |

前导空格版本本身不进入词表；只使用它的 rank 作为 `order_rank`。因此：

- `vocab.jsonl` 同时记录 `source_rank` 和 `order_rank`；
- `tiktoken.model` 按 `order_rank` 排序；
- `source_rank` 在这 3 个 emoji 上不再单调，这是有意为之；
- `manifest.json` 的 `rank_overrides` 记录来源和覆盖值。

Emoji 仍然可以按字节回退编码；但选中的 7 个 emoji 现在也会作为单 token 出现。
