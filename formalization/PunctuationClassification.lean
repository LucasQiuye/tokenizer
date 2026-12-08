/-
  中文标点派生标签的形式化。

  证明目标：
  1. `punctuation.cjk` 只使用固定的 41 个 CJK/全角标点码位；
  2. 该集合全部大于 ASCII 范围，因此不会与 `ascii.*` 混淆；
  3. 组合标点 token（如 `……`、`——`）由集合内字符拼接而成；
  4. 含任意非集合字符的 token（如 ASCII `.`、字母）不满足该谓词。
-/
import Std

namespace PunctuationClassification

/-- 与数据库 `punctuation.cjk` 规则一致的 CJK/全角标点码位。 -/
def cjkPunctCodePoints : List Nat := [
  183,    -- ·
  8212,   -- —
  8216,   -- ‘
  8217,   -- ’
  8220,   -- “
  8221,   -- ”
  8230,   -- …
  12289,  -- 、
  12290,  -- 。
  12296,  -- 〈
  12297,  -- 〉
  12298,  -- 《
  12299,  -- 》
  12300,  -- 「
  12301,  -- 」
  12302,  -- 『
  12303,  -- 』
  12304,  -- 【
  12305,  -- 】
  12308,  -- 〔
  12309,  -- 〕
  65281,  -- ！
  65285,  -- ％
  65286,  -- ＆
  65288,  -- （
  65289,  -- ）
  65290,  -- ＊
  65292,  -- ，
  65293,  -- －
  65295,  -- ／
  65306,  -- ：
  65307,  -- ；
  65311,  -- ？
  65312,  -- ＠
  65339,  -- ［
  65341,  -- ］
  65343,  -- ＿
  65377,  -- ｡
  65378,  -- ｢
  65379,  -- ｣
  65380   -- ､
]

def isCjkPunct (n : Nat) : Bool := cjkPunctCodePoints.contains n

/-- 整个 token 的每个字符都属于 CJK/全角标点集合。 -/
def isCjkPunctToken (cs : List Char) : Bool :=
  cs.all (fun c => isCjkPunct c.toNat)

theorem cjkPunctCodePoints_length : cjkPunctCodePoints.length = 41 := rfl

theorem cjkPunct_ascii_free :
    cjkPunctCodePoints.all (fun n => 127 < n) = true := by
  decide

theorem cjkPunct_char_gt_127 {n : Nat} (h : isCjkPunct n = true) : 127 < n := by
  have hmem : n ∈ cjkPunctCodePoints := by
    simpa [isCjkPunct] using h
  simpa using (List.all_eq_true.mp cjkPunct_ascii_free) n hmem

theorem cjkPunctToken_char_gt_127 {cs : List Char} {c : Char}
    (hc : c ∈ cs) (h : isCjkPunctToken cs = true) : 127 < c.toNat := by
  exact cjkPunct_char_gt_127 ((List.all_eq_true.mp h) c hc)

theorem cjkPunctToken_append (a b : List Char) :
    isCjkPunctToken (a ++ b) =
      (isCjkPunctToken a && isCjkPunctToken b) := by
  simp [isCjkPunctToken, List.all_append]

theorem period_is_cjkPunct : isCjkPunctToken ['。'] = true := by decide
theorem comma_is_cjkPunct : isCjkPunctToken ['，'] = true := by decide
theorem ellipsis_is_cjkPunct : isCjkPunctToken ['…', '…'] = true := by decide
theorem dash_pair_is_cjkPunct : isCjkPunctToken ['—', '—'] = true := by decide
theorem ascii_period_is_not : isCjkPunctToken ['.'] = false := by decide
theorem ascii_letters_are_not : isCjkPunctToken ['a', 'b'] = false := by decide
theorem mixed_is_not : isCjkPunctToken ['。', 'a'] = false := by decide

theorem cjk_punctuation_characterization :
    cjkPunctCodePoints.length = 41 ∧
    (∀ n, isCjkPunct n = true → 127 < n) ∧
    isCjkPunctToken ['。'] = true ∧
    isCjkPunctToken ['…', '…'] = true ∧
    isCjkPunctToken ['.'] = false ∧
    isCjkPunctToken ['。', 'a'] = false :=
  ⟨cjkPunctCodePoints_length, fun _ => cjkPunct_char_gt_127,
   period_is_cjkPunct, ellipsis_is_cjkPunct,
   ascii_period_is_not, mixed_is_not⟩

end PunctuationClassification
