"""UTF-8 decoding state, incremental decoder, and generation constraints."""

from __future__ import annotations

import codecs
from typing import Iterable, Sequence

from .units import (
    BYTE_COUNT,
    CONTROL_BASE,
    NUM_EVENTS,
    ControlEvent,
    EventNotAllowedError,
    normalize_allowed_events,
)


def _expected_len(lead: int) -> int | None:
    if 0 <= lead <= 0x7F:
        return 1
    if 0xC2 <= lead <= 0xDF:
        return 2
    if 0xE0 <= lead <= 0xEF:
        return 3
    if 0xF0 <= lead <= 0xF4:
        return 4
    return None


class UTF8State:
    """Byte-level UTF-8 validity state machine for next-byte constraints."""

    def __init__(self) -> None:
        self._pending = bytearray()

    @property
    def pending(self) -> bytes:
        return bytes(self._pending)

    @property
    def is_complete(self) -> bool:
        return not self._pending

    def reset(self) -> None:
        self._pending.clear()

    def valid_next_bytes(self) -> frozenset[int]:
        if not self._pending:
            allowed = set(range(0x80))
            allowed.update(range(0xC2, 0xE0))
            allowed.update(range(0xE0, 0xF0))
            allowed.update(range(0xF0, 0xF5))
            return frozenset(allowed)

        lead = self._pending[0]
        offset = len(self._pending)
        if 0xC2 <= lead <= 0xDF:
            return frozenset(range(0x80, 0xC0))
        if lead == 0xE0:
            return frozenset(
                range(0xA0, 0xC0) if offset == 1 else range(0x80, 0xC0)
            )
        if lead == 0xED:
            return frozenset(
                range(0x80, 0xA0) if offset == 1 else range(0x80, 0xC0)
            )
        if 0xE0 <= lead <= 0xEF:
            return frozenset(range(0x80, 0xC0))
        if lead == 0xF0:
            return frozenset(
                range(0x90, 0xC0) if offset == 1 else range(0x80, 0xC0)
            )
        if lead == 0xF4:
            return frozenset(
                range(0x80, 0x90) if offset == 1 else range(0x80, 0xC0)
            )
        if 0xF0 <= lead <= 0xF4:
            return frozenset(range(0x80, 0xC0))
        return frozenset()

    def is_valid_next(self, byte: int) -> bool:
        return byte in self.valid_next_bytes()

    def feed(self, byte: int) -> bool:
        """Consume one byte; return True when a complete scalar was emitted."""
        if not 0 <= byte <= 0xFF:
            raise ValueError(f"byte out of range: {byte}")
        if not self._pending:
            expected = _expected_len(byte)
            if expected is None:
                raise ValueError(f"invalid UTF-8 leading byte: 0x{byte:02X}")
            if expected == 1:
                return True
            self._pending.append(byte)
            return False

        if byte not in self.valid_next_bytes():
            raise ValueError(
                f"invalid UTF-8 continuation 0x{byte:02X} after {self.pending.hex()}"
            )
        self._pending.append(byte)
        expected = _expected_len(self._pending[0])
        if expected is not None and len(self._pending) == expected:
            self._pending.clear()
            return True
        return False


class IncrementalDecoder:
    """Streaming typed-ID decoder with UTF-8 buffering across calls."""

    def __init__(
        self,
        tokenizer,
        *,
        skip_special_tokens: bool = True,
        errors: str = "replace",
    ) -> None:
        self.tokenizer = tokenizer
        self.skip_special_tokens = skip_special_tokens
        self.errors = errors
        self._decoder = codecs.getincrementaldecoder("utf-8")(errors=errors)

    def _reset_utf8(self) -> None:
        self._decoder = codecs.getincrementaldecoder("utf-8")(errors=self.errors)

    def _flush_utf8(self) -> str:
        text = self._decoder.decode(b"", final=True)
        self._reset_utf8()
        return text

    def feed(self, token_ids: Iterable[int]) -> str:
        out: list[str] = []
        for raw_id in token_ids:
            token_id = int(raw_id)
            if 0 <= token_id < BYTE_COUNT:
                out.append(self._decoder.decode(bytes((token_id,)), final=False))
                continue
            if token_id < CONTROL_BASE + NUM_EVENTS:
                event = ControlEvent(token_id - CONTROL_BASE)
                out.append(self._flush_utf8())
                if not self.skip_special_tokens:
                    out.append(self.tokenizer.wire.event_bytes(event).decode("utf-8"))
                continue
            raise ValueError(f"not a text unit id: {token_id}")
        return "".join(out)

    def finish(self) -> str:
        return self._flush_utf8()

    def reset(self) -> None:
        self._reset_utf8()


class GenerationConstraint:
    """Next-token mask/state for UTF-8 validity and allowed control events."""

    def __init__(
        self,
        *,
        allowed_events: Iterable[ControlEvent] | None = None,
        allow_events: bool = True,
    ) -> None:
        self.allow_events = allow_events
        self.allowed_events = (
            normalize_allowed_events(allowed_events) if allow_events else frozenset()
        )
        self.utf8 = UTF8State()
        self.last_event: ControlEvent | None = None

    @classmethod
    def from_prefix(
        cls,
        prefix_ids: Sequence[int],
        *,
        allowed_events: Iterable[ControlEvent] | None = None,
        allow_events: bool = True,
    ) -> "GenerationConstraint":
        constraint = cls(allowed_events=allowed_events, allow_events=allow_events)
        for raw_id in prefix_ids:
            token_id = int(raw_id)
            if 0 <= token_id < BYTE_COUNT:
                constraint.utf8.feed(token_id)
                continue
            if token_id < CONTROL_BASE + NUM_EVENTS:
                if not constraint.utf8.is_complete:
                    raise ValueError(
                        f"prefix has control token {token_id} inside an incomplete UTF-8 sequence"
                    )
                # History may contain role/tool events outside the future
                # generation whitelist; only future observe() enforces it.
                constraint.last_event = ControlEvent(token_id - CONTROL_BASE)
                continue
            raise ValueError(f"not a text unit id: {token_id}")
        return constraint

    def allowed_ids(self) -> list[int]:
        allowed = set(self.utf8.valid_next_bytes())
        if self.allow_events and self.utf8.is_complete:
            allowed.update(CONTROL_BASE + int(event) for event in self.allowed_events)
        return sorted(allowed)

    def is_allowed(self, token_id: int) -> bool:
        return token_id in self.allowed_ids()

    def observe(self, token_id: int) -> None:
        if 0 <= token_id < BYTE_COUNT:
            self.utf8.feed(token_id)
            return
        if token_id < CONTROL_BASE + NUM_EVENTS:
            if not self.utf8.is_complete:
                raise ValueError(
                    f"control token {token_id} inside incomplete UTF-8 sequence"
                )
            event = ControlEvent(token_id - CONTROL_BASE)
            if not self.allow_events or event not in self.allowed_events:
                raise EventNotAllowedError(
                    f"control event {event.name} is not allowed"
                )
            self.last_event = event
            return
        raise ValueError(f"not a text unit id: {token_id}")