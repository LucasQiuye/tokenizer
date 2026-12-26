/-
  Typed input/output structure for the byte-level LM.

  Formalizes the first-principles abstraction in `design/byte-level-lm.md` §3.1:
  - sequence units have disjoint tags: Content(byte), Control(event), Modality(slot);
  - content bytes are exactly 0..255;
  - control events are a small closed semantic set, independent of wire-format strings;
  - text units (content/control) have a canonical disjoint numeric encoding with range
    0..255 for content and >=256 for control;
  - hierarchical next-symbol decisions (continue-content vs emit-event) are disjoint
    and bijective to NextSymbol.

  Wire-format strings (e.g. `<|im_start|>`) are deliberately absent from this model:
  they belong to the external serializer and do not affect these invariants.
-/
import Std

namespace TypedUnitEncoding

/-- Semantic role metadata, kept separate from text bytes. -/
inductive Role where
  | system
  | user
  | assistant
  | tool
  deriving DecidableEq, Repr

/-- The closed semantic control-event alphabet used by the typed-unit model. -/
inductive ControlEvent where
  | turnEnd
  | roleStartSystem
  | roleStartUser
  | roleStartAssistant
  | roleStartTool
  | toolStart
  | toolEnd
  | fimPrefix
  | fimMiddle
  | fimSuffix
  deriving DecidableEq, Repr

/-- Map a role to its semantic start event; roles are metadata, not text bytes. -/
def roleStartEvent : Role → ControlEvent
  | .system => .roleStartSystem
  | .user => .roleStartUser
  | .assistant => .roleStartAssistant
  | .tool => .roleStartTool

/-- Semantic event codes.  Content bytes occupy 0..255; control events start at 256. -/
def eventCode : ControlEvent → Nat
  | .turnEnd => 0
  | .roleStartSystem => 1
  | .roleStartUser => 2
  | .roleStartAssistant => 3
  | .roleStartTool => 4
  | .toolStart => 5
  | .toolEnd => 6
  | .fimPrefix => 7
  | .fimMiddle => 8
  | .fimSuffix => 9

/-- Typed sequence units: content bytes, control events, and modality slots are disjoint. -/
inductive Unit where
  | content (b : Fin 256)
  | control (e : ControlEvent)
  | modality (slot : Nat)
  deriving DecidableEq, Repr

/-- Kind tag attached to each unit. -/
inductive Kind where
  | content
  | control
  | modality
  deriving DecidableEq, Repr

def Unit.kind : Unit → Kind
  | .content _ => .content
  | .control _ => .control
  | .modality _ => .modality

/-- Text-only units (what a text byte-level LM consumes).  Modality slots are not text. -/
inductive TextUnit where
  | content (b : Fin 256)
  | control (e : ControlEvent)
  deriving DecidableEq, Repr

def Unit.toText? : Unit → Option TextUnit
  | .content b => some (.content b)
  | .control e => some (.control e)
  | .modality _ => none

/-- Canonical disjoint encoding for text units. -/
def textCode : TextUnit → Nat
  | .content b => b.val
  | .control e => 256 + eventCode e

/-- Decode an event code back to a semantic event. -/
def eventOfCode : Nat → Option ControlEvent
  | 0 => some .turnEnd
  | 1 => some .roleStartSystem
  | 2 => some .roleStartUser
  | 3 => some .roleStartAssistant
  | 4 => some .roleStartTool
  | 5 => some .toolStart
  | 6 => some .toolEnd
  | 7 => some .fimPrefix
  | 8 => some .fimMiddle
  | 9 => some .fimSuffix
  | _ => none

/-- Decode a canonical text-unit code. -/
def textOfCode (n : Nat) : Option TextUnit :=
  if h : n < 256 then
    some (.content ⟨n, h⟩)
  else
    match eventOfCode (n - 256) with
    | some e => some (.control e)
    | none => none

-- Basic disjointness of kinds.

theorem content_not_control (b : Fin 256) (e : ControlEvent) :
    Unit.content b ≠ Unit.control e := by
  intro h; cases h

theorem control_not_modality (e : ControlEvent) (s : Nat) :
    Unit.control e ≠ Unit.modality s := by
  intro h; cases h

theorem content_not_modality (b : Fin 256) (s : Nat) :
    Unit.content b ≠ Unit.modality s := by
  intro h; cases h

theorem content_kind_ne_control_kind (b : Fin 256) (e : ControlEvent) :
    (Unit.content b).kind ≠ (Unit.control e).kind := by
  simp [Unit.kind]

theorem modality_is_not_text (s : Nat) :
    (Unit.modality s).toText? = none := rfl

theorem content_is_text (b : Fin 256) :
    (Unit.content b).toText? = some (.content b) := rfl

theorem control_is_text (e : ControlEvent) :
    (Unit.control e).toText? = some (.control e) := rfl

-- Event-code properties.

theorem eventCode_injective : Function.Injective eventCode := by
  intro a b h
  cases a <;> cases b <;> simp [eventCode] at h ⊢

theorem eventCode_lt_10 : ∀ e : ControlEvent, eventCode e < 10 := by
  intro e
  cases e <;> decide

theorem eventOfCode_eventCode (e : ControlEvent) :
    eventOfCode (eventCode e) = some e := by
  cases e <;> rfl

-- Text-unit encoding properties.

theorem content_code_lt_256 (b : Fin 256) : textCode (.content b) < 256 := b.isLt

theorem control_code_ge_256 (e : ControlEvent) : 256 ≤ textCode (.control e) := by
  simp [textCode]

theorem textCode_injective : Function.Injective textCode := by
  intro a b h
  cases a with
  | content ba =>
      cases b with
      | content bb =>
          simp [textCode] at h
          apply congrArg TextUnit.content
          exact Fin.ext h
      | control e =>
          simp [textCode] at h
          omega
  | control ea =>
      cases b with
      | content bb =>
          simp [textCode] at h
          omega
      | control eb =>
          simp [textCode] at h
          have he : ea = eb := eventCode_injective (by omega)
          subst he
          rfl

theorem textOfCode_textCode (u : TextUnit) :
    textOfCode (textCode u) = some u := by
  cases u with
  | content b =>
      simp [textOfCode, textCode, b.isLt]
  | control e =>
      have hnot : ¬ (256 + eventCode e < 256) := by omega
      simp [textOfCode, textCode, hnot, eventOfCode_eventCode]

theorem textCode_roundtrip :
    (∀ u : TextUnit, textOfCode (textCode u) = some u) ∧
    (∀ b : Fin 256, textCode (.content b) < 256) ∧
    (∀ e : ControlEvent, 256 ≤ textCode (.control e)) ∧
    Function.Injective textCode :=
  ⟨textOfCode_textCode, content_code_lt_256, control_code_ge_256, textCode_injective⟩

-- Hierarchical next-symbol decision.

inductive NextSymbol where
  | content (b : Fin 256)
  | control (e : ControlEvent)
  deriving DecidableEq, Repr

inductive Decision where
  | continueContent (b : Fin 256)
  | emitEvent (e : ControlEvent)
  deriving DecidableEq, Repr

def Decision.toSymbol : Decision → NextSymbol
  | .continueContent b => .content b
  | .emitEvent e => .control e

def Decision.ofSymbol : NextSymbol → Decision
  | .content b => .continueContent b
  | .control e => .emitEvent e

theorem decision_symbol_roundtrip :
    (∀ d : Decision, Decision.ofSymbol (Decision.toSymbol d) = d) ∧
    (∀ s : NextSymbol, Decision.toSymbol (Decision.ofSymbol s) = s) := by
  constructor <;> intro x <;> cases x <;> rfl

theorem decision_tag_disjoint (b : Fin 256) (e : ControlEvent) :
    Decision.continueContent b ≠ Decision.emitEvent e := by
  intro h; cases h

theorem content_symbol_not_control_symbol (b : Fin 256) (e : ControlEvent) :
    NextSymbol.content b ≠ NextSymbol.control e := by
  intro h; cases h

/-- Full structural theorem summarized for the design document. -/
theorem typed_unit_structure :
    (∀ b : Fin 256, Unit.content b ≠ Unit.modality 0) ∧
    (∀ b : Fin 256, Unit.content b ≠ Unit.control .turnEnd) ∧
    (∀ w : TextUnit, textOfCode (textCode w) = some w) ∧
    (∀ d : Decision, Decision.ofSymbol (Decision.toSymbol d) = d) ∧
    (∀ e : ControlEvent, eventCode e < 10) ∧
    Function.Injective textCode := by
  refine ⟨?_, ?_, textOfCode_textCode, (decision_symbol_roundtrip).1,
          eventCode_lt_10, textCode_injective⟩
  · intro b; exact content_not_modality b 0
  · intro b; intro h; cases h

end TypedUnitEncoding