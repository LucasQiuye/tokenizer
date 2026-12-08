# Qwen4 trim token 目录

**状态** v1.0 已实施  
**迁移** [27-trim-tokens.sql](../analysis/migrate-v2/27-trim-tokens.sql)  
**形式化** [TrimTokenClassification.lean](../formalization/TrimTokenClassification.lean)

## 1. 范围

`trim` 是 Qwen4 词表的**派生目录**，不是新的编码器，也不是新的 Qwen4 token 行。

它解决的问题：Qwen4 同一文本可能以多个表面形式存在，例如：

```text
def
 def
	def
```

三者归一化后都是 `def`。`trim_tokens` 把它们归入一个 trim 目录项，后续查询、筛选和打标可以以 trim 文本为主。

仍然遵守项目约束：

- 不向 `tokens` 插入新 token；
- 不改变 Qwen4 原始 ID、rank 和字节；
- trim 只是一个可追溯的派生视图/表。

## 2. 规范化规则

规范化文本：

```text
trim_text = strip_leading_and_trailing_whitespace(token_text)
```

具体使用 DuckDB 的 `^\s+` / `\s+$` 正则，而不是只去 ASCII 空格；制表符、换行等空白也会被去掉。

例外：

- 纯空白 token（trim 后为空）保留原文，例如 `" "`、`"\t"`、`"\n"`；否则所有空白 token 会被折叠成同一个空字符串。
- 特殊 token 没有 `source_rank`，不进入 trim 目录；特殊 token 仍按原 `tokens` 表处理。

## 3. 规范化后的组

对每个 trim 文本：

| 字段 | 规则 |
| --- | --- |
| `token_text` | 规范化文本；纯空白 token 保留原文 |
| `source_rank` | 组内所有变体的最小 `source_rank`，用于 trim 顺序 |
| `canonical_token_id` | 优先 exact Qwen4 token；没有 exact 时取最小 rank 变体 |
| `canonical_kind` | `exact` 或 `surface` |
| `variant_count` | 组内 Qwen4 token 数 |
| `trim_id` | 按 `source_rank, token_text` 排序后连续分配 |

`trim_token_variants` 保存组内所有 Qwen4 token 和匹配方式：

```text
exact | leading_space | trailing_space | both
```

`trim_id` 是派生 ID，不等于 Qwen4 `token_id`。

## 4. 标签

`trim_token_tags` 是视图，取组内所有 Qwen4 变体的**非派生**标签并集：

```sql
SELECT DISTINCT v.trim_id, tt.tag_id
FROM trim_token_variants AS v
JOIN token_tags AS tt USING (token_id)
JOIN tags AS t USING (tag_id)
WHERE t.evidence_class <> 'derived';
```

因此 `programming.lean`、`lean4.*`、`language.*`、`pos.*` 等会保留；`base.*`、`script.*`、`ascii.*`、`form.leading_space` 等派生标签不直接继承。需要这些派生标签时，应按 trim 文本重新计算，而不是沿用某个变体的派生属性。

## 5. 当前结果

| 项 | 数量 |
| --- | ---: |
| `trim_tokens` | 220,736 |
| `trim_token_variants` | 247,100 |
| `trim_token_tags` | 297,935 |
| exact canonical | 140,951 |
| surface canonical | 79,785 |
| 合并了 2 个以上变体的组 | 25,246 |
| 最大变体数 | 3 |

### 示例

| trim 文本 | trim_id | source_rank | canonical | kind | variants |
| --- | ---: | ---: | --- | --- | ---: |
| `def` | 453 | 687 | `def` | exact | 3 |
| `simp` | 9,820 | 12,075 | `simp` | exact | 2 |
| `⟨` | 33,264 | 40,618 | `" ⟨"` | surface | 1 |
| `#print` | 18,702 | 22,923 | `#print` | exact | 1 |
| 空白 | 126 | 220 | `" "` | exact | 1 |

## 6. 为什么不是直接替换 tokenizer

这不是一个可直接替换 Qwen4 的 trim tokenizer。BPE 的 merge 规则与表面形式绑定；直接把 token 文本裁掉前导空格后，大量 token 不再由原 merges 可达。原型检查中，220,608 个多字节 trim 表面里有 75,031 个不可达。

因此：

- 编码/解码仍使用原 Qwen4 tokenizer；
- trim 目录用于查询、筛选、打标和统计；
- 如果未来需要真正的 trim tokenizer，需要重新训练/生成 merges，不能只裁文本。

## 7. 形式化

[TrimTokenClassification.lean](../formalization/TrimTokenClassification.lean) 证明：

- `Normalizer.norm` 幂等；
- 每个 trim 组 canonical 属于组；
- 组内所有变体 normalize 后都是组文本；
- 有 exact 时 canonical 优先 exact；
- 组内 `source_rank` 是最小值；
- 一个源 token 最多属于一个 trim 组；
- trim 组标签是成员标签的并集。

## 8. 检查

`check_schema.py` 增加：

- trim 覆盖所有普通文本 token；
- canonical 是组内变体；
- canonical 优先 exact；
- `canonical_kind` 与文本一致；
- `source_rank` 是组内最小值；
- `variant_count` 与成员数一致；
- trim 文本规范化一致；
- `trim_token_tags` 不包含派生标签。

当前：

```text
181/181 checks passed
```

`rebuild-v2.sh` 从 v1 重建同样 181/181 通过。
