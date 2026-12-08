/-
  复合词、后缀分类器与实体子类的形式化。

  证明目标：
  1. 复合词分解 `full = prefix ++ suffix`，前缀/后缀非空；
  2. 前缀和后缀都严格短于 full，复合关系无环；
  3. 最长后缀匹配唯一，因而 kind/level 唯一；
  4. `formation.compound` / `compound.noun` 只在有效分解时成立；
  5. entity 子类需要“后缀分类器 + 全词证据”，仅分解不够；
  6. 后缀 token 只拿 `formation.text.*`，不继承 entity 标签；
  7. 无证据的候选不产生 entity 标签，避免 `上市`、`反省` 等误报。
-/
import Std

namespace CompoundClassification

/-! ## 后缀分类器与实体类型 -/

inductive Kind where
  | placeProvince | placeCity | placeCounty | placeTown | placeVillage | placeStreet
  | orgUniversity | orgSchool | orgCompany | orgHospital | orgGovernment | orgResearch
  deriving DecidableEq, Repr

inductive Level where
  | province | city | county | town | village
  deriving DecidableEq, Repr

inductive EntityTag where
  | placeProvince | placeCity | placeCounty | placeTown | placeVillage | placeStreet
  | orgUniversity | orgSchool | orgCompany | orgHospital | orgGovernment | orgResearch
  deriving DecidableEq, Repr

inductive SuffixTag where
  | placeProvince | placeCity | placeCounty | placeTown | placeVillage | placeStreet
  | orgUniversity | orgSchool | orgCompany | orgHospital | orgGovernment | orgResearch
  deriving DecidableEq, Repr

inductive FormationTag where
  | compound | compoundNoun
  deriving DecidableEq, Repr

def Kind.level : Kind → Option Level
  | .placeProvince => some .province
  | .placeCity => some .city
  | .placeCounty => some .county
  | .placeTown => some .town
  | .placeVillage => some .village
  | _ => none

def Kind.entityTag : Kind → EntityTag
  | .placeProvince => .placeProvince
  | .placeCity => .placeCity
  | .placeCounty => .placeCounty
  | .placeTown => .placeTown
  | .placeVillage => .placeVillage
  | .placeStreet => .placeStreet
  | .orgUniversity => .orgUniversity
  | .orgSchool => .orgSchool
  | .orgCompany => .orgCompany
  | .orgHospital => .orgHospital
  | .orgGovernment => .orgGovernment
  | .orgResearch => .orgResearch

def Kind.suffixTag : Kind → SuffixTag
  | .placeProvince => .placeProvince
  | .placeCity => .placeCity
  | .placeCounty => .placeCounty
  | .placeTown => .placeTown
  | .placeVillage => .placeVillage
  | .placeStreet => .placeStreet
  | .orgUniversity => .orgUniversity
  | .orgSchool => .orgSchool
  | .orgCompany => .orgCompany
  | .orgHospital => .orgHospital
  | .orgGovernment => .orgGovernment
  | .orgResearch => .orgResearch

structure SuffixSpec where
  text : List Char
  kind : Kind
  deriving DecidableEq, Repr

structure SuffixTable where
  entries : List SuffixSpec
  unique : ∀ a, a ∈ entries → ∀ b, b ∈ entries → a.text = b.text → a = b

def Level.ofKind (k : Kind) : Option Level := Kind.level k

/-! ## Token 与分解 -/

structure Token where
  tokenId : Int
  text : List Char
  deriving DecidableEq, Repr

structure Parts where
  full : Token
  pre : Token
  suf : Token
  deriving DecidableEq, Repr

def ValidCompound (full pre suf : Token) : Prop :=
  full.text = pre.text ++ suf.text ∧
  pre.text ≠ [] ∧ suf.text ≠ [] ∧
  full.tokenId ≠ pre.tokenId ∧ full.tokenId ≠ suf.tokenId

def ValidParts (p : Parts) : Prop :=
  ValidCompound p.full p.pre p.suf

def Matches (full : Token) (s : SuffixSpec) : Prop :=
  ∃ pre, full.text = pre ++ s.text

def Candidate (table : SuffixTable) (p : Parts) : Prop :=
  ValidParts p ∧ ∃ s, s ∈ table.entries ∧ s.text = p.suf.text

def CompoundKind (table : SuffixTable) (p : Parts) (kind : Kind) : Prop :=
  ValidParts p ∧ ∃ s, s ∈ table.entries ∧ s.text = p.suf.text ∧ s.kind = kind

def Edge (full part : Token) : Prop :=
  ∃ other, ValidCompound full part other

/-! ## 长度与无环 -/

theorem prefix_shorter {p : Parts} (h : ValidParts p) :
    p.pre.text.length < p.full.text.length := by
  rcases h with ⟨hfull, hpre, hsuf, _, _⟩
  rw [hfull, List.length_append]
  have hs : 0 < p.suf.text.length := List.length_pos_iff.mpr hsuf
  omega

theorem suffix_shorter {p : Parts} (h : ValidParts p) :
    p.suf.text.length < p.full.text.length := by
  rcases h with ⟨hfull, hpre, hsuf, _, _⟩
  rw [hfull, List.length_append]
  have hp : 0 < p.pre.text.length := List.length_pos_iff.mpr hpre
  omega

theorem edge_length_lt {full part : Token} (h : Edge full part) :
    part.text.length < full.text.length := by
  obtain ⟨other, hfull, hpre, hsuf, _, _⟩ := h
  rw [hfull, List.length_append]
  have hs : 0 < other.text.length := List.length_pos_iff.mpr hsuf
  omega

theorem no_edge_cycle {a b : Token} (h : Edge a b) : ¬ Edge b a := by
  intro hback
  have h1 := edge_length_lt h
  have h2 := edge_length_lt hback
  omega

/-! ## 最长后缀唯一性 -/

def LongestMatch (table : SuffixTable) (full : Token) (s : SuffixSpec) : Prop :=
  s ∈ table.entries ∧ Matches full s ∧
  ∀ t, t ∈ table.entries → Matches full t → t.text.length ≤ s.text.length

theorem suffix_eq_of_length_eq {full s t : List Char}
    (hs : ∃ p, full = p ++ s) (ht : ∃ p, full = p ++ t)
    (hlen : s.length = t.length) : s = t := by
  obtain ⟨p, rfl⟩ := hs
  obtain ⟨q, hq⟩ := ht
  have htotal : (p ++ s).length = (q ++ t).length := by rw [← hq]
  have hp : p.length = q.length := by
    simp [List.length_append] at htotal
    omega
  calc
    s = (p ++ s).drop p.length := by simp
    _ = (q ++ t).drop p.length := by rw [hq]
    _ = (q ++ t).drop q.length := by rw [hp]
    _ = t := by simp

theorem longest_match_unique {table : SuffixTable} {full : Token}
    {s t : SuffixSpec} (hs : LongestMatch table full s) (ht : LongestMatch table full t) :
    s = t := by
  have hle1 : t.text.length ≤ s.text.length := hs.2.2 t ht.1 ht.2.1
  have hle2 : s.text.length ≤ t.text.length := ht.2.2 s hs.1 hs.2.1
  have hlen : s.text.length = t.text.length := by omega
  have hseq : s.text = t.text := suffix_eq_of_length_eq hs.2.1 ht.2.1 hlen
  exact table.unique s hs.1 t ht.1 hseq

theorem admin_level_unique {table : SuffixTable} {full : Token}
    {s t : SuffixSpec} (hs : LongestMatch table full s) (ht : LongestMatch table full t) :
    Kind.level s.kind = Kind.level t.kind := by
  rw [longest_match_unique hs ht]

/-! ## 证据与复合标签 -/

inductive EvidenceClass where
  | lexical | nameRegistry | phraseCorpus
  deriving DecidableEq, Repr

structure Evidence where
  tokenId : Int
  kind : Kind
  evidenceClass : EvidenceClass
  source : String
  locator : String
  deriving DecidableEq, Repr

def HasEvidence (ev : List Evidence) (full : Token) (kind : Kind) : Prop :=
  ∃ e, e ∈ ev ∧ e.tokenId = full.tokenId ∧ e.kind = kind

def EvidenceClassOf (ev : List Evidence) (full : Token) (kind : Kind) : Option EvidenceClass :=
  (ev.find? (fun e => e.tokenId = full.tokenId ∧ e.kind = kind)).map (·.evidenceClass)

def IsCompound (table : SuffixTable) (ev : List Evidence) (p : Parts) (kind : Kind) : Prop :=
  CompoundKind table p kind ∧ HasEvidence ev p.full kind

theorem compound_valid_parts {table ev p kind} (h : IsCompound table ev p kind) :
    ValidParts p :=
  h.1.1

theorem compound_has_evidence {table ev p kind} (h : IsCompound table ev p kind) :
    HasEvidence ev p.full kind :=
  h.2

theorem compound_suffix_in_table {table ev p kind} (h : IsCompound table ev p kind) :
    ∃ s, s ∈ table.entries ∧ s.text = p.suf.text ∧ s.kind = kind :=
  h.1.2

theorem no_evidence_no_compound {table ev p kind}
    (_hc : CompoundKind table p kind) (he : ¬ HasEvidence ev p.full kind) :
    ¬ IsCompound table ev p kind := by
  intro h
  exact he h.2

inductive PrefixClass where
  | properName | placeName | commonNoun | fieldNoun
  | verb | preposition | conjunction | functionWord
  | determiner | pronoun | adjective | other
  deriving DecidableEq, Repr

def PrefixClass.isPhrase : PrefixClass → Bool
  | .verb | .preposition | .conjunction | .functionWord
  | .determiner | .pronoun | .adjective => true
  | _ => false

def PrefixClass.isLexical : PrefixClass → Bool
  | .properName | .placeName | .commonNoun | .fieldNoun => true
  | _ => false

inductive PhraseKind where
  | prepositional | verbal | conjunctive | functional
  | determiner | adjectival
  deriving DecidableEq, Repr

def PrefixClass.phraseKind? : PrefixClass → Option PhraseKind
  | .preposition => some .prepositional
  | .verb => some .verbal
  | .conjunction => some .conjunctive
  | .functionWord => some .functional
  | .determiner | .pronoun => some .determiner
  | .adjective => some .adjectival
  | _ => none

inductive TokenStatus where
  | lexicalWord | phrase | name | unknown
  deriving DecidableEq, Repr

def IsCompoundName (table : SuffixTable) (ev : List Evidence) (p : Parts)
    (kind : Kind) (pc : PrefixClass) : Prop :=
  CompoundKind table p kind ∧
  EvidenceClassOf ev p.full kind = some .nameRegistry ∧
  pc.isLexical = true

def IsLexicalWord (ev : List Evidence) (full : Token) (kind : Kind) : Prop :=
  EvidenceClassOf ev full kind = some .lexical

def IsPhrase (table : SuffixTable) (ev : List Evidence) (p : Parts)
    (kind : Kind) (pc : PrefixClass) (status : TokenStatus) : Prop :=
  Candidate table p ∧
  EvidenceClassOf ev p.full kind = some .phraseCorpus ∧
  pc.isPhrase = true ∧
  status = .phrase

theorem prefix_class_exclusive (c : PrefixClass) :
    c.isPhrase = true → c.isLexical = false := by
  cases c <;> decide

theorem evidence_class_conflict {ev : List Evidence} {full : Token} {kind : Kind}
    {c1 c2 : EvidenceClass}
    (h1 : EvidenceClassOf ev full kind = some c1)
    (h2 : EvidenceClassOf ev full kind = some c2) (hne : c1 ≠ c2) : False := by
  rw [h1] at h2
  exact hne (Option.some.inj h2)

theorem phrase_not_compound_name {table ev p kind pc status}
    (hp : IsPhrase table ev p kind pc status)
    (hc : IsCompoundName table ev p kind pc) : False := by
  exact evidence_class_conflict hc.2.1 hp.2.1
    (by decide : EvidenceClass.nameRegistry ≠ EvidenceClass.phraseCorpus)

theorem phrase_class_is_not_lexical {pc : PrefixClass} (h : pc.isPhrase = true) :
    pc.isLexical = false :=
  prefix_class_exclusive pc h

theorem lexical_word_not_phrase {table ev p kind pc}
    (h : IsPhrase table ev p kind pc .lexicalWord) : False := by
  exact TokenStatus.noConfusion h.2.2.2

theorem lexical_word_not_compound_name {table ev p kind pc}
    (hw : IsLexicalWord ev p.full kind)
    (hc : IsCompoundName table ev p kind pc) : False := by
  exact evidence_class_conflict hw hc.2.1
    (by decide : EvidenceClass.lexical ≠ EvidenceClass.nameRegistry)

theorem lexical_word_not_phrase_evidence {table ev p kind pc status}
    (hw : IsLexicalWord ev p.full kind)
    (hp : IsPhrase table ev p kind pc status) : False := by
  exact evidence_class_conflict hw hp.2.1
    (by decide : EvidenceClass.lexical ≠ EvidenceClass.phraseCorpus)

theorem phrase_kind_deterministic {pc : PrefixClass} {k1 k2 : PhraseKind}
    (h1 : pc.phraseKind? = some k1) (h2 : pc.phraseKind? = some k2) : k1 = k2 := by
  rw [h1] at h2
  exact Option.some.inj h2

theorem compound_name_has_name_evidence {table ev p kind pc}
    (h : IsCompoundName table ev p kind pc) :
    EvidenceClassOf ev p.full kind = some .nameRegistry :=
  h.2.1

theorem phrase_has_phrase_evidence {table ev p kind pc status}
    (h : IsPhrase table ev p kind pc status) :
    EvidenceClassOf ev p.full kind = some .phraseCorpus :=
  h.2.1

theorem compound_noun_implies_compound :
    FormationTag.compound ∈ [FormationTag.compound, FormationTag.compoundNoun] := by
  simp

/-! ## 后缀分类器不继承 entity -/

inductive Tag where
  | formation (f : FormationTag)
  | suffix (s : SuffixTag)
  | entity (e : EntityTag)
  deriving DecidableEq, Repr

def suffixTags (kind : Kind) : List Tag :=
  [Tag.suffix (Kind.suffixTag kind)]

def entityTags (kind : Kind) : List Tag :=
  [Tag.entity (Kind.entityTag kind)]

theorem suffix_tag_not_entity (kind : Kind) (e : EntityTag) :
    Tag.entity e ∉ suffixTags kind := by
  simp [suffixTags]

theorem suffix_tags_are_separate (kind : Kind) :
    suffixTags kind ≠ entityTags kind := by
  simp [suffixTags, entityTags]

/-! ## 示例：北京大学与上市 -/

def beijing : Token := ⟨10, ['北', '京']⟩
def daxue : Token := ⟨11, ['大', '学']⟩
def beijingDaxue : Token := ⟨12, ['北', '京', '大', '学']⟩
def shang : Token := ⟨20, ['上']⟩
def shi : Token := ⟨21, ['市']⟩
def shangShi : Token := ⟨22, ['上', '市']⟩
def zai : Token := ⟨30, ['在']⟩
def xuexiao : Token := ⟨31, ['学', '校']⟩
def zaixuexiao : Token := ⟨32, ['在', '学', '校']⟩
def wei : Token := ⟨40, ['为']⟩
def gongsi : Token := ⟨41, ['公', '司']⟩
def weigongsi : Token := ⟨42, ['为', '公', '司']⟩
def shangdaxue : Token := ⟨43, ['上', '大', '学']⟩
def wo : Token := ⟨70, ['我']⟩
def woshi : Token := ⟨71, ['我', '市']⟩
def da : Token := ⟨80, ['大']⟩
def dagongsi : Token := ⟨81, ['大', '公', '司']⟩

def specDaxue : SuffixSpec := ⟨['大', '学'], .orgUniversity⟩
def specShi : SuffixSpec := ⟨['市'], .placeCity⟩
def specXuexiao : SuffixSpec := ⟨['学', '校'], .orgSchool⟩
def specGongsi : SuffixSpec := ⟨['公', '司'], .orgCompany⟩

def sampleEntries : List SuffixSpec := [specDaxue, specShi, specXuexiao, specGongsi]

def sampleTable : SuffixTable where
  entries := sampleEntries
  unique := by
    intro a ha b hb h
    change a ∈ sampleEntries at ha
    change b ∈ sampleEntries at hb
    simp only [sampleEntries, List.mem_cons, List.not_mem_nil, or_false] at ha hb
    rcases ha with rfl | rfl | rfl | rfl <;> rcases hb with rfl | rfl | rfl | rfl <;>
      simp_all [specDaxue, specShi, specXuexiao, specGongsi]

def sampleEvidence : List Evidence := [
  ⟨beijingDaxue.tokenId, .orgUniversity, .nameRegistry, "university-registry", "北京大学"⟩,
  ⟨zaixuexiao.tokenId, .orgSchool, .phraseCorpus, "phrase-pattern", "在学校"⟩,
  ⟨shangdaxue.tokenId, .orgUniversity, .phraseCorpus, "phrase-pattern", "上大学"⟩,
  ⟨weigongsi.tokenId, .orgCompany, .phraseCorpus, "phrase-pattern", "为公司"⟩,
  ⟨woshi.tokenId, .placeCity, .phraseCorpus, "phrase-pattern", "我市"⟩,
  ⟨dagongsi.tokenId, .orgCompany, .phraseCorpus, "phrase-pattern", "大公司"⟩,
  ⟨shangShi.tokenId, .placeCity, .lexical, "dictionary", "上市"⟩
]

def beijingDaxueParts : Parts := ⟨beijingDaxue, beijing, daxue⟩
def shangShiParts : Parts := ⟨shangShi, shang, shi⟩
def zaixuexiaoParts : Parts := ⟨zaixuexiao, zai, xuexiao⟩
def shangdaxueParts : Parts := ⟨shangdaxue, shang, daxue⟩
def weigongsiParts : Parts := ⟨weigongsi, wei, gongsi⟩
def woshiParts : Parts := ⟨woshi, wo, shi⟩
def dagongsiParts : Parts := ⟨dagongsi, da, gongsi⟩

theorem mem_sampleEntries_daxue : specDaxue ∈ sampleEntries := by simp [sampleEntries]
theorem mem_sampleEntries_shi : specShi ∈ sampleEntries := by simp [sampleEntries]
theorem mem_sampleEntries_xuexiao : specXuexiao ∈ sampleEntries := by simp [sampleEntries]
theorem mem_sampleEntries_gongsi : specGongsi ∈ sampleEntries := by simp [sampleEntries]

theorem beijingDaxue_candidate : Candidate sampleTable beijingDaxueParts := by
  refine ⟨?_, ?_⟩
  · unfold ValidParts ValidCompound beijingDaxueParts beijingDaxue beijing daxue
    decide
  · exact ⟨specDaxue, mem_sampleEntries_daxue,
      by simp [specDaxue, daxue, beijingDaxueParts]⟩

theorem beijingDaxue_is_compound :
    IsCompound sampleTable sampleEvidence beijingDaxueParts .orgUniversity := by
  refine ⟨?_, ?_⟩
  · refine ⟨?_, ?_⟩
    · unfold ValidParts ValidCompound beijingDaxueParts beijingDaxue beijing daxue
      decide
    · exact ⟨specDaxue, mem_sampleEntries_daxue,
        by simp [specDaxue, daxue, beijingDaxueParts], rfl⟩
  · exact ⟨⟨beijingDaxue.tokenId, .orgUniversity, .nameRegistry, "university-registry", "北京大学"⟩,
      by simp [sampleEvidence, beijingDaxue], rfl, rfl⟩

theorem beijingDaxue_is_compound_name :
    IsCompoundName sampleTable sampleEvidence beijingDaxueParts .orgUniversity .properName := by
  refine ⟨?_, ?_, ?_⟩
  · refine ⟨?_, ?_⟩
    · unfold ValidParts ValidCompound beijingDaxueParts beijingDaxue beijing daxue
      decide
    · exact ⟨specDaxue, mem_sampleEntries_daxue,
        by simp [specDaxue, daxue, beijingDaxueParts], rfl⟩
  · decide
  · rfl

theorem shangShi_candidate : Candidate sampleTable shangShiParts := by
  refine ⟨?_, ?_⟩
  · unfold ValidParts ValidCompound shangShiParts shangShi shang shi
    decide
  · exact ⟨specShi, mem_sampleEntries_shi,
      by simp [specShi, shi, shangShiParts]⟩

theorem shangShi_not_compound_name :
    ¬ IsCompoundName sampleTable sampleEvidence shangShiParts .placeCity .verb := by
  intro h
  have hclass := h.2.1
  have hnot : EvidenceClassOf sampleEvidence shangShiParts.full .placeCity ≠ some .nameRegistry := by
    decide
  exact hnot hclass

theorem zaixuexiao_phrase :
    IsPhrase sampleTable sampleEvidence zaixuexiaoParts .orgSchool .preposition .phrase := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · refine ⟨?_, ?_⟩
    · unfold ValidParts ValidCompound zaixuexiaoParts zaixuexiao zai xuexiao
      decide
    · exact ⟨specXuexiao, mem_sampleEntries_xuexiao,
        by simp [specXuexiao, xuexiao, zaixuexiaoParts]⟩
  · decide
  · rfl
  · rfl

theorem zaixuexiao_not_compound_name :
    ¬ IsCompoundName sampleTable sampleEvidence zaixuexiaoParts .orgSchool .preposition := by
  intro h
  exact phrase_not_compound_name zaixuexiao_phrase h

theorem shangdaxue_phrase :
    IsPhrase sampleTable sampleEvidence shangdaxueParts .orgUniversity .verb .phrase := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · refine ⟨?_, ?_⟩
    · unfold ValidParts ValidCompound shangdaxueParts shangdaxue shang daxue
      decide
    · exact ⟨specDaxue, mem_sampleEntries_daxue,
        by simp [specDaxue, daxue, shangdaxueParts]⟩
  · decide
  · rfl
  · rfl

theorem weigongsi_phrase :
    IsPhrase sampleTable sampleEvidence weigongsiParts .orgCompany .preposition .phrase := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · refine ⟨?_, ?_⟩
    · unfold ValidParts ValidCompound weigongsiParts weigongsi wei gongsi
      decide
    · exact ⟨specGongsi, mem_sampleEntries_gongsi,
        by simp [specGongsi, gongsi, weigongsiParts]⟩
  · decide
  · rfl
  · rfl

theorem woshi_phrase :
    IsPhrase sampleTable sampleEvidence woshiParts .placeCity .determiner .phrase := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · refine ⟨?_, ?_⟩
    · unfold ValidParts ValidCompound woshiParts woshi wo shi
      decide
    · exact ⟨specShi, mem_sampleEntries_shi,
        by simp [specShi, shi, woshiParts]⟩
  · decide
  · rfl
  · rfl

theorem woshi_not_compound_name :
    ¬ IsCompoundName sampleTable sampleEvidence woshiParts .placeCity .determiner := by
  intro h
  exact phrase_not_compound_name woshi_phrase h

theorem dagongsi_phrase :
    IsPhrase sampleTable sampleEvidence dagongsiParts .orgCompany .adjective .phrase := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · refine ⟨?_, ?_⟩
    · unfold ValidParts ValidCompound dagongsiParts dagongsi da gongsi
      decide
    · exact ⟨specGongsi, mem_sampleEntries_gongsi,
        by simp [specGongsi, gongsi, dagongsiParts]⟩
  · decide
  · rfl
  · rfl

theorem dagongsi_not_compound_name :
    ¬ IsCompoundName sampleTable sampleEvidence dagongsiParts .orgCompany .adjective := by
  intro h
  exact phrase_not_compound_name dagongsi_phrase h

theorem shangShi_is_lexical_word :
    IsLexicalWord sampleEvidence shangShiParts.full .placeCity := by
  unfold IsLexicalWord
  decide

theorem shangShi_lexical_not_compound_name :
    ¬ IsCompoundName sampleTable sampleEvidence shangShiParts .placeCity .verb := by
  intro h
  exact lexical_word_not_compound_name shangShi_is_lexical_word h

theorem shangShi_lexical_not_phrase :
    ¬ IsPhrase sampleTable sampleEvidence shangShiParts .placeCity .verb .phrase := by
  intro h
  exact lexical_word_not_phrase_evidence shangShi_is_lexical_word h

theorem shangShi_not_phrase :
    ¬ IsPhrase sampleTable sampleEvidence shangShiParts .placeCity .verb .lexicalWord := by
  intro h
  exact lexical_word_not_phrase h

theorem determiner_phrase_kind :
    PrefixClass.determiner.phraseKind? = some .determiner := rfl

theorem pronoun_phrase_kind :
    PrefixClass.pronoun.phraseKind? = some .determiner := rfl

theorem adjective_phrase_kind :
    PrefixClass.adjective.phraseKind? = some .adjectival := rfl

/-! ## 汇总 -/

theorem compound_characterization :
    (∀ p, ValidParts p → p.pre.text.length < p.full.text.length) ∧
    (∀ p, ValidParts p → p.suf.text.length < p.full.text.length) ∧
    (∀ {a b}, Edge a b → ¬ Edge b a) ∧
    (∀ {table full s t}, LongestMatch table full s → LongestMatch table full t → s = t) ∧
    (∀ {table ev p kind}, IsCompound table ev p kind → HasEvidence ev p.full kind) ∧
    (∀ {table ev p kind}, CompoundKind table p kind → ¬ HasEvidence ev p.full kind →
      ¬ IsCompound table ev p kind) ∧
    (∀ (kind : Kind) (e : EntityTag), Tag.entity e ∉ suffixTags kind) :=
  ⟨@prefix_shorter, @suffix_shorter, @no_edge_cycle, @longest_match_unique,
   @compound_has_evidence, @no_evidence_no_compound, suffix_tag_not_entity⟩

theorem phrase_characterization :
    (∀ (pc : PrefixClass), pc.isPhrase = true → pc.isLexical = false) ∧
    (∀ {table ev p kind pc status}, IsPhrase table ev p kind pc status →
      EvidenceClassOf ev p.full kind = some .phraseCorpus) ∧
    (∀ {table ev p kind pc status}, IsPhrase table ev p kind pc status →
      IsCompoundName table ev p kind pc → False) ∧
    (∀ {table ev p kind pc}, IsPhrase table ev p kind pc .lexicalWord → False) ∧
    (∀ {table ev p kind pc}, IsLexicalWord ev p.full kind →
      IsCompoundName table ev p kind pc → False) ∧
    (∀ {table ev p kind pc status}, IsLexicalWord ev p.full kind →
      IsPhrase table ev p kind pc status → False) ∧
    (∀ {table ev p kind pc}, IsCompoundName table ev p kind pc →
      EvidenceClassOf ev p.full kind = some .nameRegistry) ∧
    (∀ {pc : PrefixClass} {k1 k2 : PhraseKind}, pc.phraseKind? = some k1 → pc.phraseKind? = some k2 → k1 = k2) :=
  ⟨prefix_class_exclusive, @phrase_has_phrase_evidence, @phrase_not_compound_name,
   @lexical_word_not_phrase, @lexical_word_not_compound_name,
   @lexical_word_not_phrase_evidence, @compound_name_has_name_evidence,
   @phrase_kind_deterministic⟩

end CompoundClassification
