/-
Copyright (c) 2026 The Pi Project Authors. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
Authors: The Pi Project Authors
-/
module

public import Mathlib

/-!
# 从零开始：用 Lean 4 证明 π 的数值界

这份文件是一篇可编译的教程。目标不是“用浮点数算出 π”，而是让 Lean 检查
一个**有限**计算确实给出了 π 的严格上下界：

    3.1415926 < π < 3.1415927

数学路线：

1. 由 `tan` 的加法公式得到 arctan 的加法公式，进而证明
   `π / 4 = arctan (1/2) + arctan (1/3)`；
2. 对 `|x| < 1`，`arctan x` 的麦克劳林级数是交错级数
   `arctan x = x - x^3/3 + x^5/5 - ...`；
3. 交错级数的误差不超过第一个被舍弃项的绝对值；
4. 取 x = 1/2、1/3，各算 12 项，用有理数运算得到 π 的区间。

Lean 的角色：第 3 步（误差界）和第 4 步（有理数算术）都由内核检查，
没有任何浮点近似或“相信计算机”的黑盒。

依赖：Mathlib。见同目录 `/README.md` 的安装与运行命令。
-/

public section

open Finset Real
open scoped BigOperators

namespace PiProof

noncomputable section

/-! ## 第 1 步：定义部分和 -/

/-- `arctan x` 的麦克劳林级数前 `N` 项之和：
`x - x^3/3 + x^5/5 - ... + (-1)^(N-1) * x^(2N-1)/(2N-1)`。 -/
def arctanPartial (x : ℝ) (N : ℕ) : ℝ :=
  ∑ i ∈ range N, (-1 : ℝ) ^ i * x ^ (2 * i + 1) / ((2 * i + 1 : ℕ) : ℝ)

/-! ## 第 2 步：交错级数误差界

这里直接用 Mathlib 中已经证明的 `alternating_series_error_bound`：
若 `f : ℕ → ℝ` 单调递减且可和，则交错级数
`∑ (-1)^n f n` 与其前 `n` 项部分和之差不超过 `f n`。

我们的 `f n = x^(2n+1)/(2n+1)` 在 `0 < x < 1` 时正是单调递减的。 -/

/-- `arctan x` 的级数部分和误差不超过第一个被舍弃的项。 -/
theorem arctan_error_bound {x : ℝ} (hx0 : 0 < x) (hx1 : x < 1) (N : ℕ) :
    |arctan x - arctanPartial x N| ≤ x ^ (2 * N + 1) / ((2 * N + 1 : ℕ) : ℝ) := by
  -- Mathlib 的 `Real.hasSum_arctan` 要求 ‖x‖ < 1。
  have hx_abs : ‖x‖ < 1 := by
    rwa [Real.norm_eq_abs, abs_of_pos hx0]
  -- 把 `Real.hasSum_arctan` 的项整理成 `(-1)^n * f n` 的形式。
  have hsum : HasSum (fun n : ℕ => (-1 : ℝ) ^ n * (x ^ (2 * n + 1) / ((2 * n + 1 : ℕ) : ℝ)))
      (arctan x) := by
    simpa only [mul_div_assoc] using Real.hasSum_arctan (x := x) hx_abs
  -- f n = x^(2n+1)/(2n+1) 单调递减。
  have hanti : Antitone fun n : ℕ => x ^ (2 * n + 1) / ((2 * n + 1 : ℕ) : ℝ) := by
    refine antitone_nat_of_succ_le fun n => ?_
    -- 只需证 f (n+1) ≤ f n：分子因 x < 1 而变小，分母变大。
    calc
      x ^ (2 * (n + 1) + 1) / ((2 * (n + 1) + 1 : ℕ) : ℝ)
          ≤ x ^ (2 * n + 1) / ((2 * (n + 1) + 1 : ℕ) : ℝ) :=
        div_le_div_of_nonneg_right
          (pow_le_pow_of_le_one (le_of_lt hx0) (le_of_lt hx1) (by omega)) (by positivity)
      _ ≤ x ^ (2 * n + 1) / ((2 * n + 1 : ℕ) : ℝ) :=
        div_le_div_of_nonneg_left (by positivity) (by positivity)
          (by exact_mod_cast (show 2 * n + 1 ≤ 2 * (n + 1) + 1 by omega))
  -- f 可和：它被几何级数 x * (x^2)^n 控制。
  have hgeom : Summable fun n : ℕ => x * (x ^ 2) ^ n :=
    Summable.mul_left x
      (summable_geometric_of_lt_one (sq_nonneg x)
        (pow_lt_one₀ (le_of_lt hx0) hx1 (by norm_num)))
  have hf : Summable fun n : ℕ => x ^ (2 * n + 1) / ((2 * n + 1 : ℕ) : ℝ) := by
    refine Summable.of_nonneg_of_le (fun n => by positivity) (fun n => ?_) hgeom
    have hden : (1 : ℝ) ≤ ((2 * n + 1 : ℕ) : ℝ) := by
      push_cast
      have hn : (0 : ℝ) ≤ n := Nat.cast_nonneg n
      linarith
    calc
      x ^ (2 * n + 1) / ((2 * n + 1 : ℕ) : ℝ) ≤ x ^ (2 * n + 1) / 1 :=
        div_le_div_of_nonneg_left (by positivity) (by norm_num) hden
      _ = x * (x ^ 2) ^ n := by ring
  -- 套用交错级数误差界，并把 `tsum` 换成 `arctan x`。
  have herr := alternating_series_error_bound
    (fun n : ℕ => x ^ (2 * n + 1) / ((2 * n + 1 : ℕ) : ℝ)) hanti hf N
  rw [hsum.tsum_eq] at herr
  simpa [arctanPartial, mul_div_assoc] using herr

/-! ## 第 3 步：π/4 的 arctan 表示

`tan (α + β) = (tan α + tan β) / (1 - tan α tan β)`。取
`tan α = 1/2`、`tan β = 1/3`，则右边为
`(1/2 + 1/3) / (1 - 1/6) = 1`，所以 `α + β = π/4`。
Mathlib 已把这一步封装为 `Real.arctan_add`。 -/

/-- `π / 4 = arctan (1/2) + arctan (1/3)`（Euler 公式）。 -/
theorem arctan_half_add_arctan_third :
    arctan (1 / 2 : ℝ) + arctan (1 / 3 : ℝ) = π / 4 := by
  rw [Real.arctan_add (x := (1 / 2 : ℝ)) (y := (1 / 3 : ℝ)) (by norm_num)]
  rw [show ((1 / 2 : ℝ) + 1 / 3) / (1 - (1 / 2 : ℝ) * (1 / 3)) = 1 by norm_num,
    Real.arctan_one]

/-- 等价形式：`π = 4 * (arctan (1/2) + arctan (1/3))`。 -/
theorem pi_eq_four_mul_arctan :
    π = 4 * (arctan (1 / 2 : ℝ) + arctan (1 / 3 : ℝ)) := by
  rw [show π = 4 * (π / 4) by ring, ← arctan_half_add_arctan_third]

/-! ## 第 4 步：有限计算给出 π 的区间

取 `N = 12`。两个级数的截断误差之和约为 `4.8 * 10^-9`，
远小于 `3.1415927 - 3.1415926 = 10^-7`，因此 7 位小数足以确定区间。

这里 `norm_num` 负责展开 `arctanPartial`（12 项有理数幂与除法），
`nlinarith` 负责把误差界线性组合成最终的上下界。 -/

/-- **主定理**：π 的严格数值界，完全由 Lean 内核检查。 -/
theorem pi_bounds : (3.1415926 : ℝ) < π ∧ π < 3.1415927 := by
  have hpi := pi_eq_four_mul_arctan
  have h1 := arctan_error_bound (x := (1 / 2 : ℝ)) (by norm_num) (by norm_num) 12
  have h2 := arctan_error_bound (x := (1 / 3 : ℝ)) (by norm_num) (by norm_num) 12
  have h1' := abs_le.mp h1
  have h2' := abs_le.mp h2
  -- 截断部分和减去误差，仍然大于 3.1415926（有理数计算）。
  have hlow : (3.1415926 : ℝ) <
      4 * (arctanPartial (1 / 2) 12 + arctanPartial (1 / 3) 12) -
        4 * ((1 / 2 : ℝ) ^ (2 * 12 + 1) / ((2 * 12 + 1 : ℕ) : ℝ) +
          (1 / 3 : ℝ) ^ (2 * 12 + 1) / ((2 * 12 + 1 : ℕ) : ℝ)) := by
    norm_num [arctanPartial]
  -- 截断部分和加上误差，仍然小于 3.1415927（有理数计算）。
  have hhigh : 4 * (arctanPartial (1 / 2) 12 + arctanPartial (1 / 3) 12) +
        4 * ((1 / 2 : ℝ) ^ (2 * 12 + 1) / ((2 * 12 + 1 : ℕ) : ℝ) +
          (1 / 3 : ℝ) ^ (2 * 12 + 1) / ((2 * 12 + 1 : ℕ) : ℝ)) < 3.1415927 := by
    norm_num [arctanPartial]
  constructor
  · rw [hpi]
    nlinarith [h1'.1, h1'.2, h2'.1, h2'.2]
  · rw [hpi]
    nlinarith [h1'.1, h1'.2, h2'.1, h2'.2]

end

end PiProof
