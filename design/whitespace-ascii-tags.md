# 空白变体与 ASCII 表标签

**状态** v7.0 已实施  
**形式化证明** [formalization/WhitespaceAsciiClassification.lean](../formalization/WhitespaceAsciiClassification.lean)  
**实际库** [token-tags.duckdb](../analysis/token-tags.duckdb)  
**中文标点派生标签** [punctuation-tags.md](punctuation-tags.md)

本方案补两类派生标签：前导/尾随空白变体，以及 ASCII 字符表分类。两者都是 `evidence_class = derived`，不写证据，不计入语义覆盖率。

## 空白变体

新增标签：

| 标签 | 判定 |
| --- | --- |
| `form.leading_space` | token 以空白开头，去掉前导空白后非空 |
| `form.trailing_space` | token 以空白结尾，去掉尾随空白后非空 |

- 空白集合使用 `\s`，覆盖空格、tab、换行、回车、垂直制表、换页。
- 标记所有有边界空白的 token，不只标记有 canonical 的变体。
- 新标签不加入 `form` 互斥组；与 `complete_word`、`compound_word`、`word_fragment` 正交。
- `token_variants(variant_token_id, canonical_token_id, position)` 继续暴露“去空白后恰好是另一个 token”的子集关系；没有 canonical 的边界空白 token 仍有边界标签，但不在变体视图中。

当前结果：

| 项 | 数量 |
| --- | ---: |
| 前导空白 token | 106,149 |
| 尾随空白 token | 0 |
| `token_variants` canonical 关系 | 26,331 |

当前词表没有尾随空白 token，因此 `form.trailing_space` 为 0；标签保留给后续词表。

## ASCII 表

新增 `ascii` 维度和标签：

| 标签 | 判定 |
| --- | --- |
| `ascii.control` | token 是单个 ASCII 控制字符 `0x00–0x1F`、`0x7F` |
| `ascii.space` | token 是单个 ASCII 空格 `0x20` |
| `ascii.punctuation` | token 是单个 ASCII 标点 |
| `ascii.digit` | token 是单个 ASCII 数字 `0–9` |
| `ascii.uppercase` | token 是单个 ASCII 大写字母 `A–Z` |
| `ascii.lowercase` | token 是单个 ASCII 小写字母 `a–z` |
| `ascii.whitespace` | token 是单个 ASCII 空白字符 |
| `ascii.printable` | token 是单个 ASCII 可打印字符 `0x20–0x7E` |
| `ascii.letter` | token 是单个 ASCII 字母 |
| `ascii.alphanumeric` | token 是单个 ASCII 字母或数字 |
| `ascii.hex_digit` | token 是单个 ASCII 十六进制数字 `0–9`、`A–F` 或 `a–f` |

前六类是原子划分；后五类是派生类。只有 `length(token_text) = 1` 且码位小于 128 的 token 才参与分类；多字符 token 不带任何 `ascii.*` 标签。实现仍使用 DuckDB 的 POSIX 字符类（`[[:cntrl:]]` 等）判断单字符类别。

当前结果：

| 项 | 数量 |
| --- | ---: |
| ASCII 标签 | 12（根 + 11 类） |
| 命中 token | 128 |
| 标签关联 | 365 |

## 证明

[WhitespaceAsciiClassification.lean](../formalization/WhitespaceAsciiClassification.lean) 证明：

- 128 个 ASCII 码位全部有分类，且分类落在对应区间；
- `ascii.whitespace` = control 9–13 或 space；
- `ascii.printable` = 非 control；
- `ascii.letter` = uppercase 或 lowercase；
- `ascii.alphanumeric` = letter 或 digit；
- `ascii.hex_digit` = digit 或 A–F/a–f；
- token 的 ASCII 标签只来自单个字符，多字符 token 没有 ASCII 类；
- `stripLeading`/`stripTrailing` 幂等；
- 前导/尾随空白标签 sound：有标签的 token 确实有对应边界空白；
- 空白变体关系不自反、长度严格递减、无环；
- 新标签不在 `form` 互斥组内。

```bash
cd formalization && lean WhitespaceAsciiClassification.lean
```

## 迁移

新增迁移段 [06-whitespace-ascii.sql](../analysis/migrate-v2/06-whitespace-ascii.sql)，由 [rebuild-v2.sh](../analysis/rebuild-v2.sh) 执行：

```bash
cd analysis
DUCKDB=duckdb SOURCE=token-tags-v1.duckdb ./rebuild-v2.sh
python3 check_schema.py
```

`check_schema.py` 当前 132/132 通过。

## 语义回填

`07-variant-semantics.sql` 把 canonical 的非派生语义标签及其证据回填到空白变体。变体保留自己的派生标签（base、script、ascii、form 边界标签），不复制这些。

结果：

| 项 | 数量 |
| --- | ---: |
| 回填变体 | 715 |
| 语义覆盖 token | 131,709 |
| 语义关联 | 322,814 |
| 语义覆盖率 | 53.91% |
| 变体缺少 canonical 标签 | 0 |
| 变体多出 canonical 标签 | 0 |

ASCII 与空白标签仍是派生属性，语义覆盖率按 `evidence_class <> 'derived'` 统计。
