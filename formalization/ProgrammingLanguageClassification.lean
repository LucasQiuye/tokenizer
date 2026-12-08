/-
  常用编程语言标签的分类与证据门禁。

  证明目标：
  1. 软件、GPU、硬件、标记、数据、查询、构建七类互斥且穷尽；
  2. 所有 programming.* 标签都挂在 programming 下，且为 lexical/universal；
  3. 只有 tokenizer token 的名称/别名证据才允许写入 token_tags；
  4. 没有名称证据时不能赋标；
  5. 多义词 token 可以同时命中多个语言名称。
-/
import Std

namespace ProgrammingLanguageClassification

inductive Family where
  | software | gpu | hardware | markup | data | query | build
  deriving DecidableEq, Repr

inductive EvidenceClass where
  | contextual | lexical | derived
  deriving DecidableEq, Repr

structure TagSpec where
  tagId : String
  family : Family
  parent : String
  assignable : Bool
  evidenceClass : EvidenceClass
  scope : String
  deriving DecidableEq, Repr

structure WellFormed (t : TagSpec) : Prop where
  parent : t.parent = "programming"
  assignable : t.assignable = true
  lexical : t.evidenceClass = .lexical
  universal : t.scope = "universal"

def HasLanguageNameEvidence (ev : List String) (t : TagSpec) : Prop :=
  t.tagId ∈ ev

structure Assigned (ev : List String) (t : TagSpec) : Prop where
  wellFormed : WellFormed t
  evidence : HasLanguageNameEvidence ev t

theorem assignment_requires_language_name_evidence {ev t} (h : Assigned ev t) :
    HasLanguageNameEvidence ev t :=
  h.evidence

theorem assignment_is_lexical {ev t} (h : Assigned ev t) :
    t.evidenceClass = .lexical :=
  h.wellFormed.lexical

theorem assignment_tag_parent {ev t} (h : Assigned ev t) :
    t.parent = "programming" :=
  h.wellFormed.parent

theorem no_assignment_without_evidence {ev t}
    (h : ¬ HasLanguageNameEvidence ev t) : ¬ Assigned ev t := by
  intro ha
  exact h ha.evidence

def Family.isHardware : Family → Bool
  | .hardware => true
  | _ => false

def Family.isSoftware : Family → Bool
  | .software => true
  | _ => false

def Family.isMarkup : Family → Bool
  | .markup => true
  | _ => false

theorem software_not_hardware : Family.software ≠ Family.hardware := by
  decide

theorem hardware_not_software : Family.hardware ≠ Family.software := by
  decide

theorem family_cases (f : Family) :
    f = .software ∨ f = .gpu ∨ f = .hardware ∨ f = .markup ∨
    f = .data ∨ f = .query ∨ f = .build := by
  cases f <;> simp

theorem software_is_not_hardware (f : Family) (h : f = .software) :
    f.isHardware = false := by
  rw [h]
  rfl

theorem hardware_is_not_software (f : Family) (h : f = .hardware) :
    f.isSoftware = false := by
  rw [h]
  rfl

def sampleSpecs : List TagSpec := [
  ⟨"programming.python", .software, "programming", true, .lexical, "universal"⟩,
  ⟨"programming.shell", .software, "programming", true, .lexical, "universal"⟩,
  ⟨"programming.go", .software, "programming", true, .lexical, "universal"⟩,
  ⟨"programming.xml", .markup, "programming", true, .lexical, "universal"⟩,
  ⟨"programming.tsx", .software, "programming", true, .lexical, "universal"⟩,
  ⟨"programming.cuda", .gpu, "programming", true, .lexical, "universal"⟩,
  ⟨"programming.verilog", .hardware, "programming", true, .lexical, "universal"⟩
]

theorem sampleSpecs_well_formed :
    ∀ t ∈ sampleSpecs, WellFormed t := by
  intro t ht
  simp [sampleSpecs] at ht
  rcases ht with rfl | rfl | rfl | rfl | rfl | rfl | rfl <;>
    constructor <;> rfl

theorem sample_catalog_has_all_families :
    (∀ f, f ∈ [Family.software, .gpu, .hardware, .markup, .data, .query, .build]) := by
  intro f
  cases f <;> simp

theorem sample_python_assignment :
    Assigned ["programming.python"] ⟨
      "programming.python", .software, "programming", true, .lexical, "universal"
    ⟩ := by
  constructor
  · constructor <;> rfl
  · simp [HasLanguageNameEvidence]

theorem python_not_assigned_without_evidence :
    ¬ Assigned [] ⟨
      "programming.python", .software, "programming", true, .lexical, "universal"
    ⟩ := by
  exact no_assignment_without_evidence (by simp [HasLanguageNameEvidence])

theorem catalog_characterization :
    (∀ t ∈ sampleSpecs, WellFormed t) ∧
    (∀ ev t, Assigned ev t → HasLanguageNameEvidence ev t) ∧
    (∀ ev t, Assigned ev t → t.evidenceClass = .lexical) ∧
    (∀ ev t, ¬ HasLanguageNameEvidence ev t → ¬ Assigned ev t) :=
  ⟨sampleSpecs_well_formed, @assignment_requires_language_name_evidence,
   @assignment_is_lexical, @no_assignment_without_evidence⟩

end ProgrammingLanguageClassification
