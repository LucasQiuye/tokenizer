/-
  存储分类关系所需的组织结构。

  抽象模型 `Classification` 保存：
  - 维度及其属性；
  - 标签及其维度、父标签、可赋值标记；
  - token 及其属性；
  - token×tag 的赋值关系及证据。

  规范化存储 `Database` 把它分解为四张关系：
  - dimensions(dimension_id, label, evidence_class)
  - tags(tag_id, dimension_id, parent_tag_id, assignable)
  - tokens(token_id, text)
  - token_tags(token_id, tag_id, evidence)

  本文件证明：
  1. `encode` / `decode` 构成双射，四张表可以无损存储任意分类；
  2. 去掉任一必要组成部分后，不存在无损解码器；
  3. 因而上述四张关系是存储该分类结构的充分且逐项必要的组织方式。

  语义约束（无环、同维度、互斥、必需祖先等）不在本文件的存储层，
  由 `TokenTags.lean` 和 `analysis/check_schema.py` 单独验证。
-/
import Std

namespace ClassificationStorage

/-! ## 抽象分类结构 -/

structure Evidence where
  source : Option String
  locator : Option String
  method : String
  deriving DecidableEq, Repr

structure DimensionSpec where
  dimensionId : String
  label : String
  evidenceClass : String
  deriving DecidableEq, Repr

structure TagSpec where
  tagId : String
  dimensionId : String
  parent : Option String
  assignable : Bool
  deriving DecidableEq, Repr

structure TokenSpec where
  tokenId : Int
  text : Option String
  deriving DecidableEq, Repr

structure Link where
  tokenId : Int
  tagId : String
  evidence : List Evidence
  deriving DecidableEq, Repr

structure Classification where
  dimensions : List DimensionSpec
  tags : List TagSpec
  tokens : List TokenSpec
  links : List Link
  deriving DecidableEq, Repr

/-! ## 规范化存储 -/

structure DimensionRow where
  dimensionId : String
  label : String
  evidenceClass : String
  deriving DecidableEq, Repr

structure TagRow where
  tagId : String
  dimensionId : String
  parentTagId : Option String
  assignable : Bool
  deriving DecidableEq, Repr

structure TokenRow where
  tokenId : Int
  text : Option String
  deriving DecidableEq, Repr

structure TokenTagRow where
  tokenId : Int
  tagId : String
  evidence : List Evidence
  deriving DecidableEq, Repr

structure Database where
  dimensions : List DimensionRow
  tags : List TagRow
  tokens : List TokenRow
  links : List TokenTagRow
  deriving DecidableEq, Repr

/-! ## 行与抽象值的往返 -/

def DimensionSpec.toRow (d : DimensionSpec) : DimensionRow :=
  ⟨d.dimensionId, d.label, d.evidenceClass⟩

def DimensionRow.toSpec (d : DimensionRow) : DimensionSpec :=
  ⟨d.dimensionId, d.label, d.evidenceClass⟩

def TagSpec.toRow (t : TagSpec) : TagRow :=
  ⟨t.tagId, t.dimensionId, t.parent, t.assignable⟩

def TagRow.toSpec (t : TagRow) : TagSpec :=
  ⟨t.tagId, t.dimensionId, t.parentTagId, t.assignable⟩

def TokenSpec.toRow (t : TokenSpec) : TokenRow :=
  ⟨t.tokenId, t.text⟩

def TokenRow.toSpec (t : TokenRow) : TokenSpec :=
  ⟨t.tokenId, t.text⟩

def Link.toRow (l : Link) : TokenTagRow :=
  ⟨l.tokenId, l.tagId, l.evidence⟩

def TokenTagRow.toSpec (l : TokenTagRow) : Link :=
  ⟨l.tokenId, l.tagId, l.evidence⟩

@[simp] theorem DimensionSpec.toRow_toSpec (d : DimensionSpec) :
    d.toRow.toSpec = d := by cases d; rfl

@[simp] theorem DimensionRow.toSpec_toRow (d : DimensionRow) :
    d.toSpec.toRow = d := by cases d; rfl

@[simp] theorem TagSpec.toRow_toSpec (t : TagSpec) :
    t.toRow.toSpec = t := by cases t; rfl

@[simp] theorem TagRow.toSpec_toRow (t : TagRow) :
    t.toSpec.toRow = t := by cases t; rfl

@[simp] theorem TokenSpec.toRow_toSpec (t : TokenSpec) :
    t.toRow.toSpec = t := by cases t; rfl

@[simp] theorem TokenRow.toSpec_toRow (t : TokenRow) :
    t.toSpec.toRow = t := by cases t; rfl

@[simp] theorem Link.toRow_toSpec (l : Link) :
    l.toRow.toSpec = l := by cases l; rfl

@[simp] theorem TokenTagRow.toSpec_toRow (l : TokenTagRow) :
    l.toSpec.toRow = l := by cases l; rfl

@[simp] theorem map_dimension_spec (xs : List DimensionSpec) :
    List.map DimensionRow.toSpec (List.map DimensionSpec.toRow xs) = xs := by
  induction xs with
  | nil => rfl
  | cons x xs ih => simp [ih]

@[simp] theorem map_dimension_row (xs : List DimensionRow) :
    List.map DimensionSpec.toRow (List.map DimensionRow.toSpec xs) = xs := by
  induction xs with
  | nil => rfl
  | cons x xs ih => simp [ih]

@[simp] theorem map_tag_spec (xs : List TagSpec) :
    List.map TagRow.toSpec (List.map TagSpec.toRow xs) = xs := by
  induction xs with
  | nil => rfl
  | cons x xs ih => simp [ih]

@[simp] theorem map_tag_row (xs : List TagRow) :
    List.map TagSpec.toRow (List.map TagRow.toSpec xs) = xs := by
  induction xs with
  | nil => rfl
  | cons x xs ih => simp [ih]

@[simp] theorem map_token_spec (xs : List TokenSpec) :
    List.map TokenRow.toSpec (List.map TokenSpec.toRow xs) = xs := by
  induction xs with
  | nil => rfl
  | cons x xs ih => simp [ih]

@[simp] theorem map_token_row (xs : List TokenRow) :
    List.map TokenSpec.toRow (List.map TokenRow.toSpec xs) = xs := by
  induction xs with
  | nil => rfl
  | cons x xs ih => simp [ih]

@[simp] theorem map_link (xs : List Link) :
    List.map TokenTagRow.toSpec (List.map Link.toRow xs) = xs := by
  induction xs with
  | nil => rfl
  | cons x xs ih => simp [ih]

@[simp] theorem map_token_tag_row (xs : List TokenTagRow) :
    List.map Link.toRow (List.map TokenTagRow.toSpec xs) = xs := by
  induction xs with
  | nil => rfl
  | cons x xs ih => simp [ih]

@[simp] theorem map_dimension_comp_spec (xs : List DimensionSpec) :
    List.map (DimensionRow.toSpec ∘ DimensionSpec.toRow) xs = xs := by
  rw [← List.map_map, map_dimension_spec]

@[simp] theorem map_dimension_comp_row (xs : List DimensionRow) :
    List.map (DimensionSpec.toRow ∘ DimensionRow.toSpec) xs = xs := by
  rw [← List.map_map, map_dimension_row]

@[simp] theorem map_tag_comp_spec (xs : List TagSpec) :
    List.map (TagRow.toSpec ∘ TagSpec.toRow) xs = xs := by
  rw [← List.map_map, map_tag_spec]

@[simp] theorem map_tag_comp_row (xs : List TagRow) :
    List.map (TagSpec.toRow ∘ TagRow.toSpec) xs = xs := by
  rw [← List.map_map, map_tag_row]

@[simp] theorem map_token_comp_spec (xs : List TokenSpec) :
    List.map (TokenRow.toSpec ∘ TokenSpec.toRow) xs = xs := by
  rw [← List.map_map, map_token_spec]

@[simp] theorem map_token_comp_row (xs : List TokenRow) :
    List.map (TokenSpec.toRow ∘ TokenRow.toSpec) xs = xs := by
  rw [← List.map_map, map_token_row]

@[simp] theorem map_link_comp (xs : List Link) :
    List.map (TokenTagRow.toSpec ∘ Link.toRow) xs = xs := by
  rw [← List.map_map, map_link]

@[simp] theorem map_token_tag_comp_row (xs : List TokenTagRow) :
    List.map (Link.toRow ∘ TokenTagRow.toSpec) xs = xs := by
  rw [← List.map_map, map_token_tag_row]

/-! ## 编码与无损存储 -/

def encode (c : Classification) : Database where
  dimensions := List.map DimensionSpec.toRow c.dimensions
  tags := List.map TagSpec.toRow c.tags
  tokens := List.map TokenSpec.toRow c.tokens
  links := List.map Link.toRow c.links

def decode (db : Database) : Classification where
  dimensions := List.map DimensionRow.toSpec db.dimensions
  tags := List.map TagRow.toSpec db.tags
  tokens := List.map TokenRow.toSpec db.tokens
  links := List.map TokenTagRow.toSpec db.links

@[simp] theorem decode_encode (c : Classification) :
    decode (encode c) = c := by
  cases c
  simp [encode, decode, List.map_map]

@[simp] theorem encode_decode (db : Database) :
    encode (decode db) = db := by
  cases db
  simp [encode, decode, List.map_map]

theorem encode_injective : Function.Injective encode := by
  intro a b h
  rw [← decode_encode a, ← decode_encode b, h]

theorem encode_surjective : Function.Surjective encode := by
  intro db
  exact ⟨decode db, encode_decode db⟩

/-- 四张表与抽象分类结构双射：存储既无信息丢失，也能表示任意分类。 -/
theorem encode_bijective :
    Function.Injective encode ∧ Function.Surjective encode :=
  ⟨encode_injective, encode_surjective⟩

/-! ## 必要性：去掉组成部分后的反例 -/

def dimA : DimensionSpec := ⟨"d1", "维度一", "lexical"⟩
def dimB : DimensionSpec := ⟨"d2", "维度二", "lexical"⟩
def tok : TokenSpec := ⟨0, some "x"⟩
def ev1 : Evidence := ⟨some "s1", some "l1", "m"⟩
def ev2 : Evidence := ⟨some "s2", some "l2", "m"⟩
def tagA (parent : Option String) : TagSpec := ⟨"A", "d1", parent, true⟩
def tagB : TagSpec := ⟨"B", "d1", none, true⟩
def linkA (e : List Evidence) : Link := ⟨0, "A", e⟩

/-! ### 1. 去掉 `parent_tag_id` -/

structure TagRowNoParent where
  tagId : String
  dimensionId : String
  assignable : Bool
  deriving DecidableEq, Repr

structure DatabaseNoParent where
  dimensions : List DimensionRow
  tags : List TagRowNoParent
  tokens : List TokenRow
  links : List TokenTagRow
  deriving DecidableEq, Repr

def encodeNoParent (c : Classification) : DatabaseNoParent where
  dimensions := List.map DimensionSpec.toRow c.dimensions
  tags := List.map (fun t => ⟨t.tagId, t.dimensionId, t.assignable⟩) c.tags
  tokens := List.map TokenSpec.toRow c.tokens
  links := List.map Link.toRow c.links

def cNoParent1 : Classification :=
  ⟨[dimA, dimB], [tagA none, tagB], [tok], [linkA [ev1]]⟩

def cNoParent2 : Classification :=
  ⟨[dimA, dimB], [tagA (some "B"), tagB], [tok], [linkA [ev1]]⟩

theorem noParent_counterexample :
    cNoParent1 ≠ cNoParent2 ∧
      encodeNoParent cNoParent1 = encodeNoParent cNoParent2 := by
  constructor
  · decide
  · rfl

theorem parent_column_necessary :
    ¬ ∃ decodeNoParent : DatabaseNoParent → Classification,
        Function.LeftInverse decodeNoParent encodeNoParent := by
  rintro ⟨decodeNoParent, h⟩
  obtain ⟨hne, heq⟩ := noParent_counterexample
  apply hne
  calc
    cNoParent1 = decodeNoParent (encodeNoParent cNoParent1) := (h cNoParent1).symm
    _ = decodeNoParent (encodeNoParent cNoParent2) := by rw [heq]
    _ = cNoParent2 := h cNoParent2

/-! ### 2. 去掉标签的 `dimension_id` -/

structure TagRowNoDimension where
  tagId : String
  parentTagId : Option String
  assignable : Bool
  deriving DecidableEq, Repr

structure DatabaseNoDimension where
  dimensions : List DimensionRow
  tags : List TagRowNoDimension
  tokens : List TokenRow
  links : List TokenTagRow
  deriving DecidableEq, Repr

def encodeNoDimension (c : Classification) : DatabaseNoDimension where
  dimensions := List.map DimensionSpec.toRow c.dimensions
  tags := List.map (fun t => ⟨t.tagId, t.parent, t.assignable⟩) c.tags
  tokens := List.map TokenSpec.toRow c.tokens
  links := List.map Link.toRow c.links

def cNoDimension1 : Classification :=
  ⟨[dimA, dimB], [⟨"A", "d1", none, true⟩, tagB], [tok], [linkA [ev1]]⟩

def cNoDimension2 : Classification :=
  ⟨[dimA, dimB], [⟨"A", "d2", none, true⟩, tagB], [tok], [linkA [ev1]]⟩

theorem noDimension_counterexample :
    cNoDimension1 ≠ cNoDimension2 ∧
      encodeNoDimension cNoDimension1 = encodeNoDimension cNoDimension2 := by
  constructor
  · decide
  · rfl

theorem dimension_column_necessary :
    ¬ ∃ decodeNoDimension : DatabaseNoDimension → Classification,
        Function.LeftInverse decodeNoDimension encodeNoDimension := by
  rintro ⟨decodeNoDimension, h⟩
  obtain ⟨hne, heq⟩ := noDimension_counterexample
  apply hne
  calc
    cNoDimension1 = decodeNoDimension (encodeNoDimension cNoDimension1) := (h cNoDimension1).symm
    _ = decodeNoDimension (encodeNoDimension cNoDimension2) := by rw [heq]
    _ = cNoDimension2 := h cNoDimension2

/-! ### 3. 去掉赋值关系表 -/

structure DatabaseNoLinks where
  dimensions : List DimensionRow
  tags : List TagRow
  tokens : List TokenRow
  deriving DecidableEq, Repr

def encodeNoLinks (c : Classification) : DatabaseNoLinks where
  dimensions := List.map DimensionSpec.toRow c.dimensions
  tags := List.map TagSpec.toRow c.tags
  tokens := List.map TokenSpec.toRow c.tokens

def cNoLinks1 : Classification :=
  ⟨[dimA, dimB], [tagA none, tagB], [tok], [linkA [ev1]]⟩

def cNoLinks2 : Classification :=
  ⟨[dimA, dimB], [tagA none, tagB], [tok], [⟨0, "B", [ev1]⟩]⟩

theorem noLinks_counterexample :
    cNoLinks1 ≠ cNoLinks2 ∧
      encodeNoLinks cNoLinks1 = encodeNoLinks cNoLinks2 := by
  constructor
  · decide
  · rfl

theorem link_table_necessary :
    ¬ ∃ decodeNoLinks : DatabaseNoLinks → Classification,
        Function.LeftInverse decodeNoLinks encodeNoLinks := by
  rintro ⟨decodeNoLinks, h⟩
  obtain ⟨hne, heq⟩ := noLinks_counterexample
  apply hne
  calc
    cNoLinks1 = decodeNoLinks (encodeNoLinks cNoLinks1) := (h cNoLinks1).symm
    _ = decodeNoLinks (encodeNoLinks cNoLinks2) := by rw [heq]
    _ = cNoLinks2 := h cNoLinks2

/-! ### 4. 去掉 token 表（token 属性） -/

structure DatabaseNoTokenAttrs where
  dimensions : List DimensionRow
  tags : List TagRow
  links : List TokenTagRow
  deriving DecidableEq, Repr

def encodeNoTokenAttrs (c : Classification) : DatabaseNoTokenAttrs where
  dimensions := List.map DimensionSpec.toRow c.dimensions
  tags := List.map TagSpec.toRow c.tags
  links := List.map Link.toRow c.links

def cNoTokenAttrs1 : Classification :=
  ⟨[dimA, dimB], [tagA none, tagB], [⟨0, some "x"⟩], [linkA [ev1]]⟩

def cNoTokenAttrs2 : Classification :=
  ⟨[dimA, dimB], [tagA none, tagB], [⟨0, some "y"⟩], [linkA [ev1]]⟩

theorem noTokenAttrs_counterexample :
    cNoTokenAttrs1 ≠ cNoTokenAttrs2 ∧
      encodeNoTokenAttrs cNoTokenAttrs1 = encodeNoTokenAttrs cNoTokenAttrs2 := by
  constructor
  · decide
  · rfl

theorem token_table_necessary :
    ¬ ∃ decodeNoTokenAttrs : DatabaseNoTokenAttrs → Classification,
        Function.LeftInverse decodeNoTokenAttrs encodeNoTokenAttrs := by
  rintro ⟨decodeNoTokenAttrs, h⟩
  obtain ⟨hne, heq⟩ := noTokenAttrs_counterexample
  apply hne
  calc
    cNoTokenAttrs1 = decodeNoTokenAttrs (encodeNoTokenAttrs cNoTokenAttrs1) := (h cNoTokenAttrs1).symm
    _ = decodeNoTokenAttrs (encodeNoTokenAttrs cNoTokenAttrs2) := by rw [heq]
    _ = cNoTokenAttrs2 := h cNoTokenAttrs2

/-! ### 5. 去掉维度表（维度属性） -/

structure DatabaseNoDimensionAttrs where
  tags : List TagRow
  tokens : List TokenRow
  links : List TokenTagRow
  deriving DecidableEq, Repr

def encodeNoDimensionAttrs (c : Classification) : DatabaseNoDimensionAttrs where
  tags := List.map TagSpec.toRow c.tags
  tokens := List.map TokenSpec.toRow c.tokens
  links := List.map Link.toRow c.links

def cNoDimensionAttrs1 : Classification :=
  ⟨[⟨"d1", "维度一", "lexical"⟩, dimB], [tagA none, tagB], [tok], [linkA [ev1]]⟩

def cNoDimensionAttrs2 : Classification :=
  ⟨[⟨"d1", "维度二", "lexical"⟩, dimB], [tagA none, tagB], [tok], [linkA [ev1]]⟩

theorem noDimensionAttrs_counterexample :
    cNoDimensionAttrs1 ≠ cNoDimensionAttrs2 ∧
      encodeNoDimensionAttrs cNoDimensionAttrs1 = encodeNoDimensionAttrs cNoDimensionAttrs2 := by
  constructor
  · decide
  · rfl

theorem dimension_table_necessary :
    ¬ ∃ decodeNoDimensionAttrs : DatabaseNoDimensionAttrs → Classification,
        Function.LeftInverse decodeNoDimensionAttrs encodeNoDimensionAttrs := by
  rintro ⟨decodeNoDimensionAttrs, h⟩
  obtain ⟨hne, heq⟩ := noDimensionAttrs_counterexample
  apply hne
  calc
    cNoDimensionAttrs1 = decodeNoDimensionAttrs (encodeNoDimensionAttrs cNoDimensionAttrs1) := (h cNoDimensionAttrs1).symm
    _ = decodeNoDimensionAttrs (encodeNoDimensionAttrs cNoDimensionAttrs2) := by rw [heq]
    _ = cNoDimensionAttrs2 := h cNoDimensionAttrs2

/-! ### 6. 去掉证据 -/

structure LinkNoEvidence where
  tokenId : Int
  tagId : String
  deriving DecidableEq, Repr

structure DatabaseNoEvidence where
  dimensions : List DimensionRow
  tags : List TagRow
  tokens : List TokenRow
  links : List LinkNoEvidence
  deriving DecidableEq, Repr

def encodeNoEvidence (c : Classification) : DatabaseNoEvidence where
  dimensions := List.map DimensionSpec.toRow c.dimensions
  tags := List.map TagSpec.toRow c.tags
  tokens := List.map TokenSpec.toRow c.tokens
  links := List.map (fun l => ⟨l.tokenId, l.tagId⟩) c.links

def cNoEvidence1 : Classification :=
  ⟨[dimA, dimB], [tagA none, tagB], [tok], [linkA [ev1]]⟩

def cNoEvidence2 : Classification :=
  ⟨[dimA, dimB], [tagA none, tagB], [tok], [linkA [ev2]]⟩

theorem noEvidence_counterexample :
    cNoEvidence1 ≠ cNoEvidence2 ∧
      encodeNoEvidence cNoEvidence1 = encodeNoEvidence cNoEvidence2 := by
  constructor
  · decide
  · rfl

theorem evidence_necessary :
    ¬ ∃ decodeNoEvidence : DatabaseNoEvidence → Classification,
        Function.LeftInverse decodeNoEvidence encodeNoEvidence := by
  rintro ⟨decodeNoEvidence, h⟩
  obtain ⟨hne, heq⟩ := noEvidence_counterexample
  apply hne
  calc
    cNoEvidence1 = decodeNoEvidence (encodeNoEvidence cNoEvidence1) := (h cNoEvidence1).symm
    _ = decodeNoEvidence (encodeNoEvidence cNoEvidence2) := by rw [heq]
    _ = cNoEvidence2 := h cNoEvidence2

/-! ## 汇总 -/

/-- 完整四表结构是存储分类关系的充分必要条件：
    双射保证充分，逐项反例保证必要。 -/
theorem storage_structure_characterization :
    (Function.Injective encode ∧ Function.Surjective encode) ∧
    (¬ ∃ d, Function.LeftInverse d encodeNoParent) ∧
    (¬ ∃ d, Function.LeftInverse d encodeNoDimension) ∧
    (¬ ∃ d, Function.LeftInverse d encodeNoLinks) ∧
    (¬ ∃ d, Function.LeftInverse d encodeNoTokenAttrs) ∧
    (¬ ∃ d, Function.LeftInverse d encodeNoDimensionAttrs) ∧
    (¬ ∃ d, Function.LeftInverse d encodeNoEvidence) :=
  ⟨encode_bijective, parent_column_necessary, dimension_column_necessary,
   link_table_necessary, token_table_necessary, dimension_table_necessary,
   evidence_necessary⟩

end ClassificationStorage
