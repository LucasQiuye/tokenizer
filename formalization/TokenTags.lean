/-
  分类打标结构的 Lean 4 形式化。

  对应优化方案中的硬约束：
  1. 每个 token 恰好一个基础类别；
  2. 词形标签互斥（完整词 / 复合词 / 词片段）；
  3. 语言标签必须与文字系统相容；
  4. 长度子标签必须能追溯到父语言或中文变体；
  5. 词性必须伴随语言标签；
  6. 非派生标签必须有带 source/locator 的证据；
  7. 父标签与子标签同维度，且父图无环。
-/
import Std

namespace TokenTags

/-! ## 基本枚举 -/

inductive Dimension where
  | base | script | language | pos | form | entity | formation
  | domain | programming | format | punctuation | lexical
  deriving DecidableEq, Repr

inductive EvidenceClass where
  | derived | lexical | contextual
  deriving DecidableEq, Repr

inductive Script where
  | latin | han | hiragana | katakana | hangul | greek | common | other
  deriving DecidableEq, Repr

inductive Lang where
  | en | zh | ja | ko
  deriving DecidableEq, Repr

inductive ZhVariant where
  | hans | hant | shared | undetermined
  deriving DecidableEq, Repr

inductive Form where
  | complete | compound | fragment
  deriving DecidableEq, Repr

inductive Pos where
  | noun | verb | adjective | adverb | pronoun | particle | interjection
  deriving DecidableEq, Repr

inductive Base where
  | byteFragment | combiningMark | hanIdeograph | letter | mixed | number
  | other | punctuation | symbol | whitespace | specialNamed | specialReserved
  deriving DecidableEq, Repr

inductive Entity where
  | organization | education | university | person | place | other
  deriving DecidableEq, Repr

inductive PL where
  | c | cpp | rust | typescript
  deriving DecidableEq, Repr

/-! ## 标签与元数据 -/

inductive Tag where
  | base (b : Base)
  | script (s : Script)
  | languageRoot
  | lang (l : Lang)
  | zhVariant (v : ZhVariant)
  | englishWord
  | langLength (l : Lang) (n : Nat)
  | pos (p : Pos)
  | form (f : Form)
  | entityRoot
  | entity (e : Entity)
  | formationCompound
  | formationCompoundNoun
  | domainPolitics
  | programming (l : PL)
  | formatJson
  | punctuationCjk
  | lexicalHomograph
  | lexicalMultiPos
  deriving DecidableEq, Repr

def Tag.dimension : Tag → Dimension
  | .base _ => .base
  | .script _ => .script
  | .languageRoot | .lang _ | .zhVariant _ | .englishWord | .langLength _ _ => .language
  | .pos _ => .pos
  | .form _ => .form
  | .entityRoot | .entity _ => .entity
  | .formationCompound | .formationCompoundNoun => .formation
  | .domainPolitics => .domain
  | .programming _ => .programming
  | .formatJson => .format
  | .punctuationCjk => .punctuation
  | .lexicalHomograph | .lexicalMultiPos => .lexical

def Tag.evidenceClass : Tag → EvidenceClass
  | .base _ | .script _ | .punctuationCjk => .derived
  | .programming _ | .formatJson => .contextual
  | _ => .lexical

/-- 分组标签不可直接赋值。 -/
def Tag.assignable : Tag → Bool
  | .languageRoot | .entityRoot => false
  | .lang .zh => false
  | _ => true

/-- 结构化父标签，用于维度与无环性证明。 -/
def Tag.parent : Tag → Option Tag
  | .lang _ => some .languageRoot
  | .zhVariant _ => some (.lang .zh)
  | .englishWord => some (.lang .en)
  | .langLength l _ => some (.lang l)
  | .entity .organization | .entity .person | .entity .place | .entity .other =>
      some .entityRoot
  | .entity .education => some (.entity .organization)
  | .entity .university => some (.entity .education)
  | .formationCompoundNoun => some .formationCompound
  | _ => none

/-- 语义上必须存在的祖先；空列表表示无要求。 -/
def Tag.requiredAncestors : Tag → List Tag
  | .englishWord => [.lang .en]
  | .langLength .en _ => [.lang .en]
  | .langLength .ja _ => [.lang .ja]
  | .langLength .ko _ => [.lang .ko]
  | .langLength .zh _ =>
      [.zhVariant .hans, .zhVariant .hant, .zhVariant .shared, .zhVariant .undetermined]
  | .formationCompoundNoun => [.formationCompound]
  | _ => []

/-- 父图高度，用于证明无环。 -/
def Tag.height : Tag → Nat
  | .languageRoot | .entityRoot | .formationCompound => 0
  | .lang _ | .entity .organization | .entity .person | .entity .place | .entity .other
  | .formationCompoundNoun => 1
  | .zhVariant _ | .englishWord | .langLength _ _ | .entity .education => 2
  | .entity .university => 3
  | _ => 0

/-- CC-CEDICT 简繁证据到唯一中文变体的保守解析。

    - 只出现简体形式：`hans`；
    - 只出现繁体形式：`hant`；
    - 简体与繁体形式同时出现：`undetermined`；
    - 只出现简繁共用形式：`shared`；
    - 没有任何变体证据：`undetermined`。

    该规则保持 `zh_variant` 组互斥：每个 token 只产生一个变体标签。 -/
def resolveZhVariant : Bool → Bool → Bool → ZhVariant
  | true, false, _ => .hans
  | false, true, _ => .hant
  | true, true, _ => .undetermined
  | false, false, true => .shared
  | false, false, false => .undetermined

theorem resolveZhVariant_mem (hans hant shared : Bool) :
    resolveZhVariant hans hant shared ∈
      [.hans, .hant, .shared, .undetermined] := by
  cases hans <;> cases hant <;> cases shared <;>
    simp [resolveZhVariant]

theorem resolveZhVariant_hans_sound :
    ∀ hans hant shared, resolveZhVariant hans hant shared = .hans → hans = true := by
  decide

theorem resolveZhVariant_hant_sound :
    ∀ hans hant shared, resolveZhVariant hans hant shared = .hant → hant = true := by
  decide

theorem resolveZhVariant_shared_sound :
    ∀ hans hant shared, resolveZhVariant hans hant shared = .shared →
      shared = true ∧ hans = false ∧ hant = false := by
  decide

theorem punctuationCjk_derived :
    Tag.evidenceClass .punctuationCjk = .derived := rfl

/-! ## 结构性质：父图同维度、无自环 -/

theorem parent_dim_same (tag p : Tag) (h : Tag.parent tag = some p) :
    Tag.dimension p = Tag.dimension tag := by
  cases tag with
  | base b => simp [Tag.parent] at h
  | script s => simp [Tag.parent] at h
  | languageRoot => simp [Tag.parent] at h
  | lang l => simp [Tag.parent] at h; subst p; rfl
  | zhVariant v => simp [Tag.parent] at h; subst p; rfl
  | englishWord => simp [Tag.parent] at h; subst p; rfl
  | langLength l n => simp [Tag.parent] at h; subst p; rfl
  | pos p => simp [Tag.parent] at h
  | form f => simp [Tag.parent] at h
  | entityRoot => simp [Tag.parent] at h
  | entity e => cases e <;> simp [Tag.parent] at h <;> subst p <;> rfl
  | formationCompound => simp [Tag.parent] at h
  | formationCompoundNoun => simp [Tag.parent] at h; subst p; rfl
  | domainPolitics => simp [Tag.parent] at h
  | programming l => simp [Tag.parent] at h
  | formatJson => simp [Tag.parent] at h
  | punctuationCjk => simp [Tag.parent] at h
  | lexicalHomograph => simp [Tag.parent] at h
  | lexicalMultiPos => simp [Tag.parent] at h

theorem parent_height_lt (tag p : Tag) (h : Tag.parent tag = some p) :
    Tag.height p < Tag.height tag := by
  cases tag with
  | base b => simp [Tag.parent] at h
  | script s => simp [Tag.parent] at h
  | languageRoot => simp [Tag.parent] at h
  | lang l => simp [Tag.parent] at h; subst p; simp [Tag.height]
  | zhVariant v => simp [Tag.parent] at h; subst p; simp [Tag.height]
  | englishWord => simp [Tag.parent] at h; subst p; simp [Tag.height]
  | langLength l n => simp [Tag.parent] at h; subst p; simp [Tag.height]
  | pos p => simp [Tag.parent] at h
  | form f => simp [Tag.parent] at h
  | entityRoot => simp [Tag.parent] at h
  | entity e => cases e <;> simp [Tag.parent] at h <;> subst p <;> simp [Tag.height]
  | formationCompound => simp [Tag.parent] at h
  | formationCompoundNoun => simp [Tag.parent] at h; subst p; simp [Tag.height]
  | domainPolitics => simp [Tag.parent] at h
  | programming l => simp [Tag.parent] at h
  | formatJson => simp [Tag.parent] at h
  | punctuationCjk => simp [Tag.parent] at h
  | lexicalHomograph => simp [Tag.parent] at h
  | lexicalMultiPos => simp [Tag.parent] at h

theorem no_self_parent (tag : Tag) : Tag.parent tag ≠ some tag := by
  intro h
  have := parent_height_lt tag tag h
  exact Nat.lt_irrefl _ this

/-! ## 语言与文字系统 -/

def langScripts : Lang → List Script
  | .en => [.latin]
  | .zh => [.han]
  | .ja => [.hiragana, .katakana, .han]
  | .ko => [.hangul]

/-- 语言标签要求 token 至少含一个该语言允许的文字系统字符。 -/
def scriptsCompatible (ss : List Script) (l : Lang) : Prop :=
  ∃ s, s ∈ ss ∧ s ∈ langScripts l

/-! ## 标注实例与证据 -/

structure Token where
  id : Nat
  scripts : List Script
  special : Bool := false
  deriving DecidableEq, Repr

structure Evidence where
  source : Option String
  locator : Option String
  method : String
  deriving DecidableEq, Repr

/-- 一个满足全部结构约束的打标结果。 -/
structure Tagging where
  tokens : List Token
  tags : Token → List Tag
  evidence : Token → Tag → List Evidence
  base_exists : ∀ t, t ∈ tokens → ∃ b, Tag.base b ∈ tags t
  base_unique : ∀ t, t ∈ tokens → ∀ b c,
    Tag.base b ∈ tags t → Tag.base c ∈ tags t → b = c
  form_unique : ∀ t, t ∈ tokens → ∀ f g,
    Tag.form f ∈ tags t → Tag.form g ∈ tags t → f = g
  zh_variant_unique : ∀ t, t ∈ tokens → ∀ v w,
    Tag.zhVariant v ∈ tags t → Tag.zhVariant w ∈ tags t → v = w
  assignable_only : ∀ t tag, t ∈ tokens → tag ∈ tags t → Tag.assignable tag = true
  lang_script : ∀ t l, t ∈ tokens → Tag.lang l ∈ tags t → scriptsCompatible t.scripts l
  ancestor_required : ∀ t tag, t ∈ tokens → tag ∈ tags t →
    Tag.requiredAncestors tag ≠ [] →
    ∃ p, p ∈ Tag.requiredAncestors tag ∧ p ∈ tags t
  pos_lang : ∀ t p, t ∈ tokens → Tag.pos p ∈ tags t →
    ∃ l, Tag.lang l ∈ tags t
  evidence_complete : ∀ t tag, t ∈ tokens → tag ∈ tags t →
    Tag.evidenceClass tag ≠ .derived →
    (evidence t tag).length > 0 ∧
      ∀ e ∈ evidence t tag, e.source.isSome ∧ e.locator.isSome

/-! ## 由结构导出的结论 -/

/-- 基础类别覆盖每个 token，且唯一。 -/
theorem base_exactly_one (T : Tagging) (t : Token) (ht : t ∈ T.tokens) :
    ∃ b : Base, Tag.base b ∈ T.tags t ∧
      ∀ c : Base, Tag.base c ∈ T.tags t → c = b := by
  obtain ⟨b, hb⟩ := T.base_exists t ht
  exact ⟨b, hb, fun c hc => T.base_unique t ht c b hc hb⟩

/-- 一个 token 不可能同时是完整词和词片段。 -/
theorem complete_and_fragment_impossible (T : Tagging) (t : Token)
    (ht : t ∈ T.tokens)
    (h1 : Tag.form .complete ∈ T.tags t)
    (h2 : Tag.form .fragment ∈ T.tags t) : False := by
  have h := T.form_unique t ht .complete .fragment h1 h2
  exact absurd h (by decide)

/-- 同一 token 不可能有两个不同的中文变体标签。 -/
theorem zh_variant_exclusive (T : Tagging) (t : Token) (ht : t ∈ T.tokens)
    (v w : ZhVariant) (hvw : v ≠ w)
    (hv : Tag.zhVariant v ∈ T.tags t)
    (hw : Tag.zhVariant w ∈ T.tags t) : False := by
  exact hvw (T.zh_variant_unique t ht v w hv hw)

/-- 只含希腊字母的 token 不会被标为日文。 -/
theorem greek_is_not_japanese (T : Tagging) (t : Token) (ht : t ∈ T.tokens)
    (hscript : t.scripts = [.greek]) :
    Tag.lang .ja ∉ T.tags t := by
  intro h
  have hc := T.lang_script t .ja ht h
  simp [scriptsCompatible, langScripts, hscript] at hc

/-- 只含汉字的 token 不会被标为韩文。 -/
theorem han_is_not_korean (T : Tagging) (t : Token) (ht : t ∈ T.tokens)
    (hscript : t.scripts = [.han]) :
    Tag.lang .ko ∉ T.tags t := by
  intro h
  have hc := T.lang_script t .ko ht h
  simp [scriptsCompatible, langScripts, hscript] at hc

/-- 韩文长度标签必然带 `language.ko` 父标签。 -/
theorem korean_length_has_language (T : Tagging) (t : Token) (n : Nat)
    (ht : t ∈ T.tokens) (h : Tag.langLength .ko n ∈ T.tags t) :
    Tag.lang .ko ∈ T.tags t := by
  have hne : Tag.requiredAncestors (Tag.langLength .ko n) ≠ [] := by
    simp [Tag.requiredAncestors]
  obtain ⟨p, hp, hpt⟩ := T.ancestor_required t (Tag.langLength .ko n) ht h hne
  simp only [Tag.requiredAncestors, List.mem_singleton] at hp
  subst p
  exact hpt

/-- 日文长度标签必然带 `language.ja` 父标签。 -/
theorem japanese_length_has_language (T : Tagging) (t : Token) (n : Nat)
    (ht : t ∈ T.tokens) (h : Tag.langLength .ja n ∈ T.tags t) :
    Tag.lang .ja ∈ T.tags t := by
  have hne : Tag.requiredAncestors (Tag.langLength .ja n) ≠ [] := by
    simp [Tag.requiredAncestors]
  obtain ⟨p, hp, hpt⟩ := T.ancestor_required t (Tag.langLength .ja n) ht h hne
  simp only [Tag.requiredAncestors, List.mem_singleton] at hp
  subst p
  exact hpt

/-- 中文长度标签必然带一个中文变体标签。 -/
theorem chinese_length_has_variant (T : Tagging) (t : Token) (n : Nat)
    (ht : t ∈ T.tokens) (h : Tag.langLength .zh n ∈ T.tags t) :
    ∃ v : ZhVariant, Tag.zhVariant v ∈ T.tags t := by
  have hne : Tag.requiredAncestors (Tag.langLength .zh n) ≠ [] := by
    simp [Tag.requiredAncestors]
  obtain ⟨p, hp, hpt⟩ := T.ancestor_required t (Tag.langLength .zh n) ht h hne
  simp only [Tag.requiredAncestors, List.mem_cons, List.not_mem_nil, or_false] at hp
  rcases hp with rfl | rfl | rfl | rfl
  · exact ⟨.hans, hpt⟩
  · exact ⟨.hant, hpt⟩
  · exact ⟨.shared, hpt⟩
  · exact ⟨.undetermined, hpt⟩

/-- 合法英文单词标签必然带 `language.en` 父标签。 -/
theorem english_word_implies_language (T : Tagging) (t : Token)
    (ht : t ∈ T.tokens) (h : Tag.englishWord ∈ T.tags t) :
    Tag.lang .en ∈ T.tags t := by
  have hne : Tag.requiredAncestors Tag.englishWord ≠ [] := by
    simp [Tag.requiredAncestors]
  obtain ⟨p, hp, hpt⟩ := T.ancestor_required t Tag.englishWord ht h hne
  simp [Tag.requiredAncestors] at hp
  subst p
  exact hpt

/-- 合法英文单词标签的证据必须完整。 -/
theorem english_word_evidence_complete (T : Tagging) (t : Token)
    (ht : t ∈ T.tokens) (h : Tag.englishWord ∈ T.tags t) :
    (T.evidence t Tag.englishWord).length > 0 ∧
      ∀ e ∈ T.evidence t Tag.englishWord, e.source.isSome ∧ e.locator.isSome := by
  apply T.evidence_complete
  · exact ht
  · exact h
  · simp [Tag.evidenceClass]

/-- 每个词性标签都必须伴随至少一个语言标签。 -/
theorem pos_implies_language (T : Tagging) (t : Token) (p : Pos)
    (ht : t ∈ T.tokens) (h : Tag.pos p ∈ T.tags t) :
    ∃ l : Lang, Tag.lang l ∈ T.tags t :=
  T.pos_lang t p ht h

/-- 非派生标签的证据必须完整可追溯。 -/
theorem lexical_evidence_complete (T : Tagging) (t : Token) (tag : Tag)
    (ht : t ∈ T.tokens) (h : tag ∈ T.tags t)
    (hc : Tag.evidenceClass tag ≠ .derived) :
    (T.evidence t tag).length > 0 ∧
      ∀ e ∈ T.evidence t tag, e.source.isSome ∧ e.locator.isSome :=
  T.evidence_complete t tag ht h hc

/-- 英文标签的证据必须完整。 -/
theorem english_evidence_complete (T : Tagging) (t : Token)
    (ht : t ∈ T.tokens) (h : Tag.lang .en ∈ T.tags t) :
    (T.evidence t (Tag.lang .en)).length > 0 ∧
      ∀ e ∈ T.evidence t (Tag.lang .en), e.source.isSome ∧ e.locator.isSome := by
  apply T.evidence_complete
  · exact ht
  · exact h
  · simp [Tag.evidenceClass]

/-- 维度覆盖：基础类别维度对每个 token 都成立。 -/
def DimensionMatched (T : Tagging) (t : Token) (d : Dimension) : Prop :=
  ∃ tag, tag ∈ T.tags t ∧ Tag.dimension tag = d

theorem base_dimension_matched (T : Tagging) (t : Token) (ht : t ∈ T.tokens) :
    DimensionMatched T t .base := by
  obtain ⟨b, hb, _⟩ := base_exactly_one T t ht
  exact ⟨Tag.base b, hb, rfl⟩

/-- 所有直接出现的标签都必须可赋值。 -/
theorem only_assignable_tags (T : Tagging) (t : Token) (tag : Tag)
    (ht : t ∈ T.tokens) (h : tag ∈ T.tags t) :
    Tag.assignable tag = true :=
  T.assignable_only t tag ht h

/-! ## 非空性示例

一个含拉丁字母 token 的最小合法标注，用来证明上述约束不是空集。 -/

def sampleToken : Token := ⟨0, [.latin], false⟩

def sampleTags (t : Token) : List Tag :=
  if t.id = 0 then
    [.base .letter, .script .latin, .lang .en, .form .complete]
  else []

def sampleEvidence (_ : Token) (_ : Tag) : List Evidence :=
  [{ source := some "https://example.org/evidence", locator := some "row 1", method := "test" }]

theorem sample_base_exists : ∀ t, t ∈ [sampleToken] → ∃ b, Tag.base b ∈ sampleTags t := by
  intro t ht
  simp only [List.mem_singleton] at ht
  subst t
  exact ⟨.letter, by simp [sampleTags, sampleToken]⟩

theorem sample_base_unique : ∀ t, t ∈ [sampleToken] → ∀ b c,
    Tag.base b ∈ sampleTags t → Tag.base c ∈ sampleTags t → b = c := by
  intro t ht b c hb hc
  simp only [List.mem_singleton] at ht
  subst t
  simp_all [sampleTags, sampleToken]

theorem sample_form_unique : ∀ t, t ∈ [sampleToken] → ∀ f g,
    Tag.form f ∈ sampleTags t → Tag.form g ∈ sampleTags t → f = g := by
  intro t ht f g hf hg
  simp only [List.mem_singleton] at ht
  subst t
  simp_all [sampleTags, sampleToken]

theorem sample_zh_variant_unique : ∀ t, t ∈ [sampleToken] → ∀ v w,
    Tag.zhVariant v ∈ sampleTags t → Tag.zhVariant w ∈ sampleTags t → v = w := by
  intro t ht v w hv hw
  simp only [List.mem_singleton] at ht
  subst t
  simp_all [sampleTags, sampleToken]

theorem sample_assignable_only : ∀ t tag, t ∈ [sampleToken] → tag ∈ sampleTags t →
    Tag.assignable tag = true := by
  intro t tag ht h
  simp only [List.mem_singleton] at ht
  subst t
  simp [sampleTags, sampleToken] at h
  rcases h with rfl | rfl | rfl | rfl <;> simp [Tag.assignable]

theorem sample_lang_script : ∀ t l, t ∈ [sampleToken] → Tag.lang l ∈ sampleTags t →
    scriptsCompatible t.scripts l := by
  intro t l ht h
  simp only [List.mem_singleton] at ht
  subst t
  simp_all [sampleTags, sampleToken, scriptsCompatible, langScripts]

theorem sample_ancestor_required : ∀ t tag, t ∈ [sampleToken] → tag ∈ sampleTags t →
    Tag.requiredAncestors tag ≠ [] →
    ∃ p, p ∈ Tag.requiredAncestors tag ∧ p ∈ sampleTags t := by
  intro t tag ht h hne
  simp only [List.mem_singleton] at ht
  subst t
  simp [sampleTags, sampleToken] at h
  rcases h with rfl | rfl | rfl | rfl <;> simp [Tag.requiredAncestors] at hne

theorem sample_pos_lang : ∀ t p, t ∈ [sampleToken] → Tag.pos p ∈ sampleTags t →
    ∃ l, Tag.lang l ∈ sampleTags t := by
  intro t p ht h
  simp only [List.mem_singleton] at ht
  subst t
  simp_all [sampleTags, sampleToken]

theorem sample_evidence_complete : ∀ t tag, t ∈ [sampleToken] → tag ∈ sampleTags t →
    Tag.evidenceClass tag ≠ .derived →
    (sampleEvidence t tag).length > 0 ∧
      ∀ e ∈ sampleEvidence t tag, e.source.isSome ∧ e.locator.isSome := by
  intro t tag ht h hc
  simp_all [sampleEvidence]

def sampleTagging : Tagging where
  tokens := [sampleToken]
  tags := sampleTags
  evidence := sampleEvidence
  base_exists := sample_base_exists
  base_unique := sample_base_unique
  form_unique := sample_form_unique
  zh_variant_unique := sample_zh_variant_unique
  assignable_only := sample_assignable_only
  lang_script := sample_lang_script
  ancestor_required := sample_ancestor_required
  pos_lang := sample_pos_lang
  evidence_complete := sample_evidence_complete

/-- 非空性：至少存在一个满足全部约束的标注。 -/
theorem tagging_inhabited : Nonempty Tagging := ⟨sampleTagging⟩

end TokenTags
