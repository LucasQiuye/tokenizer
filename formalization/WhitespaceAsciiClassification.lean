/-
  空白变体与 ASCII 表标签的形式化。

  证明目标：
  1. ASCII 0..127 的六类原子划分覆盖全部码位；
  2. 每个码位的分类结果落在对应区间；
  3. 派生类（letter、alphanumeric、whitespace、printable、hex）与原子类一致；
  4. token 的 ASCII 标签只来自单个字符；多字符 token 没有 ASCII 类；
  5. 前导/尾随空白变体关系不自反、长度严格递减、无环；
  6. 前导/尾随空白标签 sound：有标签的 token 确实有对应边界空白；
  7. 空白变体标签不在 `form` 互斥组内。
-/
import Std

namespace WhitespaceAsciiClassification

/-! ## ASCII 原子分类 -/

inductive AsciiClass where
  | control | space | punctuation | digit | uppercase | lowercase
  deriving DecidableEq, Repr

def inRange (n lo hi : Nat) : Bool := decide (lo ≤ n ∧ n ≤ hi)

def asciiClass (n : Nat) : Option AsciiClass :=
  if n < 0x20 ∨ n = 0x7F then some .control
  else if n = 0x20 then some .space
  else if inRange n 0x21 0x2F ∨ inRange n 0x3A 0x40 ∨
          inRange n 0x5B 0x60 ∨ inRange n 0x7B 0x7E then some .punctuation
  else if inRange n 0x30 0x39 then some .digit
  else if inRange n 0x41 0x5A then some .uppercase
  else if inRange n 0x61 0x7A then some .lowercase
  else none

def classOk (n : Nat) : AsciiClass → Bool
  | .control => n < 0x20 || n = 0x7F
  | .space => n = 0x20
  | .punctuation =>
      inRange n 0x21 0x2F || inRange n 0x3A 0x40 ||
      inRange n 0x5B 0x60 || inRange n 0x7B 0x7E
  | .digit => inRange n 0x30 0x39
  | .uppercase => inRange n 0x41 0x5A
  | .lowercase => inRange n 0x61 0x7A

def allAscii : List Nat := List.range 128

theorem asciiClass_total_list :
    allAscii.all (fun n => (asciiClass n).isSome) = true := by
  decide

theorem asciiClass_total (n : Nat) (h : n < 128) :
    (asciiClass n).isSome := by
  have hmem : n ∈ allAscii := by
    simpa [allAscii] using (List.mem_range.mpr h)
  exact (List.all_eq_true.mp asciiClass_total_list) n hmem

theorem asciiClass_correct_list :
    allAscii.all (fun n => match asciiClass n with
      | some c => classOk n c
      | none => false) = true := by
  decide

theorem asciiClass_correct (n : Nat) (h : n < 128) :
    ∃ c, asciiClass n = some c ∧ classOk n c = true := by
  have hmem : n ∈ allAscii := by
    simpa [allAscii] using (List.mem_range.mpr h)
  have hall := (List.all_eq_true.mp asciiClass_correct_list) n hmem
  cases hc : asciiClass n with
  | none => simp [hc] at hall
  | some c => exact ⟨c, rfl, by simpa [hc] using hall⟩

/-! ## 派生 ASCII 类 -/

def isControl (n : Nat) : Bool := asciiClass n = some .control
def isSpace (n : Nat) : Bool := asciiClass n = some .space
def isPunctuation (n : Nat) : Bool := asciiClass n = some .punctuation
def isDigit (n : Nat) : Bool := asciiClass n = some .digit
def isUppercase (n : Nat) : Bool := asciiClass n = some .uppercase
def isLowercase (n : Nat) : Bool := asciiClass n = some .lowercase

def isLetter (n : Nat) : Bool := isUppercase n || isLowercase n
def isAlphanumeric (n : Nat) : Bool := isLetter n || isDigit n
def isAsciiWhitespace (n : Nat) : Bool :=
  n = 9 || n = 10 || n = 11 || n = 12 || n = 13 || n = 32
def isPrintable (n : Nat) : Bool := inRange n 0x20 0x7E
def isHexDigit (n : Nat) : Bool :=
  isDigit n || inRange n 0x41 0x46 || inRange n 0x61 0x66

theorem asciiWhitespace_iff (n : Nat) :
    isAsciiWhitespace n = true ↔
      n = 9 ∨ n = 10 ∨ n = 11 ∨ n = 12 ∨ n = 13 ∨ n = 32 := by
  simp [isAsciiWhitespace, or_assoc]

theorem printable_iff (n : Nat) :
    isPrintable n = true ↔ 0x20 ≤ n ∧ n ≤ 0x7E := by
  simp [isPrintable, inRange]

theorem hexDigit_iff (n : Nat) :
    isHexDigit n = true ↔
      isDigit n = true ∨ (0x41 ≤ n ∧ n ≤ 0x46) ∨ (0x61 ≤ n ∧ n ≤ 0x66) := by
  simp [isHexDigit, inRange, Bool.or_eq_true, or_assoc]

theorem printable_not_control_list :
    allAscii.all (fun n => isPrintable n = !isControl n) = true := by
  decide

theorem printable_not_control (n : Nat) (h : n < 128) :
    isPrintable n = !isControl n := by
  have hmem : n ∈ allAscii := by
    simpa [allAscii] using (List.mem_range.mpr h)
  have h := (List.all_eq_true.mp printable_not_control_list) n hmem
  simpa using h

theorem letter_iff (n : Nat) :
    isLetter n = true ↔ isUppercase n = true ∨ isLowercase n = true := by
  simp [isLetter, Bool.or_eq_true]

theorem alphanumeric_iff (n : Nat) :
    isAlphanumeric n = true ↔ isLetter n = true ∨ isDigit n = true := by
  simp [isAlphanumeric, Bool.or_eq_true]

theorem asciiWhitespace_class_list :
    allAscii.all (fun n => isAsciiWhitespace n =
      ((isControl n && decide (9 ≤ n ∧ n ≤ 13)) || isSpace n)) = true := by
  decide

theorem asciiWhitespace_class (n : Nat) (h : n < 128) :
    isAsciiWhitespace n =
      ((isControl n && decide (9 ≤ n ∧ n ≤ 13)) || isSpace n) := by
  have hmem : n ∈ allAscii := by
    simpa [allAscii] using (List.mem_range.mpr h)
  have hall := (List.all_eq_true.mp asciiWhitespace_class_list) n hmem
  simpa using hall

/-! ## Token 的 ASCII 标签（仅单字符） -/

structure AsciiToken where
  text : String
  deriving DecidableEq, Repr

def charClass (c : Char) : Option AsciiClass := asciiClass c.toNat

/-- 单字符 token 返回其 ASCII 类别；多字符 token 返回 none。 -/
def tokenClass? (t : AsciiToken) : Option AsciiClass :=
  match t.text.toList with
  | [ch] => charClass ch
  | _ => none

def tokenClasses (t : AsciiToken) : List AsciiClass :=
  match tokenClass? t with
  | some c => [c]
  | none => []

theorem tokenClasses_single {t : AsciiToken} {ch : Char} {c : AsciiClass}
    (h : t.text.toList = [ch]) (hc : asciiClass ch.toNat = some c) :
    tokenClasses t = [c] := by
  simp [tokenClasses, tokenClass?, h, charClass, hc]

/-- 单字符 token 是否满足某个 ASCII 谓词。 -/
def tokenHas (t : AsciiToken) (p : Nat → Bool) : Bool :=
  match t.text.toList with
  | [ch] => p ch.toNat
  | _ => false

theorem tokenHas_iff {t : AsciiToken} {p : Nat → Bool} :
    tokenHas t p = true ↔ ∃ ch, t.text.toList = [ch] ∧ p ch.toNat = true := by
  unfold tokenHas
  split <;> simp_all

def tokenHasWhitespace (t : AsciiToken) : Bool := tokenHas t isAsciiWhitespace
def tokenHasPrintable (t : AsciiToken) : Bool := tokenHas t isPrintable
def tokenHasLetter (t : AsciiToken) : Bool := tokenHas t isLetter
def tokenHasAlphanumeric (t : AsciiToken) : Bool := tokenHas t isAlphanumeric
def tokenHasHexDigit (t : AsciiToken) : Bool := tokenHas t isHexDigit

theorem tokenHasWhitespace_iff {t : AsciiToken} :
    tokenHasWhitespace t = true ↔
      ∃ ch, t.text.toList = [ch] ∧ isAsciiWhitespace ch.toNat = true :=
  tokenHas_iff

theorem tokenHasPrintable_iff {t : AsciiToken} :
    tokenHasPrintable t = true ↔
      ∃ ch, t.text.toList = [ch] ∧ isPrintable ch.toNat = true :=
  tokenHas_iff

theorem tokenHasLetter_iff {t : AsciiToken} :
    tokenHasLetter t = true ↔
      ∃ ch, t.text.toList = [ch] ∧ isLetter ch.toNat = true :=
  tokenHas_iff

theorem tokenHasAlphanumeric_iff {t : AsciiToken} :
    tokenHasAlphanumeric t = true ↔
      ∃ ch, t.text.toList = [ch] ∧ isAlphanumeric ch.toNat = true :=
  tokenHas_iff

theorem tokenHasHexDigit_iff {t : AsciiToken} :
    tokenHasHexDigit t = true ↔
      ∃ ch, t.text.toList = [ch] ∧ isHexDigit ch.toNat = true :=
  tokenHas_iff

/-! ## 前导/尾随空白 -/

def stripLeading : List Char → List Char
  | [] => []
  | c :: rest => if c.isWhitespace then stripLeading rest else c :: rest

theorem stripLeading_idempotent (cs : List Char) :
    stripLeading (stripLeading cs) = stripLeading cs := by
  induction cs with
  | nil => rfl
  | cons c rest ih =>
      by_cases h : c.isWhitespace
      · simp [stripLeading, h, ih]
      · simp [stripLeading, h]

theorem stripLeading_length_le (cs : List Char) :
    (stripLeading cs).length ≤ cs.length := by
  induction cs with
  | nil => simp [stripLeading]
  | cons c rest ih =>
      by_cases h : c.isWhitespace
      · simp [stripLeading, h]
        omega
      · simp [stripLeading, h]

theorem stripLeading_eq_of_length_eq (cs : List Char)
    (h : (stripLeading cs).length = cs.length) :
    stripLeading cs = cs := by
  induction cs with
  | nil => rfl
  | cons c rest ih =>
      by_cases hw : c.isWhitespace
      · simp [stripLeading, hw] at h
        have hle := stripLeading_length_le rest
        omega
      · simp [stripLeading, hw]

theorem stripLeading_length_lt_of_ne {cs c : List Char}
    (h : stripLeading cs = c) (hne : c ≠ cs) :
    c.length < cs.length := by
  have hle : c.length ≤ cs.length := by
    rw [← h]
    exact stripLeading_length_le cs
  by_cases hlt : c.length < cs.length
  · exact hlt
  · have heq : c.length = cs.length := by omega
    have hsame : stripLeading cs = cs := stripLeading_eq_of_length_eq cs (by
      rw [h]
      exact heq)
    rw [hsame] at h
    exact absurd h.symm hne

def stripTrailing (cs : List Char) : List Char :=
  (stripLeading cs.reverse).reverse

theorem stripTrailing_idempotent (cs : List Char) :
    stripTrailing (stripTrailing cs) = stripTrailing cs := by
  simp [stripTrailing, List.reverse_reverse, stripLeading_idempotent]

theorem stripTrailing_length_le (cs : List Char) :
    (stripTrailing cs).length ≤ cs.length := by
  have h := stripLeading_length_le cs.reverse
  simpa [stripTrailing, List.length_reverse] using h

theorem stripTrailing_length_lt_of_ne {cs c : List Char}
    (h : stripTrailing cs = c) (hne : c ≠ cs) :
    c.length < cs.length := by
  have hrev : stripLeading cs.reverse = c.reverse := by
    have := congrArg List.reverse h
    simpa [stripTrailing, List.reverse_reverse] using this
  have hne_rev : c.reverse ≠ cs.reverse := by
    intro heq
    exact hne (List.reverse_inj.mp heq)
  have hlt := stripLeading_length_lt_of_ne hrev hne_rev
  simpa [List.length_reverse] using hlt

/-! ## 变体关系与标签 -/

structure Token where
  tokenId : Int
  text : List Char
  deriving DecidableEq, Repr

def LeadingVariant (v c : Token) : Prop :=
  v.text ≠ c.text ∧ stripLeading v.text = c.text ∧ c.text ≠ []

def TrailingVariant (v c : Token) : Prop :=
  v.text ≠ c.text ∧ stripTrailing v.text = c.text ∧ c.text ≠ []

def HasLeadingSpace (t : Token) : Prop :=
  ∃ c rest, t.text = c :: rest ∧ c.isWhitespace

def HasTrailingSpace (t : Token) : Prop :=
  ∃ init c, t.text = init ++ [c] ∧ c.isWhitespace

def CleanBoundary (t : Token) : Prop :=
  ¬ HasLeadingSpace t ∧ ¬ HasTrailingSpace t

theorem leading_variant_has_space {v c : Token} (h : LeadingVariant v c) :
    HasLeadingSpace v := by
  rcases h with ⟨hne, hstrip, hnonempty⟩
  cases hv : v.text with
  | nil =>
      rw [hv] at hstrip
      exact False.elim (hnonempty hstrip.symm)
  | cons ch rest =>
      rw [hv] at hstrip
      by_cases hw : ch.isWhitespace
      · exact ⟨ch, rest, hv, hw⟩
      · simp [stripLeading, hw] at hstrip
        exact False.elim (hne (by rw [hv]; exact hstrip))

theorem trailing_variant_has_space {v c : Token} (h : TrailingVariant v c) :
    HasTrailingSpace v := by
  rcases h with ⟨hne, hstrip, hnonempty⟩
  let vr : Token := ⟨v.tokenId, v.text.reverse⟩
  let cr : Token := ⟨c.tokenId, c.text.reverse⟩
  have hrev : LeadingVariant vr cr := by
    refine ⟨?_, ?_, ?_⟩
    · intro heq
      apply hne
      have := congrArg List.reverse heq
      simpa [vr, cr] using this
    · have := congrArg List.reverse hstrip
      simpa [vr, cr, stripTrailing, List.reverse_reverse] using this
    · simpa [cr] using hnonempty
  obtain ⟨ch, rest, htext, hw⟩ := leading_variant_has_space hrev
  refine ⟨rest.reverse, ch, ?_, hw⟩
  have := congrArg List.reverse htext
  simpa [vr, List.reverse_reverse, List.reverse_cons] using this

theorem leading_irreflexive (v : Token) : ¬ LeadingVariant v v := by
  simp [LeadingVariant]

theorem leading_length_lt {v c : Token} (h : LeadingVariant v c) :
    c.text.length < v.text.length := by
  rcases h with ⟨hne, hstrip, _⟩
  exact stripLeading_length_lt_of_ne hstrip hne.symm

theorem no_leading_cycle {v c : Token} (h : LeadingVariant v c) :
    ¬ LeadingVariant c v := by
  intro hback
  have h1 := leading_length_lt h
  have h2 := leading_length_lt hback
  omega

theorem leading_canonical_stable {v c : Token} (h : LeadingVariant v c) :
    stripLeading c.text = c.text := by
  rcases h with ⟨_, hstrip, _⟩
  rw [← hstrip, stripLeading_idempotent]

theorem leading_has_whitespace {v c : Token} (h : LeadingVariant v c) :
    stripLeading v.text ≠ v.text := by
  rcases h with ⟨hne, hstrip, _⟩
  intro hsame
  exact hne (by rw [← hstrip, hsame])

theorem trailing_irreflexive (v : Token) : ¬ TrailingVariant v v := by
  simp [TrailingVariant]

theorem trailing_length_lt {v c : Token} (h : TrailingVariant v c) :
    c.text.length < v.text.length := by
  rcases h with ⟨hne, hstrip, _⟩
  exact stripTrailing_length_lt_of_ne hstrip hne.symm

theorem no_trailing_cycle {v c : Token} (h : TrailingVariant v c) :
    ¬ TrailingVariant c v := by
  intro hback
  have h1 := trailing_length_lt h
  have h2 := trailing_length_lt hback
  omega

theorem trailing_canonical_stable {v c : Token} (h : TrailingVariant v c) :
    stripTrailing c.text = c.text := by
  rcases h with ⟨_, hstrip, _⟩
  rw [← hstrip, stripTrailing_idempotent]

def LeadingTag (tokens : List Token) (v : Token) : Prop :=
  ∃ c, c ∈ tokens ∧ LeadingVariant v c

def TrailingTag (tokens : List Token) (v : Token) : Prop :=
  ∃ c, c ∈ tokens ∧ TrailingVariant v c

theorem leadingTag_sound {tokens : List Token} {v : Token}
    (h : LeadingTag tokens v) :
    stripLeading v.text ≠ v.text := by
  obtain ⟨c, _, hv⟩ := h
  exact leading_has_whitespace hv

theorem trailingTag_sound {tokens : List Token} {v : Token}
    (h : TrailingTag tokens v) :
    stripTrailing v.text ≠ v.text := by
  obtain ⟨c, _, hv⟩ := h
  rcases hv with ⟨hne, hstrip, _⟩
  intro hsame
  exact hne (by rw [← hstrip, hsame])

/-! ## 与 form 互斥组的关系 -/

inductive FormTag where
  | complete | compound | fragment | leadingSpace | trailingSpace
  deriving DecidableEq, Repr

def formExclusionGroup : FormTag → Option String
  | .complete | .compound | .fragment => some "form"
  | .leadingSpace | .trailingSpace => none

theorem leadingSpace_not_in_form_group :
    formExclusionGroup .leadingSpace = none := rfl

theorem trailingSpace_not_in_form_group :
    formExclusionGroup .trailingSpace = none := rfl

/-! ## 示例 -/

def tokenA : Token := ⟨0, ['a']⟩
def tokenSpaceA : Token := ⟨1, [' ', 'a']⟩
def tokenTabIn : Token := ⟨2, ['\t', 'i', 'n']⟩
def tokenIn : Token := ⟨3, ['i', 'n']⟩

theorem spaceA_is_leading_variant : LeadingVariant tokenSpaceA tokenA := by
  have h : (' ' : Char).isWhitespace = true := by decide
  have ha : ('a' : Char).isWhitespace = false := by decide
  simp [LeadingVariant, stripLeading, tokenSpaceA, tokenA, h, ha]

theorem tabIn_is_leading_variant : LeadingVariant tokenTabIn tokenIn := by
  have h : ('\t' : Char).isWhitespace = true := by decide
  have hi : ('i' : Char).isWhitespace = false := by decide
  have hn : ('n' : Char).isWhitespace = false := by decide
  simp [LeadingVariant, stripLeading, tokenTabIn, tokenIn, h, hi]

def asciiSpaceA : AsciiToken := ⟨" a"⟩
def asciiHello : AsciiToken := ⟨"Hello"⟩
def asciiA : AsciiToken := ⟨"A"⟩
def asciiSpace : AsciiToken := ⟨" "⟩

theorem asciiA_class : tokenClasses asciiA = [.uppercase] := by
  decide

theorem asciiSpace_class : tokenClasses asciiSpace = [.space] := by
  decide

theorem asciiSpaceA_no_classes : tokenClasses asciiSpaceA = [] := by
  decide

theorem asciiHello_no_classes : tokenClasses asciiHello = [] := by
  decide

theorem asciiHello_no_whitespace : tokenHasWhitespace asciiHello = false := by
  decide

theorem asciiA_letter : tokenHasLetter asciiA = true := by
  decide

theorem asciiA_printable : tokenHasPrintable asciiA = true := by
  decide

/-! ## 汇总 -/

theorem whitespace_ascii_characterization :
    (∀ n, n < 128 → (asciiClass n).isSome) ∧
    (∀ n, n < 128 → ∃ c, asciiClass n = some c ∧ classOk n c = true) ∧
    (∀ v, ¬ LeadingVariant v v) ∧
    (∀ v, ¬ TrailingVariant v v) ∧
    (∀ {v c}, LeadingVariant v c → c.text.length < v.text.length) ∧
    (∀ {v c}, TrailingVariant v c → c.text.length < v.text.length) ∧
    formExclusionGroup .leadingSpace = none ∧
    formExclusionGroup .trailingSpace = none :=
  ⟨asciiClass_total, asciiClass_correct, leading_irreflexive, trailing_irreflexive,
   @leading_length_lt, @trailing_length_lt,
   leadingSpace_not_in_form_group, trailingSpace_not_in_form_group⟩

end WhitespaceAsciiClassification
