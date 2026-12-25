# 选择性小词表 Tokenizer 设计（精确词表模型）

**状态** v2.1 已实现并生成
**模型** 精确匹配词表 + 256 字节回退；编码为最少 token 分段，解码为拼接字节
**配置** [qwen4-selective.toml](../configs/qwen4-selective.toml) · **构建** [build_selective_tokenizer.py](../analysis/build_selective_tokenizer.py) · **运行** [selective_tokenizer_runtime.py](../analysis/selective_tokenizer_runtime.py)

## 1. 模型

选择性词表不是"从源 BPE 词表里剪出来的 BPE"，而是三个正交的定义：

| 维度 | 定义 |
| --- | --- |
| token | 字节串（身份即 `bytes`）；`text`、字符数、Unicode 属性、标签都是派生视图 |
| 词表 | `V = selected_source ∪ extension ∪ bytes256 ∪ special` |
| 编码 | 允许的 special 单独切分；其余跨度在 `V` 上求**最少 token 数**的分段，单字节永远可回退 |
| 解码 | 按 ID 拼接字节；`decode(encode(x)) = x` 由构造保证 |

不变量：词表中每个非 special token `t` 满足 `encode(t) = [id(t)]`（自身编码为单 ID）；任意字节串可往返；编码结果与 ID 顺序无关。

OOV 文本仍可无损编码：未被词表 token 覆盖的跨度退化为单字节 token。词表之外没有动态子词合并。

## 2. 词表构成

### 2.1 分层与 ID

ID 连续分配，层顺序固定；层内排序键为确定的全序：

| 层 | 含义 | 层内排序键 |
| --- | --- | --- |
| `source` | 选择器命中的源词表 token | `(source_rank, bytes_hex)` |
| `extension` | 目录物化出的源词表外 token | `bytes_hex` |
| `byte` | 仅由字节回退补入的单字节 token | `bytes_hex` |
| `special` | 配置声明的命名特殊 token | 配置中的值（0..n-1） |

`reasons` 记录入选原因：`selector:<id>`、`byte_fallback`；目录来源记为 `origin = "catalog:<id>"`。一个 token 可以有多个原因；字节回退对全部 256 个单字节 token 生效，已被选择器选中的单字节 token 留在 `source` 层。

### 2.2 选择器

选择器是 token 记录上的一元谓词，只决定成员资格；所有命中的选择器都记为归因。谓词代数：

```
Expr := { and = [Expr...] }
      | { or  = [Expr...] }
      | { not = Expr }
      | { atom = "tag", tag = "..." }
      | { atom = "char_len", value = n }
      | { atom = "cp_in", ranges = [[lo, hi], ...] }
      | { atom = "unicode", property = "..." }
      | { atom = "text_in", texts = ["...", ...] }
      | { atom = "catalog", catalog = "id" }
```

`char_len`、`cp_in`、`unicode`、`text_in` 只在严格 UTF-8 解码成功时成立；`tag` 查询标签库；`catalog` 按 UTF-8 字节精确匹配目录项。

`strict_english_word` 对源 token 使用 `language.en.word` 标签；`english_lowercase` 目录物化的 475 个小写补充 token 由 `catalog` 条件纳入；Lean 4 目录 extension token `injection`、`binder` 没有标签行，由该选择器通过 `text_in` 显式纳入。

`ascii_single`、`zh_hans_single` 这类对最终集合贡献为 0 的条件不是选择器（256 字节无条件存在，简体单字是全部单汉字的子集）。

### 2.3 目录与扩展

```toml
[[catalogs]]
id = "lean4"
table = "lean4_tokens"
text_column = "token_text"
origin_column = "origin"
roles_table = "lean4_token_roles"
roles_key_column = "token_text"
roles_value_column = "tag_id"
materialize = true
protected = true
split = "camel_words"
```

- 目录字符串 `s` 默认按 UTF-8 字节精确匹配：若字节 `utf8(s)` 已存在于源词表，对应源 token 记入该目录成员；否则在 `materialize = true` 时生成 `extension` 层 token；
- `split = "camel_words"` 对复合目录项生效：把 ASCII 字母数字 run 按 camelCase 与数字边界切分，符号 run（如 `@[`、`<$>`、`:=`、`⁻¹`）保持整体；切出多于 1 段时，整项不再作为 token，而是把各 piece 加入目录成员（缺失的 piece 物化为 `origin = "catalog:<id>:piece"` 的 extension token）；
- 只有未拆分的目录成员在 `protected = true` 时受保护，编码时不可被分段边界切穿；拆分出的 piece 不 protected。

Lean 4 目录共 459 项：339 项保持精确单 token（175 项命中源 token，164 项物化为 extension，全部 protected）；120 个复合项拆成 371 个 piece（166 个唯一 token：141 个复用源词表，25 个为 extension，其中 19 个是新增 piece）。

英文小写目录 `english_lowercase` 共 475 项，来自迁移 31 的 `english_lowercase_tokens` 表：它们是无源小写配对的 `language.en.word` 大写 token 的小写形式，全部物化为非 protected 的 extension token，并由 `strict_english_word` 的 `catalog` 条件纳入。配置为 `materialize = true`、`protected = false`、不拆分。追溯来源时查看 `english_lowercase_tokens.details` 的 `paired_token` / `paired_token_id`，它们分别记录原始大写 token 及其 `token_id`。

### 2.4 特殊 token

配置 `[special_tokens]` 的值必须是 `0..n-1`。特殊 token 与普通词表字节集不相交，只在显式允许时参与编码；否则其文本按普通字节编码。

## 3. 编码器

```
encode(text, allowed_special=()):
    data = utf8(text)
    if 没有允许的 special:
        return segment(data)
    在 data 上从左到右按 trie 最长匹配允许的 special 字节串
    普通跨度交给 segment，special 直接输出其 ID
```

`segment(data)`：

1. 用 protected trie 做贪心最长匹配，得到互不重叠的 protected 区间；区间内部（不含边界）的字节位置禁止成为分段边界；
2. 从右向左做 DP：`dp[i] = 1 + min dp[j]`，其中 `[i, j)` 必须是词表 token 且两端边界合法；
3. 平局时优先更长的 token（按字节长度，不依赖 ID）→ 确定且与 ID 顺序无关；
4. 回溯输出 ID。字节回退保证任意字节串都有可行分段。

复杂度 `O(n · max_token_bytes)`；不需要预分词正则、BPE 合并 rank 或合并闭包。

用例：

| 输入 | 结果 |
| --- | --- |
| `#check_assertions` | `#` `check` `_` `assertions`（Lean 4 复合目录项按 `camel_words` 拆开） |
| `theorem` | 单个 `theorem` token（未拆分目录项，protected） |
| `你好，世界！` | `你` `好` `，` `世` `界` `！`（中文标点为单 token） |
| `hello world` | 英文 canonical token + 空格字节 token + 英文 token |
| 任意无词表覆盖的文本 | 逐字节 token，往返无损 |
| `<|im_start|>user<|im_end|>`，`allowed_special=()` | 全部按普通字节编码，解码不变 |
| 同上，`allowed_special="all"` | 两个 special token + 普通文本 |

## 4. 产物

| 文件 | 内容 |
| --- | --- |
| `vocab.jsonl` | 唯一事实源。每行：`id`、`bytes_hex`、`text`、`tier`、`source_id`、`source_rank`、`selectors`、`reasons`、`origin`、`protected` |
| `manifest.json` | 配置摘要、源文件哈希、选择器计数、分层计数、目录统计、protected 数、special 映射 |
| `lean4.jsonl` | Lean 4 目录项记录：未拆分项含 `id`、`roles`、`origin`、`extension`、`protected`、`split=false`；拆分项 `id=null`、`split=true`、`pieces` 为 `{text,id}` 列表 |
| `english_lowercase.jsonl` | 英文小写目录项记录：每项含 `text`、`origin`、`id`、`source_id`、`source_rank`、`extension`、`protected`、`split=false` |

不再生成 `tiktoken.model` / `runtime.json`：精确词表没有 merge ranks，运行时直接读取 `vocab.jsonl`。

## 5. 当前结果

配置见 [`configs/qwen4-selective.toml`](../configs/qwen4-selective.toml)：

| 项 | 数量 |
| --- | ---: |
| `strict_english_word` | 6,957 |
| `lean4_independent` | 471（339 个未拆分目录项 + 166 个唯一 piece，去重） |
| `han_single` | 5,425 |
| `emoji_presentation` | 7 |
| `ja_kana_single` | 166 |
| `single_punctuation`（`char_len = 1` 且 `base.punctuation`，另含 `～`、`々`） | 111 |
| `single_whitespace`（`char_len = 1` 且 `base.whitespace`） | 12 |
| `ascii_printable_single`（`char_len = 1` 且 `ascii.printable`） | 95 |
| 选择器并集 | 13,050（12,392 源 + 658 扩展） |
| 字节回退补入 | 152（95 个可打印 ASCII 与 9 个 ASCII 空白控制单字节已由选择器命中） |
| `source` 层 | 12,392 |
| `extension` 层 | 658 |
| `byte` 层 | 152 |
| `special` 层 | 33 |
| **总 ID** | **13,235** |
| protected token | 339 |

与旧 BPE 方案相比，成员集合在旧版基础上增加 66 个单字符标点、2 个多字节单字符空白 token（NBSP、全角空格），并执行 Lean 4 目录拆分：移除 120 个复合项（118 extension + 2 源 token），新增 19 个 piece extension 与 40 个此前未入选的源 piece；删除了 4,773 个 BPE 合并闭包依赖 token。

## 6. 验收

`analysis/check_selective_tokenizer.py` 检查：

- `vocab.jsonl` / `manifest.json` 计数一致，ID 连续，字节无重复；
- 256 个单字节全在，且单 ID 解码为对应字节；
- 所有 valid UTF-8 词表 token 自身编码为单个 ID；protected token 计数一致；
- `lean4.jsonl` 中未拆分项为单 ID 且 protected，拆分项不在词表内、pieces 拼接还原原文且 piece id 解码一致；
- `english_lowercase.jsonl` 中 475 项均为非 protected 的 extension 单 ID，且由 `strict_english_word` 选中；所有大写开头的 `strict_english_word` token 都有小写 counterpart；
- 每个 special 在 `allowed_special="all"` 下单 ID 编码，默认编码不泄漏为 special，decode 往返成立；
- 多语言、换行、Emoji、Lean 4、OOV 文本、special 样例往返通过；
- 输出目录不存在旧 BPE 产物（`tiktoken.model`、`runtime.json`）。

构建确定性：同一配置与数据库重复构建得到逐字节相同的 `vocab.jsonl`、`manifest.json` 与目录文件。

## 7. 与旧 BPE 方案的区别

| 旧方案 | 本方案 |
| --- | --- |
| 剪枝 BPE + `merge_closure` | 精确词表，无闭包 |
| `source_rank` / `order_rank` / `new_id` / rank override | 单一 `id`，排序键为纯函数 |
| Lean 4 补入项伪装为 special + 运行时最长匹配包装器 | 统一词表，trie + protected 区间 |
| 每个选择器写死代码分支（lean4、emoji、unicode） | 单一谓词求值器 + 目录物化规则 |
| 依赖 `tiktoken` / 预分词正则 | 独立运行时，直接读 `vocab.jsonl` |
| ASCII、简体选择器只改归因而非集合 | 只保留改变集合的选择器 |

已知权衡：词表之外没有动态子词组合，OOV 文本按字节回退；需要覆盖的片段应通过选择器纳入词表。
