# 编程语言操作符分类

**状态** v3 已实施  
**形式化证明** [formalization/OperatorClassification.lean](../formalization/OperatorClassification.lean)  
**实际库** [token-tags.duckdb](../analysis/token-tags.duckdb)

当前结果：22 个 `operator.*` 标签（根 + 21 类）、250 条 `operator_specs`、153 条 token 赋值、143 个 token。

操作符单独成维度，分类、语言归属和元数据分开保存。标签只记录类别；`operator_specs` 记录每个 `(symbol, language, category)` 的 arity、fixity、precedence 和 associativity；`token_operator_specs` 视图把 token 还原成带语言的操作符实例。

## 类别

| 标签 | 含义 | 示例 |
| --- | --- | --- |
| `operator.arithmetic` | 算术 | `+ - * / % **` |
| `operator.comparison` | 比较 | `== != < > <= >= === !== <=>` |
| `operator.logical` | 逻辑 | `&& \|\| ! and or not` |
| `operator.bitwise` | 位运算 | `& \| ^ ~ << >> >>>` |
| `operator.assignment` | 赋值 | `= += -= *= /= %= &= \|= ^= <<= >>=` |
| `operator.increment` | 自增自减 | `++ --` |
| `operator.member` | 成员与作用域 | `. ?. -> :: .* ->*` |
| `operator.range` | 范围与展开 | `.. ...` |
| `operator.arrow` | 箭头 | `=> ->` |
| `operator.ternary` | 三元条件 | `? :` |
| `operator.nullish` | 空值合并 | `?? ??=` |
| `operator.grouping` | 分组 | `() [] {}` |
| `operator.separator` | 分隔 | `, ; :` |
| `operator.wildcard` | 通配 | `_` |
| `operator.preprocessor` | 预处理 | `# ##` |
| `operator.annotation` | 注解 | `@` |
| `operator.pointer` | 指针与解引用 | `* &` |
| `operator.type` | 类型查询与转换 | `typeof sizeof as static_cast` |
| `operator.allocation` | 分配与释放 | `new delete` |
| `operator.control` | 控制表达式 | `await yield void` |
| `operator.try` | 错误传播 | Rust `?` |

`operator` 是分组根，`assignable = false`。类别标签为 `contextual`，`scope = 'code'`。

## 表

### `operator_specs`

| 字段 | 类型 | 用途 |
| --- | --- | --- |
| `symbol` | `VARCHAR` | 归一化后的操作符符号 |
| `language_tag_id` | `VARCHAR` | 外键，`programming.c` 等 |
| `category_tag_id` | `VARCHAR` | 外键，`operator.*` |
| `arity` | `VARCHAR` | `unary`、`binary`、`ternary`、`variadic` |
| `fixity` | `VARCHAR` | `prefix`、`infix`、`postfix` |
| `precedence` | `INTEGER` | 数值越大结合越紧 |
| `associativity` | `VARCHAR` | `left`、`right`、`none` |

主键为 `(symbol, language_tag_id, category_tag_id, arity, fixity)`。同一符号可有多个类别或多个 arity/fixity，例如 C 的 `+` 同时是一元正号和二元加法，`*` 同时是算术和指针，`&` 同时是位运算和指针。

### `token_operator_specs` 视图

```sql
SELECT tt.token_id, s.symbol, s.language_tag_id, s.category_tag_id,
       s.arity, s.fixity, s.precedence, s.associativity
FROM token_tags tt
JOIN tokens t USING (token_id)
JOIN operator_specs s
  ON s.category_tag_id = tt.tag_id
 AND s.symbol = ltrim(t.token_text, ' ')
WHERE starts_with(tt.tag_id, 'operator.');
```

`token_tags` 只保存 `operator.<category>`；视图按 token 的归一化文本恢复语言和元数据。前导空格变体因此共享同一个操作符身份。

## 赋标

- 对每个 token，取 `ltrim(token_text, ' ')` 作为符号。
- 若 `operator_specs` 中存在该符号的 spec，则为每个不同类别写入 `operator.<category>`。
- 每个 `(token, category)` 至少写入一条 `tag_evidence`，来源为对应语言的操作符参考页，`method = 'operator_reference'`，`scope` 为该语言。
- 同一 token 可命中多个类别；例如 `*` 在 C 中同时得到算术和指针，`?` 和 `:` 得到三元，`:` 还可得到分隔。
- 没有语言参考证据时不写入操作符标签。

首批目录覆盖全部 21 个类别，包括 `typeof`、`void`、`delete`、`new`、`await`、`yield`、`as`、`sizeof`、Rust `?` 和 C++ 转换操作符。C++ 转换操作符在词表中没有完整 token，但目录中保留 spec，后续 tokenizer 扩展时可立即命中。

## 证明

[OperatorClassification.lean](../formalization/OperatorClassification.lean) 形式化了：

- 21 个类别和 4 种语言；
- `OperatorSpec` 的 `(symbol, language, category)` 唯一键；
- arity/fixity 合法性；
- 前导空格归一化的幂等性；
- `assignTags` 的 soundness 和 completeness；
- `Tagging` 要求代码语言上下文；
- 同一键的 precedence/associativity 唯一；
- `" +"` 被赋为 C 的算术操作符。

```bash
cd formalization && lean OperatorClassification.lean
```

## 与 v2 表的关系

`operator_specs` 是 v2 标签模型的扩展：类别仍是 `tags` 中的普通标签，语言仍是 `programming.*` 标签，token 赋值仍走 `token_tags`。`operator_specs` 只补充操作符特有的元数据；`token_operator_specs` 是查询视图，不新增持久赋值表。
