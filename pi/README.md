# 用 Lean 4 证明 π 的数值界（从零基础开始）

最终结论由 Lean 内核检查，而不是浮点运算：

```lean
theorem pi_bounds : (3.1415926 : ℝ) < π ∧ π < 3.1415927
```

证明只依赖 Mathlib 的标准公理，`#print axioms` 输出：

```
'PiProof.pi_bounds' depends on axioms: [propext, Classical.choice, Quot.sound]
```

目录：

| 文件 | 内容 |
| --- | --- |
| `Pi/Intro.lean` | Lean 4 零基础速览：类型、命题、常用 tactic |
| `Pi/Basic.lean` | 主证明：arctan 级数 + 交错级数误差界 + 12 项有理数计算 |
| `Pi.lean` | 库入口，导入上面两个文件 |
| `lakefile.toml` | Lake 配置，锁定 Mathlib `v4.36.0` |
| `lean-toolchain` | Lean `v4.36.0` |

---

## 1. 快速开始

本目录已经是一个可直接构建的 Lake 工程。已装好 Lean 与 Mathlib 缓存的环境只需：

```bash
cd pi
lake build
```

期望输出结尾：

```
Build completed successfully
```

只检查主证明文件：

```bash
lake env lean Pi/Basic.lean
```

没有输出就是通过。

### 从一台空机器开始

1. 安装 `elan`（Lean 版本管理器）：

   ```bash
   curl https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh -sSf | sh
   source ~/.profile   # 或重开终端
   ```

2. 新建一个依赖 Mathlib 的工程：

   ```bash
   lake new pi math
   cd pi
   ```

   `math` 模板会生成 `lakefile.toml` 并要求 Mathlib。本工程把它固定在
   `v4.36.0`，与 `lean-toolchain` 中的 Lean 版本一致。

3. 下载 Mathlib 的预编译缓存（约 7 GB；只做一次）：

   ```bash
   lake update
   lake exe cache get
   ```

4. 构建：

   ```bash
   lake build
   ```

> 如果没有缓存，Lake 会从源码编译 Mathlib，通常要几十分钟到几小时。
> `lake exe cache get` 下载的是与当前 Mathlib commit 完全对应的 `.olean` 文件，
> 不会改变证明的正确性。

---

## 2. Lean 4 零基础速览

打开 `Pi/Intro.lean`，里面每个 `example` 都可编译。核心只有两条：

1. **类型与项**：`2 + 2 : ℕ` 表示 `2 + 2` 是自然数。
2. **命题即类型，证明即项**：若 `P : Prop`，则 `hp : P` 就是“P 成立”的证明；
   `P → Q` 是一个函数类型，把 P 的证明变成 Q 的证明。

证明通常用 tactic 写：

| tactic | 用途 | 例子 |
| --- | --- | --- |
| `norm_num` | 具体数字/有理数计算 | `example : (2:ℕ)+2 = 4 := by norm_num` |
| `ring` | 交换环上的多项式恒等式 | `example (x:ℝ) : (x+1)^2 = x^2+2*x+1 := by ring` |
| `linarith` | 线性不等式 | `example (x y:ℝ) (h:x<y) : x≤y := by linarith` |
| `nlinarith` | 需要乘法的非线性不等式 | `example (x:ℝ) : 0 ≤ x^2 := by nlinarith [sq_nonneg x]` |
| `omega` | 自然数/整数线性算术 | `example (n:ℕ) : n ≤ n+1 := by omega` |
| `positivity` | 证明正性/非负性 | `example (x:ℝ) : 0 ≤ x^2 := by positivity` |
| `rw` | 用等式改写 | `rw [h1, h2]` |
| `calc` | 写等式/不等式链 | 见 `Pi/Intro.lean` |

---

## 3. 数学证明

### 3.1 把 π 拆成两个 arctan

对 `tan` 有加法公式

$$
\tan(\alpha+\beta)=\frac{\tan\alpha+\tan\beta}{1-\tan\alpha\tan\beta}.
$$

取 $\tan\alpha=1/2$、$\tan\beta=1/3$，则

$$
\frac{1/2+1/3}{1-(1/2)(1/3)}
=\frac{5/6}{5/6}=1,
$$

所以 $\alpha+\beta=\arctan 1=\pi/4$。即

$$
\frac{\pi}{4}=\arctan\frac12+\arctan\frac13.
$$

Lean 中由 `Real.arctan_add` 一步得到；对应定理
`PiProof.arctan_half_add_arctan_third`。

### 3.2 arctan 的麦克劳林级数

对 $|x|<1$，由几何级数

$$
\frac{1}{1+t^2}=\sum_{k=0}^{\infty}(-t^2)^k
$$

逐项积分得

$$
\arctan x
=\sum_{k=0}^{\infty}(-1)^k\frac{x^{2k+1}}{2k+1}.
$$

这是交错级数。Mathlib 已证明它收敛到 `arctan x`：`Real.hasSum_arctan`。

### 3.3 交错级数的误差界

设 $f:\mathbb N\to\mathbb R$ 非负、单调递减、可和，则

$$
\left|\sum_{k=0}^{\infty}(-1)^k f(k)
-\sum_{k=0}^{N-1}(-1)^k f(k)\right|\le f(N).
$$

直观上，部分和在极限两侧来回摆动，每次摆动的幅度不超过第一个被舍弃的项。
Mathlib 的 `alternating_series_error_bound` 给出了这个结论。

在 `Pi/Basic.lean` 中取

$$
f_N(k)=\frac{x^{2k+1}}{2k+1},
$$

并证明它在 $0<x<1$ 时单调递减、被几何级数 $x(x^2)^k$ 控制，从而可和。
于是得到定理 `PiProof.arctan_error_bound`。

### 3.4 取 12 项做有理数计算

取 $x=1/2$ 与 $x=1/3$，各算前 12 项（$k=0,\dots,11$）：

| 量 | 数值 |
| --- | ---: |
| $4\cdot(S_{12}(1/2)+S_{12}(1/3))$ | `3.141592649716788...` |
| 误差上界 $4\left(\frac{(1/2)^{25}}{25}+\frac{(1/3)^{25}}{25}\right)$ | `4.76856e-9` |
| 下界 | `3.141592644948...` |
| 上界 | `3.141592654485...` |

因此

$$
3.1415926 < 3.1415926449\ldots \le \pi \le 3.1415926544\ldots < 3.1415927.
$$

Lean 中的分工：

- `norm_num [arctanPartial]` 展开 12 项并做精确有理数运算；
- `nlinarith` 把两个 arctan 的误差界线性组合，得到最终的 π 区间。

---

## 4. 代码结构

`Pi/Basic.lean` 中的关键声明：

```lean
/-- arctan 级数的前 N 项部分和。 -/
def arctanPartial (x : ℝ) (N : ℕ) : ℝ :=
  ∑ i ∈ range N, (-1 : ℝ) ^ i * x ^ (2 * i + 1) / ((2 * i + 1 : ℕ) : ℝ)

/-- 交错级数误差界：误差不超过第一个被舍弃的项。 -/
theorem arctan_error_bound {x : ℝ} (hx0 : 0 < x) (hx1 : x < 1) (N : ℕ) :
    |arctan x - arctanPartial x N| ≤ x ^ (2 * N + 1) / ((2 * N + 1 : ℕ) : ℝ)

/-- π/4 = arctan(1/2) + arctan(1/3)。 -/
theorem arctan_half_add_arctan_third :
    arctan (1 / 2 : ℝ) + arctan (1 / 3 : ℝ) = π / 4

/-- 主定理。 -/
theorem pi_bounds : (3.1415926 : ℝ) < π ∧ π < 3.1415927
```

---

## 5. 常见问题

**为什么不用 `#eval` 直接算 π？**
`Real.pi` 是不可计算的实数（`noncomputable`）；它的定义基于三角函数的零点/上确界，
不是浮点数。Lean 能检查的是“π 属于某个有理数区间”，这正是 `pi_bounds` 做的事。

**这算“计算”吗？**
算。所有数值都是精确有理数；`norm_num` 只做内核可验证的算术化简，
`nlinarith` 只做线性组合。没有浮点误差，也没有 `native_decide` 式的黑盒。

**能算更多位吗？**
可以。增大 `N`，用同样的误差界即可。也可改用收敛更快的 Machin 公式
$\pi/4=4\arctan(1/5)-\arctan(1/239)$；Mathlib 已有
`Real.four_mul_arctan_inv_5_sub_arctan_inv_239`。Mathlib 自带的
`Real.pi_gt_d20` / `Real.pi_lt_d20` 给出 20 位小数的界。

**`lake build` 很慢/占空间？**
Mathlib 缓存解压后约 7 GB。首次 `lake exe cache get` 之后，增量构建本工程只需几秒。

**版本不匹配？**
`lean-toolchain`、`lakefile.toml` 中的 Mathlib `rev`、缓存必须对应。
本工程固定为 Lean `v4.36.0` 与 Mathlib `v4.36.0`（commit `fc4f59e5`）。

---

## 6. 验证记录

本目录下实际执行过：

```bash
lake env lean Pi/Basic.lean   # 通过
lake env lean Pi/Intro.lean   # 通过
lake build                    # Build completed successfully
```

并用 `#print axioms PiProof.pi_bounds` 确认只依赖
`propext`、`Classical.choice`、`Quot.sound`，没有 `sorry`。
