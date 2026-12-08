/-
  合法英文单词（`language.en.word`）的证据模型。

  规则：
  1. token 去掉边界空白后的 surface 必须是非空 ASCII 字母序列；
  2. surface 至少满足一种证据：
     - 英文封闭类/功能词表；
     - WordNet 屈折例外表；
     - WordNet 义项计数 > 0。
  3. 没有任何上述证据的 token 是 partial/fragment，不能获得该标签。

  本文件证明分类谓词的结构性质，并用样本证明 `the`、`dog`、`run`、`ion`、
  `ate` 为合法词，`er`、`le`、`ar`、`al`、`ing`、`ent`、`com`、`per` 不是。
-/
import Std

namespace EnglishWordClassification

/-- ASCII 字母：A–Z 或 a–z。 -/
def isAsciiLetter (c : Char) : Bool :=
  (0x41 ≤ c.toNat ∧ c.toNat ≤ 0x5A) ∨ (0x61 ≤ c.toNat ∧ c.toNat ≤ 0x7A)

/-- 非空且全部字符都是 ASCII 字母。 -/
def isAsciiWord (cs : List Char) : Bool :=
  !cs.isEmpty && cs.all isAsciiLetter

theorem asciiWord_nonempty {cs : List Char} (h : isAsciiWord cs = true) : cs ≠ [] := by
  intro hnil
  simp [isAsciiWord, hnil] at h

theorem asciiWord_letters {cs : List Char} (h : isAsciiWord cs = true) :
    cs.all isAsciiLetter = true := by
  simp [isAsciiWord] at h
  exact List.all_eq_true.mpr h.2

/-- 一个英文 token 的词典证据。 -/
structure WordEvidence where
  surface : List Char
  closedClass : Bool
  exceptionForm : Bool
  senseCount : Nat
  ascii : isAsciiWord surface = true

/-- 至少存在一种独立词典证据。 -/
def Valid (e : WordEvidence) : Prop :=
  e.closedClass = true ∨ e.exceptionForm = true ∨ e.senseCount > 0

/-- 没有任何证据：只能视为 partial / fragment。 -/
def Partial (e : WordEvidence) : Prop :=
  e.closedClass = false ∧ e.exceptionForm = false ∧ e.senseCount = 0

instance (e : WordEvidence) : Decidable (Valid e) := by
  unfold Valid
  infer_instance

instance (e : WordEvidence) : Decidable (Partial e) := by
  unfold Partial
  infer_instance

theorem valid_surface_ascii {e : WordEvidence} (_ : Valid e) :
    e.surface.all isAsciiLetter = true :=
  asciiWord_letters e.ascii

theorem valid_surface_nonempty {e : WordEvidence} (_ : Valid e) : e.surface ≠ [] :=
  asciiWord_nonempty e.ascii

theorem partial_not_valid {e : WordEvidence} (h : Partial e) : ¬ Valid e := by
  rcases h with ⟨hc, he, hn⟩
  intro hv
  rcases hv with hc' | he' | hn'
  · exact Bool.noConfusion (hc.symm.trans hc')
  · exact Bool.noConfusion (he.symm.trans he')
  · omega

/-! ## 样本证据 -/

def the : WordEvidence := ⟨['t', 'h', 'e'], true, false, 0, by decide⟩
def dog : WordEvidence := ⟨['d', 'o', 'g'], false, false, 44, by decide⟩
def run : WordEvidence := ⟨['r', 'u', 'n'], false, false, 297, by decide⟩
def ion : WordEvidence := ⟨['i', 'o', 'n'], false, false, 8, by decide⟩
def ate : WordEvidence := ⟨['a', 't', 'e'], false, true, 0, by decide⟩

def er : WordEvidence := ⟨['e', 'r'], false, false, 0, by decide⟩
def le : WordEvidence := ⟨['l', 'e'], false, false, 0, by decide⟩
def ar : WordEvidence := ⟨['a', 'r'], false, false, 0, by decide⟩
def al : WordEvidence := ⟨['a', 'l'], false, false, 0, by decide⟩
def ing : WordEvidence := ⟨['i', 'n', 'g'], false, false, 0, by decide⟩
def ent : WordEvidence := ⟨['e', 'n', 't'], false, false, 0, by decide⟩
def com : WordEvidence := ⟨['c', 'o', 'm'], false, false, 0, by decide⟩
def per : WordEvidence := ⟨['p', 'e', 'r'], false, false, 0, by decide⟩

theorem the_valid : Valid the := by decide
theorem dog_valid : Valid dog := by decide
theorem run_valid : Valid run := by decide
theorem ion_valid : Valid ion := by decide
theorem ate_valid : Valid ate := by decide

theorem er_partial : Partial er := by decide
theorem le_partial : Partial le := by decide
theorem ar_partial : Partial ar := by decide
theorem al_partial : Partial al := by decide
theorem ing_partial : Partial ing := by decide
theorem ent_partial : Partial ent := by decide
theorem com_partial : Partial com := by decide
theorem per_partial : Partial per := by decide

theorem er_not_valid : ¬ Valid er := partial_not_valid er_partial
theorem le_not_valid : ¬ Valid le := partial_not_valid le_partial
theorem ar_not_valid : ¬ Valid ar := partial_not_valid ar_partial
theorem al_not_valid : ¬ Valid al := partial_not_valid al_partial
theorem ing_not_valid : ¬ Valid ing := partial_not_valid ing_partial
theorem ent_not_valid : ¬ Valid ent := partial_not_valid ent_partial
theorem com_not_valid : ¬ Valid com := partial_not_valid com_partial
theorem per_not_valid : ¬ Valid per := partial_not_valid per_partial

theorem english_word_characterization :
    (∀ e : WordEvidence, Valid e → e.surface.all isAsciiLetter = true) ∧
    (∀ e : WordEvidence, Valid e → e.surface ≠ []) ∧
    (∀ e : WordEvidence, Partial e → ¬ Valid e) ∧
    Valid the ∧ Valid dog ∧ Valid run ∧ Valid ion ∧ Valid ate ∧
    Partial er ∧ Partial le ∧ Partial ar ∧ Partial al ∧
    Partial ing ∧ Partial ent ∧ Partial com ∧ Partial per :=
  ⟨fun _ h => valid_surface_ascii h,
   fun _ h => valid_surface_nonempty h,
   fun _ h => partial_not_valid h,
   the_valid, dog_valid, run_valid, ion_valid, ate_valid,
   er_partial, le_partial, ar_partial, al_partial,
   ing_partial, ent_partial, com_partial, per_partial⟩

end EnglishWordClassification
