# Lean 4 token 设计方案

**状态** v1.0 已实施  
**目标** 在 Qwen4 固定词表上给 Lean 4 常用语法 token 建立独立、可复核的标签；不新增 token。  
**数据** [lean4-token-catalog.json](../analysis/lean4-token-catalog.json) · [lean4-token-inventory.json](../analysis/lean4-token-inventory.json) · [lean4-parser-tokens.txt](../analysis/lean4-parser-tokens.txt)

## 1. 结论

- `programming.lean` 目前只覆盖 5 个语言名称 token：`lean`、` lean`、`LEAN`、`Lean`、` Lean`。
- Lean 4 的关键字、策略、操作符和 Unicode 符号没有系统性标签。
- 新增一个 `lean4` 维度，专门记录 Lean 4 语法角色；语言身份仍由 `programming.lean` 表示。
- 常用 token 清单当前 459 个，其中 **210 个在 Qwen4 词表中存在**，**249 个不存在**。
- 只给存在的 token 打标；词表里没有的符号不补 token。

## 1.1 实施记录

已实现：

- 迁移：[26-lean4-tokens.sql](../analysis/migrate-v2/26-lean4-tokens.sql)
- 生成器：[build_lean4_migration.py](../analysis/build_lean4_migration.py)
- 形式化：[Lean4Classification.lean](../formalization/Lean4Classification.lean)
- 数据库检查：181/181 通过

实际数据库结果：

| 项 | 数量 |
| --- | ---: |
| `lean4` 标签 | 15 |
| 目录 token | 459 |
| `origin = qwen4` | 210 |
| `origin = supplemental` | 249 |
| Qwen4 token 匹配 | 422 |
| `lean4_token_roles` | 524 |
| `lean4.*` token 关联 | 456 |
| `programming.lean` token 关联 | 427 |
| Lean 4 证据行 | 878 |

**来源区分方式：**

- `lean4_tokens.origin = 'qwen4'`：该目录项在 Qwen4 词表中存在；匹配关系在 `lean4_token_matches`。
- `lean4_tokens.origin = 'supplemental'`：该目录项不在 Qwen4 词表中；只记录在 Lean 4 目录，不写入 `tokens`，也不写入 `token_tags`。
- 只有 `lean4_token_matches` 中的 Qwen4 token 获得 `lean4.*` 和 `programming.lean` 标签。

## 1.2 空白变体状态

按 `lean4_token_matches.match_kind` 复核：

| 状态 | 目录文本数 | token 变体数 | `lean4.*` 关联 | `programming.lean` 关联 |
| --- | ---: | ---: | ---: | ---: |
| exact + leading | 161 | 161 exact + 212 leading | — | — |
| exact only | 16 | 16 | 16 | 16 |
| leading only | 33 | 33 | 33 | 33 |
| trailing / both | 0 | 0 | 0 | 0 |
| **去重合计** | **210** | **422** | **456** | **427** |

准确的 token 变体统计：

| 匹配方式 | token 变体 | `lean4.*` 关联 | `programming.lean` 关联 |
| --- | ---: | ---: | ---: |
| `exact` | 177 | 192 | 177 |
| `leading_space` | 245 | 264 | 245 |
| `trailing_space` | 0 | 0 | 0 |
| `both` | 0 | 0 | 0 |

验证结果：

- 245 个前导空格变体全部带 `form.leading_space`，缺失 0。
- 177 个 exact 变体没有前导/尾随空格标签。
- Lean 4 目录没有尾随空格变体；`lean4_token_matches` 中 `trailing_space = 0`。
- `def` 有 1 个 exact 和 2 个前导空格变体，三者都带 `lean4.declaration`。
- `∧`、`⟨` 只以 `" ∧"`、`" ⟨"` 的前导空格形式存在；`⟩` 只以 exact 形式存在。它们的 Lean 4 标签都已落在对应变体上。

只有前导空格变体、没有 exact 变体的目录文本：

```text
<$>  <*>  <|  >>=  admit  axiom  congr  continuity  contradiction  decide
deriving  erw  grind  induction  infix  injection  mutual  obtain  positivity
postfix  profiler  refine  rfl  specialize  throwError  universe  |>  ℕ  ℝ
↔  ∧  ≠  ⟨
```

只有 exact 变体、没有前导空格变体的目录文本：

```text
#print  Thunk  abel  ²  ³  ¹  ÷  Ξ  ρ  ς  ₀  ₁  ₂  √  ∼  ⟩
```

### 1.6 数学符号分组

新增 `lean4.math` 分组，共 136 个常见数学符号：

| 子组 | 示例 |
| --- | --- |
| 希腊小写 | `α β γ δ ε ζ η θ ι κ λ μ ν ξ ο π ρ σ τ υ φ χ ψ ω` |
| 希腊大写 | `Γ Δ Θ Λ Ξ Π Σ Φ Ψ Ω` |
| 希腊变体 | `ϕ ϵ ϑ ϖ ϱ ς` |
| 拉丁数学字母 | `ℓ ℏ ℘ ℜ ℑ ℵ ℶ ℷ ℸ ℂ ℍ ℕ ℙ ℚ ℝ ℤ 𝔸 𝔻 𝔼 𝔽 𝕂 𝕊 𝕋 𝕜` |
| 集合 | `∈ ∉ ∋ ∌ ⊆ ⊂ ⊇ ⊃ ∪ ∩ ∅ ∖ ∆ ≃ ≅ ∼ ≈ ≡ ≠ ≤ ≥ ⊔ ⊓ ⨆ ⨅ ⋃ ⋂` |
| 逻辑 | `¬ ∧ ∨ → ← ↔ ∀ ∃ ⊤ ⊥ ⊢ ⊨ ⊩ ⊪` |
| 求和/积分 | `∑ ∏ ∫ ∬ ∭ ∮ ∯ ∰ ∂ ∇ ∞ √ ∛ ∜ ± ∓ × ÷ ⋅ · ∘ ⋆ ∗` |
| 箭头 | `→ ← ↔ ⇒ ⇐ ⇔ ↦ ⟶ ⟵ ↑ ↓` |

统计：

| 项 | 数量 |
| --- | ---: |
| math 符号 | 136 |
| Qwen4 中存在 | 56 |
| Qwen4 中缺失 | 80 |
| 新增目录项 | 77 |
| 新增到已有目录项的 math 角色 | 59 |

- Qwen4 已有的符号按普通 token 进入自定义 tokenizer。
- Qwen4 没有的符号作为 exact token 加入，不拆分。
- 所有 `lean4.math` 都要求 `programming.lean`。
- 形式化证明见 [Lean4Classification.lean](../formalization/Lean4Classification.lean) 中的 `MathGroup` / `MathSymbol` 部分。

## 2. 来源审计

指定的来源：

```text
https://huggingface.co/nlpai-lab/LEAN-large
```

该仓库不是 Lean 4 定理证明项目。模型卡说明它是：

- LEAN: Lightweight Evidence Extraction for Advanced Context Compression
- 基于 `answerdotai/ModernBERT-large`
- 用于 RAG 上下文压缩，训练数据是 HotpotQA / Natural Questions

`tokenizer.json` 的实际结构：

| 项 | 值 |
| --- | --- |
| tokenizer class | `PreTrainedTokenizerFast` |
| model type | BPE |
| vocab | 50,280 |
| merges | 50,009 |
| added tokens | 116 |
| normalizer | NFC |
| pre-tokenizer | ByteLevel |
| special tokens | `[CLS]`、`[SEP]`、`[PAD]`、`[MASK]`、`[UNK]` |
| SHA-256 | `6c8aaa9a542084f2457eab775d4eeb51f92a70c0fd9de28d5edb0ddec3c08d30` |

它是英文/字节级 BPE，不是 Lean 4 tokenizer。对比 459 个 Lean 4 常用 token：

| 类别 | 清单数 | 在该 tokenizer 中命中 |
| --- | ---: | ---: |
| 命令 | 18 | 0 |
| 声明 | 33 | 25 |
| 修饰符 | 10 | 7 |
| 项语法 | 31 | 25 |
| 策略 | 59 | 25 |
| 策略组合子 | 26 | 8 |
| 语法扩展 | 17 | 4 |
| 属性 | 19 | 0 |
| 选项 | 16 | 0 |
| 操作符 | 99 | 19 |
| 语法引用 | 4 | 0 |
| 类型 | 50 | 26 |
| 定界符 | 6 | 2 |
| 数学符号 | 136 | 39 |
| **合计** | **459** | **170** |

命中的主要是英文单词、普通 ASCII 和类型名，例如 `def`、`theorem`、`lemma`、`import`、`Nat`；Lean 4 专有符号如 `∀`、`←`、`⟨`、`⟩`、`⊢` 和 `#check` 都不在里面。

**结论：不能把 `nlpai-lab/LEAN-large` 的 tokenizer 当作 Lean 4 token 来源。** 它可以作为英文候选词表审计，但不能决定 Lean 4 语法 token。

完整审计见 [lean-large-tokenizer-audit.json](../analysis/lean-large-tokenizer-audit.json)。

## 3. 实际来源

### 3.1 Lean 4 parser token table

从 `leanprover/lean4` v4.36.0（commit `611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9`）的 `Lean.Parser.getTokenTable` 导出，保存为 [lean4-parser-tokens.txt](../analysis/lean4-parser-tokens.txt)，共 242 个 token。

这些是 Lean 4 parser 实际登记的 token，包含：

```text
#check  #eval  #print  #synth  #where
abbrev  axiom  class  def  deriving  do  elab  else  end
example  export  extends  fun  have  if  import  in  instance
let  macro  match  namespace  notation  opaque  open  section
set_option  show  structure  syntax  theorem  universe  variable  where
:=  =>  ->  <-  ←  →  λ  ∀  ⟨  ⟩  ⦃  ⦄
```

### 3.2 常用策略与语法补充

Lean 4 parser token table 不含 Mathlib 常用策略名，也不含全部类型名。因此清单额外补充：

- 证明策略：`simp`、`rw`、`omega`、`linarith`、`norm_num`、`ring`、`aesop`、`exact?` 等；
- 策略组合子：`all_goals`、`any_goals`、`try`、`repeat`、`first`、`case` 等；
- 常用类型：`Nat`、`Int`、`List`、`Option`、`Set`、`Prop`、`Type` 等；
- Lean 特有定界符：`⟨`、`⟩`、`⦃`、`⦄`、`«`、`»`。

这些补充项在 [lean4-token-catalog.json](../analysis/lean4-token-catalog.json) 中按类别登记。

## 4. 新维度 `lean4`

### 4.1 标签结构

| tag_id | 标签 | 父标签 | assignable | evidence_class | scope |
| --- | --- | --- | --- | --- | --- |
| `lean4` | Lean 4 语法 | NULL | false | contextual | code |
| `lean4.command` | 命令与 `#` 命令 | `lean4` | true | lexical | code |
| `lean4.declaration` | 声明与模块结构 | `lean4` | true | lexical | code |
| `lean4.modifier` | 声明修饰符 | `lean4` | true | lexical | code |
| `lean4.term` | 项语法 | `lean4` | true | lexical | code |
| `lean4.tactic` | 常用证明策略 | `lean4` | true | lexical | code |
| `lean4.tactic_combinator` | 策略组合子与诊断 | `lean4` | true | lexical | code |
| `lean4.syntax` | 语法扩展与宏 | `lean4` | true | lexical | code |
| `lean4.attribute` | 属性 | `lean4` | true | lexical | code |
| `lean4.option` | 选项 | `lean4` | true | lexical | code |
| `lean4.operator` | 操作符与 Unicode 记号 | `lean4` | true | lexical | code |
| `lean4.quotation` | 语法引用 | `lean4` | true | lexical | code |
| `lean4.type` | 常用类型与类型类 | `lean4` | true | lexical | code |
| `lean4.delimiter` | Lean 特有括号与定界符 | `lean4` | true | lexical | code |
| `lean4.math` | 数学符号与记号 | `lean4` | true | lexical | code |

### 4.2 约束

- 所有可赋值的 `lean4.*` 要求 `programming.lean` 存在：

```text
lean4.command            requires programming.lean
lean4.declaration        requires programming.lean
lean4.modifier           requires programming.lean
lean4.term               requires programming.lean
lean4.tactic             requires programming.lean
lean4.tactic_combinator  requires programming.lean
lean4.syntax             requires programming.lean
lean4.attribute          requires programming.lean
lean4.option             requires programming.lean
lean4.operator           requires programming.lean
lean4.quotation          requires programming.lean
lean4.type               requires programming.lean
lean4.delimiter          requires programming.lean
lean4.math               requires programming.lean
```

- `programming.lean` 不要求 `lean4.*`：语言名称 token 可以只有语言标签。
- 一个 token 可以同时有多个 `lean4.*` 角色；例如 `by` 可以同时是 `lean4.term` 和 `lean4.tactic`，`where` 可以同时是 `lean4.declaration` 和 `lean4.term`。
- 不建立 `lean4.*` 互斥组；Lean 语法本身存在多角色 token。
- 父标签 `lean4` 只用于分组，不直接赋值。

### 4.3 形式化

新增 `formalization/Lean4Classification.lean`，证明：

- `lean4` 父标签与子标签同维度；
- `lean4.*` 可赋值标签无环；
- `lean4.*` 蕴含 `programming.lean`；
- `lean4` 与 `programming` 两个维度互不污染。

## 5. 匹配规则

1. 规范化：`strip(token_text)`，即去掉首尾空白；与 `13-programming-keywords.sql`、`operator_catalog.py` 的匹配方式一致。
2. 只做精确匹配，不做子串、`LIKE` 或正则匹配。
3. 同一规范化文本的所有词表变体都打标，例如 `def`、` def`、`\tdef` 都命中 `lean4.declaration`。
4. 一个词表 token 只能作为整体命中；不把 `#` + `check` 两个 token 合并成 `#check`。
5. 词表中不存在的 Lean 4 token 保持未标；不为补标签新增 token 行。
6. 英文常用词可以同时保留 `language.en`、`pos.*` 与 `lean4.*`；多义是预期行为。
7. 通用 ASCII 标点不进入 `lean4.delimiter`；只登记 Lean 特有符号，例如 `⟨`、`⟩`、`⦃`、`⦄`。
8. 操作符只登记 Lean 专有或 Lean 代码中高频的符号；`+`、`-`、`(` 等通用符号继续由 `base.*` / `operator.*` 表达，避免把所有代码标点都归为 Lean。

## 6. 常用 token 清单

完整机器可读清单：[analysis/lean4-token-catalog.json](../analysis/lean4-token-catalog.json)。  
逐 token 的 Qwen4 命中、token ID、source_rank 和现有标签：[analysis/lean4-token-inventory.json](../analysis/lean4-token-inventory.json)。

| 类别 | 数量 | Qwen4 命中 | Qwen4 缺失 | 示例 |
| --- | ---: | ---: | ---: | --- |
| 命令 | 18 | 1 | 17 | `#print`；`#check`、`#eval` 缺失 |
| 声明 | 33 | 25 | 8 | `def`、`theorem`、`lemma`、`structure`、`instance` |
| 修饰符 | 10 | 8 | 2 | `private`、`protected`、`partial` |
| 项语法 | 31 | 24 | 7 | `fun`、`let`、`match`、`do`、`by` |
| 策略 | 59 | 31 | 28 | `simp`、`omega`、`rfl`；`linarith` 缺失 |
| 策略组合子 | 26 | 9 | 17 | `try`、`repeat`、`first`、`case` |
| 语法扩展 | 17 | 6 | 11 | `macro`、`syntax`、`notation`、`infix` |
| 属性 | 19 | 1 | 18 | `@[`；`@[simp]` 缺失 |
| 选项 | 16 | 1 | 15 | `profiler`；`set_option` 缺失 |
| 操作符 | 99 | 36 | 63 | `:=`、`→`、`←`、`∀`、`λ` |
| 语法引用 | 4 | 1 | 3 | `` `( `` |
| 类型 | 50 | 28 | 22 | `Nat`、`Int`、`List`、`Option`、`Set` |
| 数学符号 | 136 | 56 | 80 | `α`、`ℕ`、`∈`、`∑`、`∫`、`→` |
| 定界符 | 6 | 4 | 2 | `⟨`、`⟩`、`⦃`、`⦄` |
| **去重合计** | **459** | **210** | **249** | 类别可重叠，分项之和大于去重数 |

### 6.1 Qwen4 中已存在的高价值 token

| token | token_id | source_rank | 建议标签 |
| --- | ---: | ---: | --- |
| `def` | 727 | 727 | `lean4.declaration` |
| `theorem` | 30,478 | 30,478 | `lean4.declaration` |
| `lemma` | 9,346 | 9,346 | `lean4.declaration` |
| `structure` | 7,589 | 7,589 | `lean4.declaration` |
| `instance` | 4,696 | 4,696 | `lean4.declaration` |
| `simp` | 20,210 | 20,210 | `lean4.tactic` |
| `omega` | 31,611 | 31,611 | `lean4.tactic` |
| `sorry` | 65,318 | 65,318 | `lean4.term` |
| `by` | 1,634 | 1,634 | `lean4.term`、`lean4.tactic` |
| `:=` | 13,803 | 13,803 | `lean4.operator` |
| `→` | 49,300 | 49,300 | `lean4.operator` |
| `←` | 69,416 | 69,416 | `lean4.operator` |
| `∀` | 169,699 | 169,699 | `lean4.operator` |
| `λ` | 32,375 | 32,375 | `lean4.operator` |
| `⟩` | 38,297 | 38,297 | `lean4.operator`、`lean4.delimiter` |
| `×` | 17,044 | 17,044 | `lean4.operator` |
| `@[` | 38,828 | 38,828 | `lean4.attribute` |
| `#print` | 22,923 | 22,923 | `lean4.command` |

`⟨` 只有前导空格变体 ` ⟨`（token_id 40,618），按规范化规则仍可命中 `lean4.operator` / `lean4.delimiter`。

### 6.2 词表缺失、不能补标的例子

```text
#check  #eval  set_option  linarith  exact?
⊢  ∨  ∃  ⊤  ⊥  ⦃  ⦄
@[simp]  @[reducible]
```

这些 token 不在 Qwen4 词表中，按项目约束不新增 token 行；只能等待更细粒度的现有 token，或在未来换词表时再处理。

`∧`、`↔`、`≠` 不是完全缺失；它们只以带前导空格的变体存在（` ∧`、` ↔`、` ≠`），仍按规范化规则命中。

## 7. 实施记录

已完成：

1. 新增 `lean4` dimension 与 14 个标签。
2. 新增 `lean4_tokens`、`lean4_token_roles`、`lean4_token_matches` 三张表，显式区分 `qwen4` 与 `supplemental`。
3. 由 [lean4-token-catalog.json](../analysis/lean4-token-catalog.json) 生成迁移 SQL。
4. 只对 `lean4_token_matches` 中的 Qwen4 token 写 `token_tags` 和 `tag_evidence`。
5. `Lean4Classification.lean` 证明来源互斥、补充 token 不赋标、`lean4.*` 必须伴随 `programming.lean`、赋值只能落在 Qwen4 token 上。
6. `check_schema.py` 增加 Lean 4 schema、来源、匹配、角色、证据与标签门禁，当前 181/181 通过。
7. 重新生成 Web 展示数据。

后续可做：

- 为 Lean 操作符补 `operator_specs` 的优先级/结合性；Lean 的优先级由 parser 语法声明决定，不能直接套用 C/Rust 表。
- 根据实际 Lean 4 语料频率调整 `supplemental` 清单的优先级；当前清单是语法常用集，不是语料频次表。

## 8. 待确认

- 是否接受新增 `lean4` 维度，而不是在 `programming` 下增加 `programming.lean.command` 之类的子标签。
- Mathlib 策略（`linarith`、`aesop`、`ring` 等）是否全部算 Lean 4 语言 token，还是只收 Lean core 策略。
- `lean4.type` 是否保留；它更像词汇语义，而不是语法角色。
- 是否为 Lean 操作符补 `operator_specs` 的优先级/结合性；Lean 的优先级由 parser 语法声明决定，不能直接套用 C/Rust 表。
- `simp`、`omega` 等既是英文词又是策略名，是否接受一个 token 同时有 `language.en`、`pos.*` 和 `lean4.tactic`。
