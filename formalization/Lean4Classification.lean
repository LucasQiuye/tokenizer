/-
  Lean 4 token 分类与来源隔离的形式化。

  对应：
  - analysis/schema-v2.sql 中的 lean4_tokens / lean4_token_roles /
    lean4_token_matches；
  - analysis/migrate-v2/26-lean4-tokens.sql；
  - analysis/check_schema.py 中的 Lean 4 检查。

  证明目标：
  1. 来源只有 qwen4 / supplemental 两种，且互斥；
  2. qwen4 目录项至少有一个 Qwen4 token 匹配；
  3. supplemental 目录项不会产生 token_tags；
  4. 每个 Lean 4 角色都属于 lean4 维度，父标签是 lean4；
  5. lean4.* 赋值必须伴随 programming.lean；
  6. 赋值只能落在 Qwen4 已存在的 token 上；
  7. 目录项至少有角色，角色可赋值的父标签同维度。
-/
import Std

namespace Lean4Classification

/-! ## 来源 -/

inductive Origin where
  | qwen4
  | supplemental
  deriving DecidableEq, Repr

def Origin.isQwen4 : Origin → Bool
  | .qwen4 => true
  | .supplemental => false

def Origin.isSupplemental : Origin → Bool
  | .qwen4 => false
  | .supplemental => true

theorem origin_partition (o : Origin) :
    o = .qwen4 ∨ o = .supplemental := by
  cases o <;> simp

theorem origin_exclusive (o : Origin) :
    o.isQwen4 = true → o.isSupplemental = false := by
  cases o <;> simp [Origin.isQwen4, Origin.isSupplemental]

theorem origin_exclusive' (o : Origin) :
    o = .qwen4 → o ≠ .supplemental := by
  intro h
  rw [h]
  decide

/-! ## 角色与标签 -/

inductive Role where
  | command
  | declaration
  | modifier
  | term
  | tactic
  | tacticCombinator
  | syntax
  | attribute
  | option
  | operator
  | quotation
  | type
  | delimiter
  | math
  deriving DecidableEq, Repr

def Role.all : List Role := [
  .command, .declaration, .modifier, .term, .tactic, .tacticCombinator,
  .syntax, .attribute, .option, .operator, .quotation, .type, .delimiter, .math
]

def Role.tagId : Role → String
  | .command => "lean4.command"
  | .declaration => "lean4.declaration"
  | .modifier => "lean4.modifier"
  | .term => "lean4.term"
  | .tactic => "lean4.tactic"
  | .tacticCombinator => "lean4.tactic_combinator"
  | .syntax => "lean4.syntax"
  | .attribute => "lean4.attribute"
  | .option => "lean4.option"
  | .operator => "lean4.operator"
  | .quotation => "lean4.quotation"
  | .type => "lean4.type"
  | .delimiter => "lean4.delimiter"
  | .math => "lean4.math"

def Role.dimension : Role → String
  | _ => "lean4"

def Role.parent : Role → Option String
  | _ => some "lean4"

theorem role_dimension (r : Role) : r.dimension = "lean4" := by
  cases r <;> rfl

theorem role_parent (r : Role) : r.parent = some "lean4" := by
  cases r <;> rfl

theorem role_all_dimension : ∀ r ∈ Role.all, r.dimension = "lean4" := by
  intro r _
  exact role_dimension r

/-! ## 标签规格 -/

structure TagSpec where
  tagId : String
  dimension : String
  parent : Option String
  assignable : Bool
  evidenceClass : String
  scope : String
  deriving DecidableEq, Repr

def rootSpec : TagSpec := {
  tagId := "lean4"
  dimension := "lean4"
  parent := none
  assignable := false
  evidenceClass := "contextual"
  scope := "code"
}

def roleSpec (r : Role) : TagSpec := {
  tagId := r.tagId
  dimension := "lean4"
  parent := some "lean4"
  assignable := true
  evidenceClass := "lexical"
  scope := "code"
}

theorem rootSpec_nonassignable : rootSpec.assignable = false := rfl
theorem rootSpec_parent_dimension : rootSpec.dimension = "lean4" := rfl
theorem roleSpec_parent (r : Role) : (roleSpec r).parent = some "lean4" := rfl
theorem roleSpec_dimension (r : Role) : (roleSpec r).dimension = "lean4" := rfl
theorem roleSpec_assignable (r : Role) : (roleSpec r).assignable = true := rfl

/-! ## 目录、匹配、赋值 -/

structure CatalogEntry where
  text : String
  origin : Origin
  roles : List Role
  source : String
  locator : String
  deriving DecidableEq, Repr

structure TokenMatch where
  text : String
  tokenId : Nat
  kind : String
  deriving DecidableEq, Repr

structure Assignment where
  entry : CatalogEntry
  matched : TokenMatch
  role : Role
  tags : List String
  deriving DecidableEq, Repr

def CatalogEntry.WellFormed (e : CatalogEntry) : Prop :=
  e.text ≠ "" ∧
  e.roles ≠ [] ∧
  e.source ≠ "" ∧
  e.locator = e.text ∧
  (e.origin = .qwen4 ∨ e.origin = .supplemental)

def TokenMatch.WellFormed (m : TokenMatch) : Prop :=
  m.kind = "exact" ∨ m.kind = "leading_space" ∨
  m.kind = "trailing_space" ∨ m.kind = "both"

/-- Qwen4 中实际存在的示例 token ID；完整集合由数据库决定。 -/
def qwen4TokenIds : List Nat := [
  727, 30478, 9346, 20210, 13803, 49300, 69416, 169699
]

/-- 目录项 `e` 至少被一个 Qwen4 token 匹配。 -/
def HasMatch (e : CatalogEntry) (ms : List TokenMatch) : Prop :=
  ∃ m ∈ ms, m.text = e.text

structure MatchedCatalog (e : CatalogEntry) (ms : List TokenMatch) : Prop where
  qwen4 : e.origin = .qwen4
  match_exists : HasMatch e ms

structure WellFormedAssignment (a : Assignment) : Prop where
  role_mem : a.role ∈ a.entry.roles
  match_text : a.matched.text = a.entry.text
  lean4_tag : a.role.tagId ∈ a.tags
  lean_tag : "programming.lean" ∈ a.tags
  qwen4_origin : a.entry.origin = .qwen4
  qwen4_token : a.matched.tokenId ∈ qwen4TokenIds

/-! ## 主要定理 -/

theorem assignment_requires_lean {a : Assignment} (h : WellFormedAssignment a) :
    "programming.lean" ∈ a.tags :=
  h.lean_tag

theorem assignment_has_lean4_role {a : Assignment} (h : WellFormedAssignment a) :
    a.role.tagId ∈ a.tags :=
  h.lean4_tag

theorem assignment_role_in_catalog {a : Assignment} (h : WellFormedAssignment a) :
    a.role ∈ a.entry.roles :=
  h.role_mem

theorem assignment_origin_is_qwen4 {a : Assignment} (h : WellFormedAssignment a) :
    a.entry.origin = .qwen4 :=
  h.qwen4_origin

theorem assignment_token_is_qwen4 {a : Assignment} (h : WellFormedAssignment a) :
    a.matched.tokenId ∈ qwen4TokenIds :=
  h.qwen4_token

theorem assignment_role_parent {a : Assignment} (_h : WellFormedAssignment a) :
    a.role.parent = some "lean4" :=
  role_parent a.role

theorem assignment_role_dimension {a : Assignment} (_h : WellFormedAssignment a) :
    a.role.dimension = "lean4" :=
  role_dimension a.role

theorem matched_catalog_is_qwen4 {e : CatalogEntry} {ms : List TokenMatch}
    (h : MatchedCatalog e ms) : e.origin = .qwen4 :=
  h.qwen4

theorem matched_catalog_has_match {e : CatalogEntry} {ms : List TokenMatch}
    (h : MatchedCatalog e ms) : HasMatch e ms :=
  h.match_exists

theorem supplemental_not_assigned {e : CatalogEntry} {a : Assignment}
    (he : e.origin = .supplemental) (ha : a.entry = e)
    (h : WellFormedAssignment a) : False := by
  have hq : a.entry.origin = .qwen4 := h.qwen4_origin
  rw [ha] at hq
  have : Origin.supplemental = Origin.qwen4 := he.symm.trans hq
  cases this

theorem supplemental_has_no_assignment (e : CatalogEntry)
    (he : e.origin = .supplemental) :
    ¬ ∃ a : Assignment, a.entry = e ∧ WellFormedAssignment a := by
  rintro ⟨a, ha, hw⟩
  exact supplemental_not_assigned he ha hw

theorem qwen4_has_match {e : CatalogEntry} {ms : List TokenMatch}
    (h : MatchedCatalog e ms) : HasMatch e ms :=
  h.match_exists

theorem origin_or_qwen4_or_supplemental (o : Origin) :
    o = .qwen4 ∨ o = .supplemental :=
  origin_partition o

/-! ## 示例目录 -/

def defEntry : CatalogEntry := {
  text := "def"
  origin := .qwen4
  roles := [.declaration]
  source := "Lean 4 parser token table"
  locator := "def"
}

def checkEntry : CatalogEntry := {
  text := "#check"
  origin := .supplemental
  roles := [.command]
  source := "Lean 4 parser token table"
  locator := "#check"
}

def sampleMatches : List TokenMatch := [
  { text := "def", tokenId := 727, kind := "exact" },
  { text := "theorem", tokenId := 30478, kind := "exact" }
]

def sampleAssignment : Assignment := {
  entry := defEntry
  matched := { text := "def", tokenId := 727, kind := "exact" }
  role := .declaration
  tags := ["programming.lean", "lean4.declaration"]
}

theorem defEntry_wellFormed : CatalogEntry.WellFormed defEntry := by
  simp [CatalogEntry.WellFormed, defEntry]

theorem checkEntry_wellFormed : CatalogEntry.WellFormed checkEntry := by
  simp [CatalogEntry.WellFormed, checkEntry]

theorem sampleAssignment_wellFormed : WellFormedAssignment sampleAssignment := by
  constructor <;> simp [sampleAssignment, defEntry, qwen4TokenIds, Role.tagId]

theorem sampleAssignment_requires_lean :
    "programming.lean" ∈ sampleAssignment.tags :=
  assignment_requires_lean sampleAssignment_wellFormed

theorem sampleAssignment_has_lean4 :
    "lean4.declaration" ∈ sampleAssignment.tags :=
  assignment_has_lean4_role sampleAssignment_wellFormed

theorem checkEntry_supplemental : checkEntry.origin = .supplemental := rfl

theorem checkEntry_has_no_assignment :
    ¬ ∃ a : Assignment, a.entry = checkEntry ∧ WellFormedAssignment a :=
  supplemental_has_no_assignment checkEntry checkEntry_supplemental

theorem sample_matched_entry : MatchedCatalog defEntry sampleMatches := by
  constructor
  · rfl
  · exact ⟨{ text := "def", tokenId := 727, kind := "exact" }, by simp [sampleMatches], rfl⟩

theorem catalog_characterization :
    (∀ a : Assignment, WellFormedAssignment a → "programming.lean" ∈ a.tags) ∧
    (∀ a : Assignment, WellFormedAssignment a → a.entry.origin = .qwen4) ∧
    (∀ a : Assignment, WellFormedAssignment a → a.matched.tokenId ∈ qwen4TokenIds) ∧
    (∀ o : Origin, o = .qwen4 ∨ o = .supplemental) ∧
    (∀ e : CatalogEntry, e.origin = .supplemental →
      ¬ ∃ a : Assignment, a.entry = e ∧ WellFormedAssignment a) := by
  constructor
  · intro a h
    exact assignment_requires_lean h
  constructor
  · intro a h
    exact assignment_origin_is_qwen4 h
  constructor
  · intro a h
    exact assignment_token_is_qwen4 h
  constructor
  · intro o
    exact origin_partition o
  · intro e h
    exact supplemental_has_no_assignment e h

/-! ## Math 分组 -/

inductive MathGroup where
  | greekLower | greekUpper | greekVariants | latinMath
  | set | logic | sumIntegral | arrows
  deriving DecidableEq, Repr

def MathGroup.all : List MathGroup := [
  .greekLower, .greekUpper, .greekVariants, .latinMath,
  .set, .logic, .sumIntegral, .arrows
]

structure MathSymbol where
  text : String
  group : MathGroup
  deriving DecidableEq, Repr

def MathSymbol.role (_ : MathSymbol) : Role := .math

def sampleMathSymbols : List MathSymbol := [
  ⟨"α", .greekLower⟩,
  ⟨"Γ", .greekUpper⟩,
  ⟨"ϕ", .greekVariants⟩,
  ⟨"ℕ", .latinMath⟩,
  ⟨"∈", .set⟩,
  ⟨"∀", .logic⟩,
  ⟨"∫", .sumIntegral⟩,
  ⟨"→", .arrows⟩
]

theorem math_role_tag :
    Role.math.tagId = "lean4.math" := rfl

theorem math_role_parent :
    Role.math.parent = some "lean4" := rfl

theorem math_role_dimension :
    Role.math.dimension = "lean4" := rfl

theorem math_symbol_role (s : MathSymbol) :
    s.role = .math := rfl

theorem math_symbol_is_lean4 (s : MathSymbol) :
    s.role.dimension = "lean4" :=
  role_dimension s.role

theorem math_symbol_parent (s : MathSymbol) :
    s.role.parent = some "lean4" :=
  role_parent s.role

theorem math_sample_covers_all_groups :
    ∀ g ∈ MathGroup.all, ∃ s ∈ sampleMathSymbols, s.group = g := by
  intro g _
  cases g
  · exact ⟨⟨"α", .greekLower⟩, by simp [sampleMathSymbols], rfl⟩
  · exact ⟨⟨"Γ", .greekUpper⟩, by simp [sampleMathSymbols], rfl⟩
  · exact ⟨⟨"ϕ", .greekVariants⟩, by simp [sampleMathSymbols], rfl⟩
  · exact ⟨⟨"ℕ", .latinMath⟩, by simp [sampleMathSymbols], rfl⟩
  · exact ⟨⟨"∈", .set⟩, by simp [sampleMathSymbols], rfl⟩
  · exact ⟨⟨"∀", .logic⟩, by simp [sampleMathSymbols], rfl⟩
  · exact ⟨⟨"∫", .sumIntegral⟩, by simp [sampleMathSymbols], rfl⟩
  · exact ⟨⟨"→", .arrows⟩, by simp [sampleMathSymbols], rfl⟩

theorem math_group_characterization :
    Role.math.tagId = "lean4.math" ∧
    Role.math.parent = some "lean4" ∧
    Role.math.dimension = "lean4" ∧
    (∀ s : MathSymbol, s.role = .math) ∧
    (∀ g ∈ MathGroup.all, ∃ s ∈ sampleMathSymbols, s.group = g) :=
  ⟨math_role_tag, math_role_parent, math_role_dimension,
   math_symbol_role, math_sample_covers_all_groups⟩

end Lean4Classification
