/-
  Qwen4 trim 词表的形式化。

  对应：
  - 新的 trim_tokens / trim_token_variants / trim_token_tags；
  - analysis/migrate-v2/27-trim-tokens.sql；
  - analysis/check_schema.py 中的 trim 检查。

  设计约定：
  1. normalize 幂等；Qwen4 的 trim 版本以 normalize 后的文本为键。
  2. 每个 trim 组至少包含一个 Qwen4 token。
  3. 组内所有 token 的 normalize 文本相同。
  4. canonical 必须属于该组；有 exact 文本时优先 exact，否则取最小 source_rank。
  5. 一个源 token 最多属于一个 trim 组。
  6. trim 组的语义标签是组内所有成员语义标签的并集。
-/
import Std

namespace TrimTokenClassification

/-! ## 规范化 -/

structure Normalizer where
  norm : String → String
  idempotent : ∀ s, norm (norm s) = norm s

theorem trim_idempotent (n : Normalizer) (s : String) :
    n.norm (n.norm s) = n.norm s :=
  n.idempotent s

/-! ## 源 token 与 trim 组 -/

structure SourceToken where
  tokenId : Nat
  text : String
  sourceRank : Nat
  tags : List String
  deriving DecidableEq, Repr

structure TrimRow where
  trimId : Nat
  text : String
  canonical : SourceToken
  variants : List SourceToken
  sourceRank : Nat
  variantCount : Nat
  deriving DecidableEq, Repr

structure WellFormed (n : Normalizer) (r : TrimRow) : Prop where
  variants_nonempty : r.variants ≠ []
  canonical_mem : r.canonical ∈ r.variants
  same_key : ∀ v ∈ r.variants, n.norm v.text = r.text
  canonical_key : n.norm r.canonical.text = r.text
  exact_preferred : ∀ v ∈ r.variants, v.text = r.text → r.canonical.text = r.text
  rank_min_without_exact : ∀ v ∈ r.variants, v.text ≠ r.text →
    r.canonical.sourceRank ≤ v.sourceRank
  source_rank_min : ∀ v ∈ r.variants, r.sourceRank ≤ v.sourceRank
  source_rank_mem : ∃ v ∈ r.variants, v.sourceRank = r.sourceRank
  variant_count_eq : r.variantCount = r.variants.length

structure TrimTable where
  rows : List TrimRow
  deriving DecidableEq, Repr

structure WellFormedTable (n : Normalizer) (t : TrimTable) : Prop where
  rows_well_formed : ∀ r ∈ t.rows, WellFormed n r
  text_unique : ∀ r₁ ∈ t.rows, ∀ r₂ ∈ t.rows, r₁.text = r₂.text → r₁.trimId = r₂.trimId
  id_text : ∀ r₁ ∈ t.rows, ∀ r₂ ∈ t.rows, r₁.trimId = r₂.trimId → r₁.text = r₂.text
  variant_disjoint : ∀ r₁ ∈ t.rows, ∀ r₂ ∈ t.rows,
    ∀ v ∈ r₁.variants, v ∈ r₂.variants → r₁.trimId = r₂.trimId

/-! ## 组内性质 -/

theorem canonical_mem {n r} (h : WellFormed n r) : r.canonical ∈ r.variants :=
  h.canonical_mem

theorem variant_key {n r} (h : WellFormed n r) {v} (hv : v ∈ r.variants) :
    n.norm v.text = r.text :=
  h.same_key v hv

theorem canonical_key {n r} (h : WellFormed n r) :
    n.norm r.canonical.text = r.text :=
  h.canonical_key

theorem canonical_exact_preferred {n r} (h : WellFormed n r) {v}
    (hv : v ∈ r.variants) (hex : v.text = r.text) :
    r.canonical.text = r.text :=
  h.exact_preferred v hv hex

theorem canonical_min_rank_without_exact {n r} (h : WellFormed n r) {v}
    (hv : v ∈ r.variants) (hne : v.text ≠ r.text) :
    r.canonical.sourceRank ≤ v.sourceRank :=
  h.rank_min_without_exact v hv hne

theorem source_rank_is_min {n r} (h : WellFormed n r) {v}
    (hv : v ∈ r.variants) : r.sourceRank ≤ v.sourceRank :=
  h.source_rank_min v hv

theorem source_rank_attained {n r} (h : WellFormed n r) :
    ∃ v ∈ r.variants, v.sourceRank = r.sourceRank :=
  h.source_rank_mem

theorem variant_count_eq {n r} (h : WellFormed n r) :
    r.variantCount = r.variants.length :=
  h.variant_count_eq

/-! ## 标签并集 -/

def TrimRow.tags (r : TrimRow) : List String :=
  (r.variants.flatMap (fun v => v.tags)).eraseDups

theorem tags_mem_iff (r : TrimRow) (tag : String) :
    tag ∈ r.tags ↔ ∃ v ∈ r.variants, tag ∈ v.tags := by
  simp [TrimRow.tags, List.mem_eraseDups, List.mem_flatMap]

theorem canonical_tag_mem {n r} (h : WellFormed n r) {tag : String}
    (ht : tag ∈ r.canonical.tags) : tag ∈ r.tags := by
  rw [tags_mem_iff]
  exact ⟨r.canonical, h.canonical_mem, ht⟩

theorem variant_tag_mem {n r} (_h : WellFormed n r) {v : SourceToken} {tag : String}
    (hv : v ∈ r.variants) (ht : tag ∈ v.tags) : tag ∈ r.tags := by
  rw [tags_mem_iff]
  exact ⟨v, hv, ht⟩

/-! ## 表级性质 -/

theorem table_rows_well_formed {n t} (h : WellFormedTable n t) :
    ∀ r ∈ t.rows, WellFormed n r :=
  h.rows_well_formed

theorem table_text_unique {n t} (h : WellFormedTable n t) {r₁ r₂}
    (h₁ : r₁ ∈ t.rows) (h₂ : r₂ ∈ t.rows) (ht : r₁.text = r₂.text) :
    r₁.trimId = r₂.trimId :=
  h.text_unique r₁ h₁ r₂ h₂ ht

theorem table_id_unique {n t} (h : WellFormedTable n t) {r₁ r₂}
    (h₁ : r₁ ∈ t.rows) (h₂ : r₂ ∈ t.rows) (hi : r₁.trimId = r₂.trimId) :
    r₁.text = r₂.text :=
  h.id_text r₁ h₁ r₂ h₂ hi

theorem table_variant_partition {n t} (h : WellFormedTable n t) {r₁ r₂ v}
    (h₁ : r₁ ∈ t.rows) (h₂ : r₂ ∈ t.rows)
    (v₁ : v ∈ r₁.variants) (v₂ : v ∈ r₂.variants) :
    r₁.trimId = r₂.trimId :=
  h.variant_disjoint r₁ h₁ r₂ h₂ v v₁ v₂

/-! ## 汇总 -/

theorem trim_design_characterization :
    (∀ (n : Normalizer) (s : String), n.norm (n.norm s) = n.norm s) ∧
    (∀ n r, WellFormed n r → r.canonical ∈ r.variants) ∧
    (∀ n r, WellFormed n r → ∀ v ∈ r.variants, n.norm v.text = r.text) ∧
    (∀ n r, WellFormed n r → ∀ v ∈ r.variants, v.text = r.text →
      r.canonical.text = r.text) ∧
    (∀ n t, WellFormedTable n t → ∀ r₁ ∈ t.rows, ∀ r₂ ∈ t.rows,
      r₁.text = r₂.text → r₁.trimId = r₂.trimId) := by
  constructor
  · intro n s
    exact trim_idempotent n s
  constructor
  · intro n r h
    exact canonical_mem h
  constructor
  · intro n r h v hv
    exact variant_key h hv
  constructor
  · intro n r h v hv hex
    exact canonical_exact_preferred h hv hex
  · intro n t h r₁ h₁ r₂ h₂ ht
    exact table_text_unique h h₁ h₂ ht

end TrimTokenClassification
