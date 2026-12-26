"""Typed UTF-8 byte-level tokenizer.

Canonical route: text content is UTF-8 bytes 0..255; semantic control events
occupy 256..265; protocol marker strings live only in ``WireAdapter``.
"""

from .runtime import GenerationConstraint, IncrementalDecoder, UTF8State
from .tokenizer import TypedTokenizer
from .units import (
    BYTE_COUNT,
    CONTROL_BASE,
    NUM_EVENTS,
    TEXT_VOCAB_SIZE,
    ContentUnit,
    ControlEvent,
    ControlUnit,
    EventNotAllowedError,
    ModalityUnit,
    Role,
    TypedUnit,
    WireAdapter,
    encode_content,
    encode_fim_units,
    encode_tool_units,
    parse_fim_units,
    parse_messages,
    parse_tool_call,
    template_messages,
    text_id_to_unit,
    text_unit_id,
    text_unit_ids,
)

__all__ = [
    "BYTE_COUNT",
    "CONTROL_BASE",
    "NUM_EVENTS",
    "TEXT_VOCAB_SIZE",
    "ContentUnit",
    "ControlEvent",
    "ControlUnit",
    "EventNotAllowedError",
    "GenerationConstraint",
    "IncrementalDecoder",
    "ModalityUnit",
    "Role",
    "TypedTokenizer",
    "TypedUnit",
    "UTF8State",
    "WireAdapter",
    "encode_content",
    "encode_fim_units",
    "encode_tool_units",
    "parse_fim_units",
    "parse_messages",
    "parse_tool_call",
    "template_messages",
    "text_id_to_unit",
    "text_unit_id",
    "text_unit_ids",
]
