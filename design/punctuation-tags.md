# 中文标点派生标签

**状态** v7.0 已实施  
**形式化证明** [formalization/PunctuationClassification.lean](../formalization/PunctuationClassification.lean)  
**迁移** [24-punctuation-cjk.sql](../analysis/migrate-v2/24-punctuation-cjk.sql)  
**实际库** [token-tags.duckdb](../analysis/token-tags.duckdb)

新增 `punctuation` 维度和派生标签 `punctuation.cjk`，用于把纯中文/全角标点 token 从其他标点中筛出。它和 `ascii.*` 一样是 `evidence_class = derived`：不写证据，不计入语义覆盖率。

## 规则

`punctuation.cjk` 同时满足：

1. token 的基础类别是 `base.punctuation`；
2. token 非空；
3. token 的每个字符都属于以下 41 个 CJK/全角标点码位：

```
· — ‘ ’ “ ” … 、 。 〈 〉 《 》 「 」 『 』 【 】 〔 〕
！ ％ ＆ （ ） ＊ ， － ／ ： ； ？ ＠ ［ ］ ＿ ｡ ｢ ｣ ､
```

全角符号 `＋＜＝＞＾｀｜～￥` 和表意空格 `　` 不在集合内；它们仍是 `base.symbol` 或 `base.whitespace`。ASCII 标点仍由 `ascii.punctuation` 表示，两者不重叠。

## 当前结果

| 项 | 数量 |
| --- | ---: |
| `punctuation.cjk` token | 104 |
| 单字符 | 41 |
| 多字符组合（`……`、`——`、`。，` 等） | 63 |
| 标签关联 | 104 |
| 证据行 | 0（派生） |

## 证明

[PunctuationClassification.lean](../formalization/PunctuationClassification.lean) 证明：

- 码位集合长度为 41；
- 集合内所有码位都大于 ASCII 范围；
- 组合标点 token 由集合内字符拼接；
- ASCII `.`、字母和混合 token 不满足 `isCjkPunctToken`。

```bash
cd formalization && lean PunctuationClassification.lean
```

## 校验

`analysis/check_schema.py` 新增：

- `punctuation cjk only on punctuation base`；
- `punctuation cjk characters in fixed set`。

当前 132/132 通过。
