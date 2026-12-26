"""Typed byte-level units and the external wire adapter.

The model sees semantic units:
  Content(byte)  -> UTF-8 bytes 0..255
  Control(event) -> closed semantic event set (10 events)
  Modality(slot) -> separate input channel, not a text output unit

Wire spellings such as ``<|im_start|>user\n`` are protocol formatting kept in
``WireAdapter``. Structured callers emit controls directly; only wire parsing
and rendering inspect marker strings.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum, IntEnum
from typing import Iterable, Sequence

BYTE_COUNT = 256
CONTROL_BASE = BYTE_COUNT


class Role(Enum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


class ControlEvent(IntEnum):
    TURN_END = 0
    ROLE_START_SYSTEM = 1
    ROLE_START_USER = 2
    ROLE_START_ASSISTANT = 3
    ROLE_START_TOOL = 4
    TOOL_START = 5
    TOOL_END = 6
    FIM_PREFIX = 7
    FIM_MIDDLE = 8
    FIM_SUFFIX = 9


NUM_EVENTS = len(ControlEvent)
MODALITY_ID = CONTROL_BASE + NUM_EVENTS
TEXT_VOCAB_SIZE = CONTROL_BASE + NUM_EVENTS

_ROLE_TO_EVENT = {
    Role.SYSTEM: ControlEvent.ROLE_START_SYSTEM,
    Role.USER: ControlEvent.ROLE_START_USER,
    Role.ASSISTANT: ControlEvent.ROLE_START_ASSISTANT,
    Role.TOOL: ControlEvent.ROLE_START_TOOL,
}
_EVENT_TO_ROLE = {event: role for role, event in _ROLE_TO_EVENT.items()}


class EventNotAllowedError(ValueError):
    """Raised when a parsed or structured control event is outside the whitelist."""


def role_start_event(role: Role) -> ControlEvent:
    return _ROLE_TO_EVENT[role]


def role_from_event(event: ControlEvent) -> Role:
    try:
        return _EVENT_TO_ROLE[event]
    except KeyError as exc:
        raise ValueError(f"event {event.name} is not a role start") from exc


@dataclass(frozen=True)
class ContentUnit:
    byte: int

    def __post_init__(self) -> None:
        if not 0 <= self.byte < BYTE_COUNT:
            raise ValueError(f"content byte out of range: {self.byte}")


@dataclass(frozen=True)
class ControlUnit:
    event: ControlEvent


@dataclass(frozen=True)
class ModalityUnit:
    slot: int
    feature: tuple[float, ...] | None = None

    def __post_init__(self) -> None:
        if self.slot < 0:
            raise ValueError(f"negative modality slot: {self.slot}")


TypedUnit = ContentUnit | ControlUnit | ModalityUnit


def encode_content(text: str) -> list[ContentUnit]:
    """UTF-8 bytes are always Content; marker-looking text is never parsed."""
    return [ContentUnit(b) for b in text.encode("utf-8")]


def content_from_bytes(data: bytes) -> list[ContentUnit]:
    return [ContentUnit(b) for b in data]


def region_content(value: str | bytes) -> list[ContentUnit]:
    if isinstance(value, bytes):
        return content_from_bytes(value)
    return encode_content(value)


def template_messages(
    messages: Iterable[tuple[Role, str | bytes] | dict],
) -> list[TypedUnit]:
    """Build chat units from structured messages without scanning content."""
    units: list[TypedUnit] = []
    for message in messages:
        if isinstance(message, dict):
            role_value = message.get("role")
            content = message.get("content") or ""
            if isinstance(role_value, Role):
                role = role_value
            else:
                role = Role(str(role_value))
        else:
            role_value, content = message
            role = role_value if isinstance(role_value, Role) else Role(str(role_value))
        units.append(ControlUnit(role_start_event(role)))
        units.extend(region_content(content))
        units.append(ControlUnit(ControlEvent.TURN_END))
    return units


def encode_tool_units(payload: str | bytes) -> list[TypedUnit]:
    units: list[TypedUnit] = [ControlUnit(ControlEvent.TOOL_START)]
    units.extend(region_content(payload))
    units.append(ControlUnit(ControlEvent.TOOL_END))
    return units


def encode_fim_units(
    prefix: str | bytes, middle: str | bytes, suffix: str | bytes
) -> list[TypedUnit]:
    units: list[TypedUnit] = [ControlUnit(ControlEvent.FIM_PREFIX)]
    units.extend(region_content(prefix))
    units.append(ControlUnit(ControlEvent.FIM_MIDDLE))
    units.extend(region_content(middle))
    units.append(ControlUnit(ControlEvent.FIM_SUFFIX))
    units.extend(region_content(suffix))
    return units


def normalize_allowed_events(
    allowed_events: Iterable[ControlEvent] | None,
) -> frozenset[ControlEvent]:
    if allowed_events is None:
        return frozenset(ControlEvent)
    return frozenset(ControlEvent(int(event)) for event in allowed_events)


def validate_units_events(
    units: Iterable[TypedUnit],
    allowed_events: Iterable[ControlEvent] | None = None,
) -> None:
    allowed = normalize_allowed_events(allowed_events)
    for unit in units:
        if isinstance(unit, ControlUnit) and unit.event not in allowed:
            raise EventNotAllowedError(
                f"control event {unit.event.name} is not allowed"
            )


def unit_kind(u: TypedUnit) -> str:
    if isinstance(u, ContentUnit):
        return "content"
    if isinstance(u, ControlUnit):
        return "control"
    return "modality"


def text_unit_id(u: TypedUnit) -> int:
    """Canonical text-unit ID; modality is not a text unit."""
    if isinstance(u, ContentUnit):
        return u.byte
    if isinstance(u, ControlUnit):
        return CONTROL_BASE + int(u.event)
    raise ValueError("modality units require a separate feature channel")


def text_id_to_unit(unit_id: int) -> TypedUnit:
    if 0 <= unit_id < BYTE_COUNT:
        return ContentUnit(unit_id)
    event_id = unit_id - CONTROL_BASE
    if 0 <= event_id < NUM_EVENTS:
        return ControlUnit(ControlEvent(event_id))
    raise ValueError(f"not a text unit id: {unit_id}")


def text_unit_ids(units: Sequence[TypedUnit]) -> list[int]:
    return [text_unit_id(u) for u in units]


@dataclass(frozen=True)
class WireAdapter:
    """Deterministic protocol serialization/deserialization outside the weights."""

    role_markers: tuple[tuple[Role, bytes], ...] = (
        (Role.SYSTEM, b"<|im_start|>system\n"),
        (Role.USER, b"<|im_start|>user\n"),
        (Role.ASSISTANT, b"<|im_start|>assistant\n"),
        (Role.TOOL, b"<|im_start|>tool\n"),
    )
    turn_end_marker: bytes = b"<|im_end|>"
    tool_start_marker: bytes = b"<tool_call>"
    tool_end_marker: bytes = b"</tool_call>"
    fim_prefix_marker: bytes = b"<|fim_prefix|>"
    fim_middle_marker: bytes = b"<|fim_middle|>"
    fim_suffix_marker: bytes = b"<|fim_suffix|>"
    modality_marker: bytes = b"<|image_pad|>"

    def __post_init__(self) -> None:
        role_map = dict(self.role_markers)
        event_to_bytes = {
            ControlEvent.TURN_END: self.turn_end_marker,
            ControlEvent.ROLE_START_SYSTEM: role_map[Role.SYSTEM],
            ControlEvent.ROLE_START_USER: role_map[Role.USER],
            ControlEvent.ROLE_START_ASSISTANT: role_map[Role.ASSISTANT],
            ControlEvent.ROLE_START_TOOL: role_map[Role.TOOL],
            ControlEvent.TOOL_START: self.tool_start_marker,
            ControlEvent.TOOL_END: self.tool_end_marker,
            ControlEvent.FIM_PREFIX: self.fim_prefix_marker,
            ControlEvent.FIM_MIDDLE: self.fim_middle_marker,
            ControlEvent.FIM_SUFFIX: self.fim_suffix_marker,
        }
        object.__setattr__(self, "_event_to_bytes", event_to_bytes)
        marker_to_event = {
            marker: event for event, marker in event_to_bytes.items()
        }
        ordered = sorted(
            marker_to_event.items(), key=lambda item: (-len(item[0]), item[0])
        )
        object.__setattr__(self, "_marker_to_event", marker_to_event)
        if ordered:
            pattern = re.compile(
                b"|".join(re.escape(marker) for marker, _ in ordered)
            )
        else:
            pattern = None
        object.__setattr__(self, "_marker_pattern", pattern)

    def event_bytes(self, event: ControlEvent) -> bytes:
        try:
            return self._event_to_bytes[event]
        except KeyError as exc:
            raise ValueError(f"unmapped event: {event}") from exc

    def render_bytes(self, units: Sequence[TypedUnit]) -> bytes:
        out = bytearray()
        for unit in units:
            if isinstance(unit, ContentUnit):
                out.append(unit.byte)
            elif isinstance(unit, ControlUnit):
                out.extend(self.event_bytes(unit.event))
            else:
                out.extend(self.modality_marker)
        return bytes(out)

    def parse_bytes(
        self,
        data: bytes,
        allowed_events: Iterable[ControlEvent] | None = None,
    ) -> list[TypedUnit]:
        """Parse external wire bytes back to typed units (longest marker first)."""
        allowed = normalize_allowed_events(allowed_events)
        units: list[TypedUnit] = []
        position = 0
        pattern = self._marker_pattern
        if pattern is not None:
            for match in pattern.finditer(data):
                if match.start() > position:
                    units.extend(content_from_bytes(data[position:match.start()]))
                marker = match.group(0)
                event = self._marker_to_event[marker]
                if event not in allowed:
                    raise EventNotAllowedError(
                        f"control event {event.name} is not allowed"
                    )
                units.append(ControlUnit(event))
                position = match.end()
        if position < len(data):
            units.extend(content_from_bytes(data[position:]))
        return units

    def parse_text(
        self,
        text: str,
        allowed_events: Iterable[ControlEvent] | None = None,
    ) -> list[TypedUnit]:
        return self.parse_bytes(text.encode("utf-8"), allowed_events=allowed_events)

    def parse(
        self,
        data: str | bytes,
        allowed_events: Iterable[ControlEvent] | None = None,
    ) -> list[TypedUnit]:
        if isinstance(data, str):
            return self.parse_text(data, allowed_events=allowed_events)
        return self.parse_bytes(data, allowed_events=allowed_events)


def units_to_messages(units: Sequence[TypedUnit]) -> list[tuple[Role, str]]:
    """Parse a role/turn wire stream back to structured (role, content) pairs."""
    messages: list[tuple[Role, str]] = []
    current_role: Role | None = None
    buf = bytearray()
    for unit in units:
        if isinstance(unit, ContentUnit):
            if current_role is None:
                # Existing chat templates place a newline after <|im_end|>.
                if unit.byte in b" \t\r\n":
                    continue
                raise ValueError("content unit outside a role message")
            buf.append(unit.byte)
        elif isinstance(unit, ControlUnit):
            event = unit.event
            if event in _EVENT_TO_ROLE:
                if current_role is not None:
                    raise ValueError(
                        f"nested role start {event.name} inside {current_role.value}"
                    )
                current_role = _EVENT_TO_ROLE[event]
                buf.clear()
            elif event == ControlEvent.TURN_END:
                if current_role is None:
                    raise ValueError("turn end without a role start")
                try:
                    content = bytes(buf).decode("utf-8")
                except UnicodeDecodeError as exc:
                    raise ValueError("invalid UTF-8 in message content") from exc
                messages.append((current_role, content))
                current_role = None
                buf.clear()
            else:
                raise ValueError(
                    f"structured chat parser does not accept {event.name}"
                )
        else:
            raise ValueError("modality units are not part of text chat messages")
    if current_role is not None:
        raise ValueError(f"unterminated message for role {current_role.value}")
    if buf:
        raise ValueError("content after the last turn end")
    return messages


def parse_messages(
    text: str,
    adapter: WireAdapter | None = None,
    allowed_events: Iterable[ControlEvent] | None = None,
) -> list[tuple[Role, str]]:
    adapter = adapter or WireAdapter()
    return units_to_messages(adapter.parse_text(text, allowed_events=allowed_events))


def parse_tool_call(
    text: str,
    adapter: WireAdapter | None = None,
    allowed_events: Iterable[ControlEvent] | None = None,
) -> str:
    adapter = adapter or WireAdapter()
    units = adapter.parse_text(text, allowed_events=allowed_events)
    if not units or not isinstance(units[0], ControlUnit):
        raise ValueError("tool call must start with TOOL_START")
    if units[0].event != ControlEvent.TOOL_START:
        raise ValueError("tool call must start with TOOL_START")
    if not isinstance(units[-1], ControlUnit) or units[-1].event != ControlEvent.TOOL_END:
        raise ValueError("tool call must end with TOOL_END")
    for unit in units[1:-1]:
        if not isinstance(unit, ContentUnit):
            raise ValueError("nested control event inside tool call")
    return bytes(unit.byte for unit in units[1:-1]).decode("utf-8")


def parse_fim_units(units: Sequence[TypedUnit]) -> tuple[str, str, str]:
    """Parse FIM_PREFIX / FIM_MIDDLE / FIM_SUFFIX segments back to text."""
    events = [unit.event for unit in units if isinstance(unit, ControlUnit)]
    if events != [
        ControlEvent.FIM_PREFIX,
        ControlEvent.FIM_MIDDLE,
        ControlEvent.FIM_SUFFIX,
    ]:
        raise ValueError(
            "FIM stream must contain prefix, middle, suffix markers in order"
        )
    pieces: list[bytearray] = [bytearray(), bytearray(), bytearray()]
    idx = -1
    for unit in units:
        if isinstance(unit, ContentUnit):
            if idx < 0:
                raise ValueError("content before FIM_PREFIX")
            pieces[idx].append(unit.byte)
        elif isinstance(unit, ControlUnit):
            idx += 1
        else:
            raise ValueError("modality units are not part of FIM text")
    return (
        bytes(pieces[0]).decode("utf-8"),
        bytes(pieces[1]).decode("utf-8"),
        bytes(pieces[2]).decode("utf-8"),
    )