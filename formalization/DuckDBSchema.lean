/-
  DuckDB v1 三表结构形式化。

  v2 实际表结构见 analysis/schema-v2.sql，由 analysis/check_schema.py 检查；
  本文件保留为表形状的基线证明。

  对应：
  - analysis/build_token_tags.py 中的 v1 SCHEMA；
  - analysis/tag-catalog.sql 中的 v1 tag_definitions 定义。

  这里证明的是“表结构形式”：列、类型、可空性、主键、唯一键、
  外键关系和由此导出的行级唯一性。数据内容是否满足语义标签约束
  由 analysis/check_schema.py 检查。
-/
import Std

namespace DuckDBSchema

/-! ## 表结构 -/

inductive ColumnType where
  | integer
  | boolean
  | varchar
  | blob
  | varcharArray
  | reviewArray
  | evidenceArray
  deriving DecidableEq, Repr

structure Column where
  name : String
  type : ColumnType
  nullable : Bool
  default : Option String := none
  deriving DecidableEq, Repr

structure Table where
  name : String
  columns : List Column
  primaryKey : List String
  uniqueKeys : List (List String) := []
  deriving DecidableEq, Repr

def tokensTable : Table where
  name := "tokens"
  columns := [
    ⟨"token_id", .integer, false, none⟩,
    ⟨"source_rank", .integer, true, none⟩,
    ⟨"source_revision", .varchar, false, none⟩,
    ⟨"token_bytes", .blob, true, none⟩,
    ⟨"token_text", .varchar, true, none⟩,
    ⟨"character_classes", .varcharArray, false, none⟩,
    ⟨"reviews", .reviewArray, false, some "[]"⟩
  ]
  primaryKey := ["token_id"]
  uniqueKeys := [["source_rank"]]

def tagDefinitionsTable : Table where
  name := "tag_definitions"
  columns := [
    ⟨"tag_id", .varchar, false, none⟩,
    ⟨"label_zh", .varchar, false, none⟩,
    ⟨"dimension", .varchar, false, none⟩,
    ⟨"parent_tag_id", .varchar, true, none⟩,
    ⟨"assignable", .boolean, false, none⟩,
    ⟨"definition", .varchar, false, none⟩,
    ⟨"definition_version", .integer, false, some "1"⟩
  ]
  primaryKey := ["tag_id"]

def tokenTagsTable : Table where
  name := "token_tags"
  columns := [
    ⟨"token_id", .integer, false, none⟩,
    ⟨"tag_id", .varchar, false, none⟩,
    ⟨"evidence", .evidenceArray, false, some "[]"⟩
  ]
  primaryKey := ["token_id", "tag_id"]

def schema : List Table := [tokensTable, tagDefinitionsTable, tokenTagsTable]

structure View where
  name : String
  columns : List String
  deriving DecidableEq, Repr

def views : List View := [
  ⟨"tag_coverage", [
    "tag_id", "label_zh", "dimension", "parent_tag_id", "assignable",
    "definition", "definition_version", "direct_tokens", "expanded_tokens"
  ]⟩,
  ⟨"token_dimension_assessment", ["token_id", "source_rank", "dimension", "tag_count", "status"]⟩
]

/-! ## 表结构定理 -/

theorem schema_names : List.map Table.name schema =
    ["tokens", "tag_definitions", "token_tags"] := rfl

theorem view_names : List.map View.name views =
    ["tag_coverage", "token_dimension_assessment"] := rfl

theorem tokens_columns : List.map Column.name tokensTable.columns =
    ["token_id", "source_rank", "source_revision", "token_bytes", "token_text",
     "character_classes", "reviews"] := rfl

theorem tag_definitions_columns : List.map Column.name tagDefinitionsTable.columns =
    ["tag_id", "label_zh", "dimension", "parent_tag_id", "assignable",
     "definition", "definition_version"] := rfl

theorem token_tags_columns : List.map Column.name tokenTagsTable.columns =
    ["token_id", "tag_id", "evidence"] := rfl

theorem tokens_column_types : List.map Column.type tokensTable.columns =
    [.integer, .integer, .varchar, .blob, .varchar, .varcharArray, .reviewArray] := rfl

theorem tag_definitions_column_types : List.map Column.type tagDefinitionsTable.columns =
    [.varchar, .varchar, .varchar, .varchar, .boolean, .varchar, .integer] := rfl

theorem token_tags_column_types : List.map Column.type tokenTagsTable.columns =
    [.integer, .varchar, .evidenceArray] := rfl

theorem tokens_nullability : List.map Column.nullable tokensTable.columns =
    [false, true, false, true, true, false, false] := rfl

theorem tag_definitions_nullability : List.map Column.nullable tagDefinitionsTable.columns =
    [false, false, false, true, false, false, false] := rfl

theorem token_tags_nullability : List.map Column.nullable tokenTagsTable.columns =
    [false, false, false] := rfl

theorem tokens_primary_key : tokensTable.primaryKey = ["token_id"] := rfl

theorem tag_definitions_primary_key : tagDefinitionsTable.primaryKey = ["tag_id"] := rfl

theorem token_tags_primary_key : tokenTagsTable.primaryKey = ["token_id", "tag_id"] := rfl

theorem tokens_unique_source_rank : tokensTable.uniqueKeys = [["source_rank"]] := rfl

theorem tokens_token_id_not_null :
    (tokensTable.columns.find? (fun c => c.name == "token_id")).map Column.nullable =
      some false := rfl

theorem tokens_character_classes_not_null :
    (tokensTable.columns.find? (fun c => c.name == "character_classes")).map Column.nullable =
      some false := rfl

theorem tokens_reviews_not_null :
    (tokensTable.columns.find? (fun c => c.name == "reviews")).map Column.nullable =
      some false := rfl

theorem tag_definitions_tag_id_not_null :
    (tagDefinitionsTable.columns.find? (fun c => c.name == "tag_id")).map Column.nullable =
      some false := rfl

theorem token_tags_token_id_not_null :
    (tokenTagsTable.columns.find? (fun c => c.name == "token_id")).map Column.nullable =
      some false := rfl

theorem token_tags_tag_id_not_null :
    (tokenTagsTable.columns.find? (fun c => c.name == "tag_id")).map Column.nullable =
      some false := rfl

theorem token_tags_evidence_not_null :
    (tokenTagsTable.columns.find? (fun c => c.name == "evidence")).map Column.nullable =
      some false := rfl

/-! ## 行与实例 -/

structure Review where
  scope : String
  status : String
  reason : Option String
  deriving DecidableEq, Repr

structure Evidence where
  source_id : String
  source : Option String
  locator : Option String
  method : String
  details : String
  deriving DecidableEq, Repr

structure TokenRow where
  token_id : Int
  source_rank : Option Int
  source_revision : String
  token_bytes : Option (List UInt8)
  token_text : Option String
  character_classes : List String
  reviews : List Review
  deriving DecidableEq, Repr

structure TagDefinitionRow where
  tag_id : String
  label_zh : String
  dimension : String
  parent_tag_id : Option String
  assignable : Bool
  definition : String
  definition_version : Int
  deriving DecidableEq, Repr

structure TokenTagRow where
  token_id : Int
  tag_id : String
  evidence : List Evidence
  deriving DecidableEq, Repr

structure Database where
  tokens : List TokenRow
  tagDefinitions : List TagDefinitionRow
  tokenTags : List TokenTagRow

/-! ## 约束谓词 -/

def UniqueBy {α β : Type} (key : α → β) (xs : List α) : Prop :=
  ∀ a, a ∈ xs → ∀ b, b ∈ xs → key a = key b → a = b

/-- 仅约束非空键；多个 `none` 不冲突，对应 SQL 的 `UNIQUE` 允许 NULL。 -/
def UniqueOnSome {α β : Type} (key : α → Option β) (xs : List α) : Prop :=
  ∀ a, a ∈ xs → ∀ b, b ∈ xs → key a = key b → key a ≠ none → a = b

def tokenFk (db : Database) : Prop :=
  ∀ r, r ∈ db.tokenTags → ∃ t, t ∈ db.tokens ∧ t.token_id = r.token_id

def tagFk (db : Database) : Prop :=
  ∀ r, r ∈ db.tokenTags → ∃ d, d ∈ db.tagDefinitions ∧ d.tag_id = r.tag_id

/-- 与 DDL 和校验脚本对应的结构约束。 -/
structure WellFormed (db : Database) : Prop where
  tokens_pk : UniqueBy TokenRow.token_id db.tokens
  tag_definitions_pk : UniqueBy TagDefinitionRow.tag_id db.tagDefinitions
  token_tags_pk : UniqueBy (fun r => (r.token_id, r.tag_id)) db.tokenTags
  source_rank_unique : UniqueOnSome TokenRow.source_rank db.tokens
  token_fk : tokenFk db
  tag_fk : tagFk db

/-! ## 由表结构导出的性质 -/

theorem no_duplicate_token (db : Database) (h : WellFormed db) :
    ∀ a, a ∈ db.tokens → ∀ b, b ∈ db.tokens →
      a.token_id = b.token_id → a = b :=
  h.tokens_pk

theorem no_duplicate_tag_definition (db : Database) (h : WellFormed db) :
    ∀ a, a ∈ db.tagDefinitions → ∀ b, b ∈ db.tagDefinitions →
      a.tag_id = b.tag_id → a = b :=
  h.tag_definitions_pk

theorem no_duplicate_token_tag (db : Database) (h : WellFormed db)
    (a b : TokenTagRow) (ha : a ∈ db.tokenTags) (hb : b ∈ db.tokenTags)
    (hid : a.token_id = b.token_id) (htag : a.tag_id = b.tag_id) : a = b := by
  apply h.token_tags_pk a ha b hb
  simp [hid, htag]

theorem source_rank_unique (db : Database) (h : WellFormed db)
    (a b : TokenRow) (ha : a ∈ db.tokens) (hb : b ∈ db.tokens)
    (hkey : a.source_rank = b.source_rank) (hsome : a.source_rank ≠ none) : a = b :=
  h.source_rank_unique a ha b hb hkey hsome

theorem link_has_token (db : Database) (h : WellFormed db)
    (r : TokenTagRow) (hr : r ∈ db.tokenTags) :
    ∃ t, t ∈ db.tokens ∧ t.token_id = r.token_id :=
  h.token_fk r hr

theorem link_has_tag (db : Database) (h : WellFormed db)
    (r : TokenTagRow) (hr : r ∈ db.tokenTags) :
    ∃ d, d ∈ db.tagDefinitions ∧ d.tag_id = r.tag_id :=
  h.tag_fk r hr

/-- 结构约束排除悬空的打标关系。 -/
theorem no_dangling_link (db : Database) (h : WellFormed db) :
    ¬ ∃ r, r ∈ db.tokenTags ∧
      (¬ ∃ t, t ∈ db.tokens ∧ t.token_id = r.token_id) := by
  intro hd
  obtain ⟨r, hr, hmiss⟩ := hd
  obtain ⟨t, ht, htid⟩ := link_has_token db h r hr
  exact hmiss ⟨t, ht, htid⟩

end DuckDBSchema
