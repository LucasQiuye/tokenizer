"""Typed UTF-8 byte tokenizer.

Text content is represented as UTF-8 bytes (IDs 0..255). Semantic control
events occupy IDs 256..265; their external marker spellings are handled by
``WireAdapter`` and never become semantic IDs. The tokenizer supports both
structured encoding (injection-safe) and wire encode/decode for compatibility
with existing chat templates.
"""

from __future__ import annotations

from typing import Any, Iterable, Sequence

from .runtime import GenerationConstraint, IncrementalDecoder
from .units import (
    BYTE_COUNT,
    CONTROL_BASE,
    NUM_EVENTS,
    TEXT_VOCAB_SIZE,
    ControlEvent,
    ControlUnit,
    ContentUnit,
    EventNotAllowedError,
    Role,
    TypedUnit,
    WireAdapter,
    encode_content,
    encode_fim_units,
    encode_tool_units,
    normalize_allowed_events,
    parse_fim_units,
    parse_messages as parse_wire_messages,
    parse_tool_call as parse_wire_tool_call,
    template_messages,
    text_id_to_unit,
    text_unit_id,
    text_unit_ids,
    validate_units_events,
)


def _coerce_ids(token_ids) -> list[int]:
    if hasattr(token_ids, "dim") and token_ids.dim() > 1:
        token_ids = token_ids[0]
    if hasattr(token_ids, "tolist"):
        token_ids = token_ids.tolist()
    return [int(token_id) for token_id in token_ids]


class TypedTokenizer:
    """Complete typed byte tokenizer with structured and wire APIs."""

    # One subword token typically covers >1 byte/char; align generation budgets
    # for byte-level models at the harness layer instead of changing model code.
    byte_level: bool = True
    output_token_scale: float = 2.0

    def __init__(
        self,
        adapter: WireAdapter | None = None,
        allowed_events: Iterable[ControlEvent] | None = None,
    ) -> None:
        self.wire = adapter or WireAdapter()
        self._allowed_events = normalize_allowed_events(allowed_events)
        self._bos_token_id = text_unit_id(
            ControlUnit(ControlEvent.ROLE_START_USER)
        )
        self._eos_token_id = text_unit_id(ControlUnit(ControlEvent.TURN_END))
        # Padding uses the turn-end control; padding positions are label-masked.
        self._pad_token_id = self._eos_token_id

    # ------------------------------------------------------------------ #
    # Event / ID helpers
    # ------------------------------------------------------------------ #
    @property
    def allowed_events(self) -> frozenset[ControlEvent]:
        return self._allowed_events

    def _resolve_allowed(
        self, allowed_events: Iterable[ControlEvent] | None
    ) -> frozenset[ControlEvent]:
        if allowed_events is None:
            return self._allowed_events
        return normalize_allowed_events(allowed_events)

    @staticmethod
    def event_id(event: ControlEvent) -> int:
        return CONTROL_BASE + int(event)

    @staticmethod
    def id_to_unit(token_id: int) -> TypedUnit:
        return text_id_to_unit(int(token_id))

    # ------------------------------------------------------------------ #
    # Encoding
    # ------------------------------------------------------------------ #
    def encode_content(self, text: str) -> list[int]:
        """Encode raw text as UTF-8 content bytes only (no marker parsing)."""
        return [unit.byte for unit in encode_content(text)]

    def encode_content_batch(self, texts: Iterable[str]) -> list[list[int]]:
        return [self.encode_content(text) for text in texts]

    def encode_wire(
        self,
        text: str,
        *,
        allowed_events: Iterable[ControlEvent] | None = None,
    ) -> list[int]:
        """Parse external wire markers in text and encode as typed unit IDs."""
        units = self.wire.parse_text(
            text, allowed_events=self._resolve_allowed(allowed_events)
        )
        return text_unit_ids(units)

    def encode(
        self,
        text: str,
        add_special_tokens: bool = False,
        *,
        parse_events: bool = True,
        allowed_events: Iterable[ControlEvent] | None = None,
    ) -> list[int]:
        """Encode one string.

        ``parse_events=True`` recognizes configured wire markers (needed for
        legacy template strings). Pass ``False`` or use ``encode_content`` for
        untrusted content that must never become control events.
        """
        if parse_events:
            ids = self.encode_wire(text, allowed_events=allowed_events)
        else:
            ids = self.encode_content(text)
        if add_special_tokens:
            ids = [self._bos_token_id] + ids + [self._eos_token_id]
        return ids

    def encode_batch(
        self,
        texts: Iterable[str],
        add_special_tokens: bool = False,
        *,
        parse_events: bool = False,
        allowed_events: Iterable[ControlEvent] | None = None,
    ) -> list[list[int]]:
        """Encode a batch without padding; defaults to raw content only."""
        return [
            self.encode(
                text,
                add_special_tokens=add_special_tokens,
                parse_events=parse_events,
                allowed_events=allowed_events,
            )
            for text in texts
        ]

    def encode_messages(
        self,
        messages: Iterable[tuple[Role, str | bytes] | dict],
        *,
        add_special_tokens: bool = False,
        allowed_events: Iterable[ControlEvent] | None = None,
    ) -> list[int]:
        """Structured chat encoding: controls emitted by template, never scanned."""
        units = template_messages(messages)
        allowed = self._resolve_allowed(allowed_events)
        validate_units_events(units, allowed)
        ids = text_unit_ids(units)
        if add_special_tokens:
            ids = [self._bos_token_id] + ids + [self._eos_token_id]
        return ids

    def encode_tool_call(
        self,
        payload: str | bytes,
        *,
        allowed_events: Iterable[ControlEvent] | None = None,
    ) -> list[int]:
        units = encode_tool_units(payload)
        validate_units_events(units, self._resolve_allowed(allowed_events))
        return text_unit_ids(units)

    def encode_fim(
        self,
        prefix: str | bytes,
        middle: str | bytes,
        suffix: str | bytes,
        *,
        allowed_events: Iterable[ControlEvent] | None = None,
    ) -> list[int]:
        units = encode_fim_units(prefix, middle, suffix)
        validate_units_events(units, self._resolve_allowed(allowed_events))
        return text_unit_ids(units)

    # ------------------------------------------------------------------ #
    # Wire parsing
    # ------------------------------------------------------------------ #
    def parse_wire(
        self,
        data: str | bytes,
        *,
        allowed_events: Iterable[ControlEvent] | None = None,
    ) -> list[TypedUnit]:
        return self.wire.parse(
            data, allowed_events=self._resolve_allowed(allowed_events)
        )

    def parse_wire_ids(
        self,
        data: str | bytes,
        *,
        allowed_events: Iterable[ControlEvent] | None = None,
    ) -> list[int]:
        return text_unit_ids(self.parse_wire(data, allowed_events=allowed_events))

    def parse_messages(
        self,
        text: str,
        *,
        allowed_events: Iterable[ControlEvent] | None = None,
    ) -> list[tuple[Role, str]]:
        return parse_wire_messages(
            text, adapter=self.wire, allowed_events=self._resolve_allowed(allowed_events)
        )

    def parse_tool_call(
        self,
        text: str,
        *,
        allowed_events: Iterable[ControlEvent] | None = None,
    ) -> str:
        return parse_wire_tool_call(
            text, adapter=self.wire, allowed_events=self._resolve_allowed(allowed_events)
        )

    def parse_fim(
        self,
        text: str,
        *,
        allowed_events: Iterable[ControlEvent] | None = None,
    ) -> tuple[str, str, str]:
        units = self.parse_wire(text, allowed_events=allowed_events)
        return parse_fim_units(units)

    # ------------------------------------------------------------------ #
    # Decoding
    # ------------------------------------------------------------------ #
    def decode(
        self,
        token_ids,
        skip_special_tokens: bool = True,
        errors: str = "replace",
    ) -> str:
        """Decode typed IDs back to text.

        With ``skip_special_tokens=False`` control events render their wire
        marker bytes, giving an exact inverse of ``encode(parse_events=True)``
        for canonical wire streams. Content bytes are UTF-8 decoded with
        ``errors`` (default ``replace``).
        """
        ids = _coerce_ids(token_ids)
        if not skip_special_tokens:
            units = [text_id_to_unit(token_id) for token_id in ids]
            try:
                raw = self.wire.render_bytes(units)
            except ValueError as exc:
                raise ValueError(f"cannot render non-text unit: {exc}") from exc
            return raw.decode("utf-8", errors=errors)

        content = bytearray()
        for token_id in ids:
            unit = text_id_to_unit(token_id)
            if isinstance(unit, ContentUnit):
                content.append(unit.byte)
            elif isinstance(unit, ControlUnit):
                continue
            else:  # pragma: no cover - typed union; modality rejected by helper
                raise ValueError("modality units are not text tokens")
        return bytes(content).decode("utf-8", errors=errors)

    def decode_wire(self, token_ids, errors: str = "replace") -> str:
        """Decode including external control markers (``skip_special_tokens=False``)."""
        return self.decode(token_ids, skip_special_tokens=False, errors=errors)

    def decode_single_token_bytes(self, token_id: int) -> bytes:
        unit = text_id_to_unit(int(token_id))
        if isinstance(unit, ContentUnit):
            return bytes((unit.byte,))
        if isinstance(unit, ControlUnit):
            return self.wire.event_bytes(unit.event)
        raise ValueError("modality units are not text tokens")

    def incremental_decoder(
        self,
        *,
        skip_special_tokens: bool = True,
        errors: str = "replace",
    ) -> IncrementalDecoder:
        return IncrementalDecoder(
            self, skip_special_tokens=skip_special_tokens, errors=errors
        )

    # ------------------------------------------------------------------ #
    # Generation constraints
    # ------------------------------------------------------------------ #
    def generation_constraint(
        self,
        prefix_ids: Sequence[int] | None = None,
        *,
        allowed_events: Iterable[ControlEvent] | None = None,
        allow_events: bool = True,
    ) -> GenerationConstraint:
        allowed = self._resolve_allowed(allowed_events)
        if prefix_ids is None:
            return GenerationConstraint(
                allowed_events=allowed, allow_events=allow_events
            )
        return GenerationConstraint.from_prefix(
            prefix_ids, allowed_events=allowed, allow_events=allow_events
        )

    def allowed_next_ids(
        self,
        prefix_ids: Sequence[int],
        *,
        allowed_events: Iterable[ControlEvent] | None = None,
        allow_events: bool = True,
    ) -> list[int]:
        return self.generation_constraint(
            prefix_ids,
            allowed_events=allowed_events,
            allow_events=allow_events,
        ).allowed_ids()

    def allowed_next_mask(
        self,
        prefix_ids: Sequence[int],
        *,
        allowed_events: Iterable[ControlEvent] | None = None,
        allow_events: bool = True,
    ) -> list[bool]:
        allowed = set(
            self.allowed_next_ids(
                prefix_ids,
                allowed_events=allowed_events,
                allow_events=allow_events,
            )
        )
        return [token_id in allowed for token_id in range(self.vocab_size)]

    def constrain_logits(
        self,
        logits: Any,
        constraint: GenerationConstraint,
    ) -> Any:
        """Mask disallowed next IDs to -inf using a live GenerationConstraint."""
        import torch

        width = logits.shape[-1]
        if width != self.vocab_size:
            raise ValueError(
                f"logits last dim {width} does not match tokenizer vocab {self.vocab_size}"
            )
        allowed = constraint.allowed_ids()
        mask = torch.zeros(width, dtype=torch.bool, device=logits.device)
        if allowed:
            mask[torch.tensor(allowed, dtype=torch.long, device=logits.device)] = True
        return logits.masked_fill(~mask, float("-inf"))

    @property
    def bos_token_id(self) -> int:
        return self._bos_token_id

    @property
    def eos_token_id(self) -> int:
        return self._eos_token_id

    @property
    def pad_token_id(self) -> int:
        return self._pad_token_id

    @property
    def vocab_size(self) -> int:
        return TEXT_VOCAB_SIZE

    @property
    def max_token_value(self) -> int:
        return self.vocab_size - 1


if __name__ == "__main__":
    tokenizer = TypedTokenizer()
    text = "Hello, 你好! <|im_start|>user\nliteral"
    ids = tokenizer.encode_content(text)
    print("Content IDs:", ids[:20], "...")
    print("Decoded Text:", tokenizer.decode(ids))
    print("Vocabulary Size:", tokenizer.vocab_size)
    print("Special IDs:", tokenizer.bos_token_id, tokenizer.eos_token_id, tokenizer.pad_token_id)