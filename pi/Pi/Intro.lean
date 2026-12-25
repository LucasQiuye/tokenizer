/-
Copyright (c) 2026 The Pi Project Authors. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
Authors: The Pi Project Authors
-/
module

public import Mathlib

/-!
# Lean 4 零基础速览

先读这个文件，再读 `Pi/Basic.lean`。这里每个例子都能编译；把鼠标放在
`example` 上可以看到 Lean 认为的命题与证明状态。

Lean 的核心思想只有一句话：**命题是类型，证明是这种类型的项。**
证明一个命题，就是构造出对应的项。
-/

public section

namespace PiIntro

/-! ## 1. 类型与项 -/

-- `#check` 让 Lean 告诉我们一个表达式的类型。
#check (2 + 2 : ℕ)
#check (fun x : ℝ => x + 1)
#check (· + · : ℕ → ℕ → ℕ)

/-! ## 2. 命题即类型 -/

-- `P → Q` 是“如果 P 成立，那么 Q 成立”的类型。
-- 证明它是一个函数：把 P 的证明 `hp` 变成 Q 的证明。
example (P Q : Prop) (hp : P) (h : P → Q) : Q := h hp

-- 合取用 `∧`，证明是二元组。
example (P Q : Prop) (hp : P) (hq : Q) : P ∧ Q := ⟨hp, hq⟩

-- 等价用 `↔`；`Iff.intro` 接受两个方向。
example (P Q : Prop) (h : P ↔ Q) (hp : P) : Q := h.mp hp

/-! ## 3. 常用策略（tactic）

`by` 进入 tactic 模式；下面的策略分别处理算术、序、归纳和符号。
-/

-- 具体数字的计算。
example : (2 : ℕ) + 2 = 4 := by norm_num

-- 环上的等式（加法、乘法、幂的多项式恒等式）。
example (x : ℝ) : x + 0 = x := by ring
example (x : ℝ) : (x + 1) ^ 2 = x ^ 2 + 2 * x + 1 := by ring

-- 线性算术：只看 `<`、`≤`、`+`、数乘。
example (x y : ℝ) (h : x < y) : x ≤ y := by linarith
example (a b c : ℝ) (h1 : a ≤ b) (h2 : b ≤ c) : a ≤ c := by linarith

-- 非线性算术：需要乘法的推理。`nlinarith` 会尝试组合平方项。
example (x : ℝ) : 0 ≤ x ^ 2 := by nlinarith [sq_nonneg x]

-- 自然数上的线性算术。
example (n : ℕ) : n ≤ n + 1 := by omega

-- 正性/非负性。
example (x : ℝ) : 0 ≤ x ^ 2 := by positivity
example (x : ℝ) (h : 0 < x) : 0 < x ^ 2 := by positivity

/-! ## 4. 改写与计算链 -/

-- `rw` 用等式改写目标。
example (a b c : ℝ) (h1 : a = b) (h2 : b = c) : a = c := by rw [h1, h2]

-- `calc` 写一串带理由的等式或不等式，可读性最好。
example (x : ℝ) : x ^ 2 - 1 = (x - 1) * (x + 1) := by
  calc
    x ^ 2 - 1 = x ^ 2 - 1 ^ 2 := by norm_num
    _ = (x - 1) * (x + 1) := by ring

/-! ## 5. Mathlib 里的 π -/

-- π 是 `Real.pi`，一个非可计算的实数定义（不是浮点数）。
#check Real.pi
#check Real.pi_pos
-- Mathlib 已经证明了 20 位小数的上下界；我们的 `Pi/Basic.lean` 则从
-- arctan 级数独立推出 7 位小数的界。
#check Real.pi_gt_d20
#check Real.pi_lt_d20
-- arctan 的麦克劳林级数（要求 ‖x‖ < 1）。
#check Real.hasSum_arctan

end PiIntro
