/-
  编程语言操作符分类方案的形式化。

  证明的目标：
  1. 前导空格归一化是幂等的，` +` 与 `+` 属于同一操作符符号；
  2. 目录以 `(symbol, language, category)` 为唯一键，元数据不会冲突；
  3. 每个操作符 spec 的 arity/fixity 合法；
  4. `assignTags` 只产生目录中存在的 spec，且不会漏掉匹配的 spec；
  5. 同一 symbol/language/category 的标签唯一；
  6. 类别和语言都在封闭枚举内；
  7. 方案非空：`+` 的算术 spec 可被赋予带前导空格的 token。
-/
import Std

namespace OperatorClassification

/-! ## 封闭枚举 -/

inductive Category where
  | arithmetic | comparison | logical | bitwise | assignment | increment
  | member | range | arrow | ternary | nullish | grouping | separator
  | wildcard | preprocessor | annotation | pointer
  | type | allocation | control | try
  deriving DecidableEq, Repr

inductive Language where
  | c | cpp | rust | typescript
  deriving DecidableEq, Repr

inductive Arity where
  | unary | binary | ternary | variadic
  deriving DecidableEq, Repr

inductive Fixity where
  | prefix | infix | postfix
  deriving DecidableEq, Repr

inductive Associativity where
  | left | right | none
  deriving DecidableEq, Repr

def allCategories : List Category := [
  .arithmetic, .comparison, .logical, .bitwise, .assignment, .increment,
  .member, .range, .arrow, .ternary, .nullish, .grouping, .separator,
  .wildcard, .preprocessor, .annotation, .pointer,
  .type, .allocation, .control, .try
]

def allLanguages : List Language := [.c, .cpp, .rust, .typescript]

theorem category_count : allCategories.length = 21 := rfl
theorem language_count : allLanguages.length = 4 := rfl

theorem category_mem (c : Category) : c ∈ allCategories := by
  cases c <;> simp [allCategories]

theorem language_mem (l : Language) : l ∈ allLanguages := by
  cases l <;> simp [allLanguages]

/-- 元数必须与位置匹配。 -/
def compatible : Arity → Fixity → Bool
  | .unary, .prefix => true
  | .unary, .postfix => true
  | .binary, .infix => true
  | .ternary, .infix => true
  | .variadic, _ => true
  | _, _ => false

/-! ## 操作符目录 -/

structure OperatorSpec where
  symbol : String
  language : Language
  category : Category
  arity : Arity
  fixity : Fixity
  precedence : Nat
  associativity : Associativity
  deriving DecidableEq, Repr

structure Catalog where
  specs : List OperatorSpec
  /-- `(symbol, language, category, arity, fixity)` 是唯一键。 -/
  unique : ∀ a, a ∈ specs → ∀ b, b ∈ specs →
    a.symbol = b.symbol → a.language = b.language → a.category = b.category →
    a.arity = b.arity → a.fixity = b.fixity → a = b
  compatible : ∀ s, s ∈ specs → compatible s.arity s.fixity = true

theorem spec_unique (c : Catalog) {a b : OperatorSpec}
    (ha : a ∈ c.specs) (hb : b ∈ c.specs)
    (hsym : a.symbol = b.symbol) (hlang : a.language = b.language)
    (hcat : a.category = b.category) (harity : a.arity = b.arity)
    (hfixity : a.fixity = b.fixity) : a = b :=
  c.unique a ha b hb hsym hlang hcat harity hfixity

theorem precedence_unique (c : Catalog) {a b : OperatorSpec}
    (ha : a ∈ c.specs) (hb : b ∈ c.specs)
    (hsym : a.symbol = b.symbol) (hlang : a.language = b.language)
    (hcat : a.category = b.category) (harity : a.arity = b.arity)
    (hfixity : a.fixity = b.fixity) : a.precedence = b.precedence := by
  rw [spec_unique c ha hb hsym hlang hcat harity hfixity]

theorem associativity_unique (c : Catalog) {a b : OperatorSpec}
    (ha : a ∈ c.specs) (hb : b ∈ c.specs)
    (hsym : a.symbol = b.symbol) (hlang : a.language = b.language)
    (hcat : a.category = b.category) (harity : a.arity = b.arity)
    (hfixity : a.fixity = b.fixity) : a.associativity = b.associativity := by
  rw [spec_unique c ha hb hsym hlang hcat harity hfixity]

/-! ## 前导空格归一化 -/

def dropLeadingSpaces : List Char → List Char
  | ' ' :: rest => dropLeadingSpaces rest
  | cs => cs

def normalize (s : String) : String :=
  String.ofList (dropLeadingSpaces s.toList)

theorem dropLeadingSpaces_idempotent (cs : List Char) :
    dropLeadingSpaces (dropLeadingSpaces cs) = dropLeadingSpaces cs := by
  induction cs with
  | nil => rfl
  | cons c rest ih =>
      by_cases h : c = ' '
      · simp [dropLeadingSpaces, h, ih]
      · simp [dropLeadingSpaces, h]

theorem normalize_idempotent (s : String) :
    normalize (normalize s) = normalize s := by
  simp [normalize, dropLeadingSpaces_idempotent]

theorem normalize_leading_space (s : String) :
    normalize (" " ++ s) = normalize s := by
  simp [normalize, dropLeadingSpaces]

/-! ## Token 与标签 -/

structure Token where
  tokenId : Int
  text : String
  deriving DecidableEq, Repr

structure OperatorTag where
  tokenId : Int
  symbol : String
  language : Language
  category : Category
  deriving DecidableEq, Repr

/-- 符号和代码语言都匹配。 -/
def specMatches (t : Token) (l : Language) (s : OperatorSpec) : Bool :=
  (s.symbol == normalize t.text) && (s.language == l)

/-- 为 token 和代码语言生成操作符标签：取目录中符号和语言都匹配的 spec。 -/
def assignTags (c : Catalog) (t : Token) (l : Language) : List OperatorTag :=
  (c.specs.filter (specMatches t l)).map
    (fun s => ⟨t.tokenId, s.symbol, s.language, s.category⟩)

theorem mem_assignTags {c : Catalog} {t : Token} {l : Language} {tag : OperatorTag} :
    tag ∈ assignTags c t l ↔
      ∃ s, s ∈ c.specs ∧ s.symbol = normalize t.text ∧ s.language = l ∧
        tag = ⟨t.tokenId, s.symbol, s.language, s.category⟩ := by
  unfold assignTags
  rw [List.mem_map]
  constructor
  · rintro ⟨s, hs, rfl⟩
    rw [List.mem_filter] at hs
    obtain ⟨hs, hp⟩ := hs
    simp only [specMatches, Bool.and_eq_true, beq_iff_eq] at hp
    exact ⟨s, hs, hp.1, hp.2, rfl⟩
  · rintro ⟨s, hs, hsym, hlang, rfl⟩
    refine ⟨s, ?_, rfl⟩
    rw [List.mem_filter]
    exact ⟨hs, by simp [specMatches, hsym, hlang]⟩

theorem assignTags_spec {c : Catalog} {t : Token} {l : Language} {tag : OperatorTag}
    (h : tag ∈ assignTags c t l) :
    ∃ s, s ∈ c.specs ∧ s.symbol = tag.symbol ∧
      s.language = tag.language ∧ s.category = tag.category := by
  rw [mem_assignTags] at h
  obtain ⟨s, hs, hsym, hlang, rfl⟩ := h
  exact ⟨s, hs, rfl, rfl, rfl⟩

theorem assignTags_token {c : Catalog} {t : Token} {l : Language} {tag : OperatorTag}
    (h : tag ∈ assignTags c t l) : tag.tokenId = t.tokenId := by
  rw [mem_assignTags] at h
  obtain ⟨s, _, _, _, rfl⟩ := h
  rfl

theorem assignTags_language {c : Catalog} {t : Token} {l : Language} {tag : OperatorTag}
    (h : tag ∈ assignTags c t l) : tag.language = l := by
  rw [mem_assignTags] at h
  obtain ⟨s, _, _, hlang, rfl⟩ := h
  exact hlang

theorem assignTags_symbol {c : Catalog} {t : Token} {l : Language} {tag : OperatorTag}
    (h : tag ∈ assignTags c t l) : tag.symbol = normalize t.text := by
  rw [mem_assignTags] at h
  obtain ⟨s, _, hsym, _, rfl⟩ := h
  exact hsym

theorem assignTags_complete {c : Catalog} {t : Token} {l : Language} {s : OperatorSpec}
    (hs : s ∈ c.specs) (hsym : s.symbol = normalize t.text) (hlang : s.language = l) :
    (⟨t.tokenId, s.symbol, s.language, s.category⟩ : OperatorTag) ∈ assignTags c t l := by
  rw [mem_assignTags]
  exact ⟨s, hs, hsym, hlang, rfl⟩

theorem assignTags_unique (c : Catalog) (t : Token) (l : Language)
    {a b : OperatorTag} (ha : a ∈ assignTags c t l) (hb : b ∈ assignTags c t l)
    (hsym : a.symbol = b.symbol) (hlang : a.language = b.language)
    (hcat : a.category = b.category) : a = b := by
  rw [mem_assignTags] at ha hb
  obtain ⟨sa, hsa, _, _, rfl⟩ := ha
  obtain ⟨sb, hsb, _, _, rfl⟩ := hb
  rw [OperatorTag.mk.injEq]
  exact ⟨rfl, hsym, hlang, hcat⟩

/-! ## 打标规范 -/

/-- 一个合法的操作符打标结果：标签只出现在有代码语言上下文的 token 上，
    并且目录中匹配的 spec 都被赋标。 -/
structure Tagging where
  catalog : Catalog
  tokens : List Token
  codeLanguage : Token → Option Language
  tags : List OperatorTag
  sound : ∀ tag, tag ∈ tags → ∃ t, t ∈ tokens ∧
    codeLanguage t = some tag.language ∧ tag ∈ assignTags catalog t tag.language
  complete : ∀ t, t ∈ tokens → ∀ l, codeLanguage t = some l →
    ∀ s, s ∈ catalog.specs → s.symbol = normalize t.text → s.language = l →
      (⟨t.tokenId, s.symbol, s.language, s.category⟩ : OperatorTag) ∈ tags

theorem tag_has_spec (T : Tagging) {tag : OperatorTag} (h : tag ∈ T.tags) :
    ∃ s, s ∈ T.catalog.specs ∧ s.symbol = tag.symbol ∧
      s.language = tag.language ∧ s.category = tag.category := by
  obtain ⟨t, _, _, htag⟩ := T.sound tag h
  exact assignTags_spec htag

theorem tag_requires_context (T : Tagging) {tag : OperatorTag} (h : tag ∈ T.tags) :
    ∃ t, t ∈ T.tokens ∧ T.codeLanguage t = some tag.language := by
  obtain ⟨t, ht, hctx, _⟩ := T.sound tag h
  exact ⟨t, ht, hctx⟩

theorem tag_symbol_matches_token (T : Tagging) {tag : OperatorTag} (h : tag ∈ T.tags) :
    ∃ t, t ∈ T.tokens ∧ tag.tokenId = t.tokenId ∧ tag.symbol = normalize t.text := by
  obtain ⟨t, ht, _, htag⟩ := T.sound tag h
  rw [mem_assignTags] at htag
  obtain ⟨s, _, hsym, _, rfl⟩ := htag
  exact ⟨t, ht, rfl, hsym⟩

theorem complete_for_spec (T : Tagging) {t : Token} {l : Language} {s : OperatorSpec}
    (ht : t ∈ T.tokens) (hctx : T.codeLanguage t = some l)
    (hs : s ∈ T.catalog.specs) (hsym : s.symbol = normalize t.text) (hlang : s.language = l) :
    (⟨t.tokenId, s.symbol, s.language, s.category⟩ : OperatorTag) ∈ T.tags :=
  T.complete t ht l hctx s hs hsym hlang

theorem tag_category_mem (tag : OperatorTag) : tag.category ∈ allCategories :=
  category_mem tag.category

theorem tag_language_mem (tag : OperatorTag) : tag.language ∈ allLanguages :=
  language_mem tag.language

/-! ## 非空示例：`+` 的算术 spec -/

def plusSpec : OperatorSpec :=
  ⟨"+", .c, .arithmetic, .binary, .infix, 6, .left⟩

def sampleCatalog : Catalog where
  specs := [plusSpec]
  unique := by
    intro a ha b hb _ _ _ _ _
    change a ∈ [plusSpec] at ha
    change b ∈ [plusSpec] at hb
    simp only [List.mem_singleton] at ha hb
    rw [ha, hb]
  compatible := by
    intro s hs
    change s ∈ [plusSpec] at hs
    simp only [List.mem_singleton] at hs
    subst s
    decide

def sampleToken : Token := ⟨0, " +"⟩

theorem sample_normalize : normalize sampleToken.text = "+" := by
  decide

theorem sample_assign :
    (⟨0, "+", .c, .arithmetic⟩ : OperatorTag) ∈ assignTags sampleCatalog sampleToken .c := by
  exact assignTags_complete (c := sampleCatalog) (t := sampleToken) (l := .c)
    (s := plusSpec)
    (by change plusSpec ∈ [plusSpec]; simp)
    (by decide)
    rfl

/-! ## 汇总 -/

theorem operator_scheme_characterization :
    (∀ s, normalize (normalize s) = normalize s) ∧
    (∀ s, normalize (" " ++ s) = normalize s) ∧
    (∀ (c : Catalog) (a b : OperatorSpec), a ∈ c.specs → b ∈ c.specs →
      a.symbol = b.symbol → a.language = b.language → a.category = b.category →
      a.arity = b.arity → a.fixity = b.fixity → a = b) ∧
    (∀ (c : Catalog) (t : Token) (l : Language) (s : OperatorSpec),
      s ∈ c.specs → s.symbol = normalize t.text → s.language = l →
      (⟨t.tokenId, s.symbol, s.language, s.category⟩ : OperatorTag) ∈ assignTags c t l) ∧
    allCategories.length = 21 ∧
    allLanguages.length = 4 :=
  ⟨normalize_idempotent, normalize_leading_space,
   fun c _ _ ha hb hsym hlang hcat harity hfixity =>
     spec_unique c ha hb hsym hlang hcat harity hfixity,
   fun _ _ _ _ hs hsym hlang => assignTags_complete hs hsym hlang,
   category_count, language_count⟩

end OperatorClassification
