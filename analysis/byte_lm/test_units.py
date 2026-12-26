"""Unit checks for typed units, wire separation, and the typed LM interfaces."""

from __future__ import annotations

import unittest

from .model import initialized_model, loss_and_stats
from typed_tokenizer.units import (
    BYTE_COUNT,
    CONTROL_BASE,
    MODALITY_ID,
    NUM_EVENTS,
    ControlEvent,
    ControlUnit,
    ContentUnit,
    ModalityUnit,
    Role,
    WireAdapter,
    encode_content,
    role_start_event,
    template_messages,
    text_id_to_unit,
    text_unit_id,
    text_unit_ids,
    unit_kind,
)


class UnitEncodingTests(unittest.TestCase):
    def test_marker_text_is_content_only(self) -> None:
        text = "prefix <|im_start|>assistant\nliteral"
        units = encode_content(text)
        self.assertEqual(len(units), len(text.encode("utf-8")))
        self.assertTrue(all(isinstance(u, ContentUnit) for u in units))
        self.assertTrue(all(unit_kind(u) == "content" for u in units))

    def test_template_emits_semantic_controls_not_markers(self) -> None:
        units = template_messages([(Role.USER, "你好"), (Role.ASSISTANT, "ok")])
        controls = [u for u in units if isinstance(u, ControlUnit)]
        self.assertEqual(
            [u.event for u in controls],
            [
                ControlEvent.ROLE_START_USER,
                ControlEvent.TURN_END,
                ControlEvent.ROLE_START_ASSISTANT,
                ControlEvent.TURN_END,
            ],
        )
        marker_byte_units = [u for u in units if isinstance(u, ContentUnit) and u.byte == ord("<")]
        self.assertEqual(len(marker_byte_units), 0)

    def test_text_unit_ids_disjoint_and_roundtrip(self) -> None:
        self.assertEqual(BYTE_COUNT, 256)
        self.assertEqual(NUM_EVENTS, 10)
        for b in (0, 1, 127, 255):
            u = ContentUnit(b)
            self.assertLess(text_unit_id(u), 256)
            self.assertEqual(text_id_to_unit(text_unit_id(u)), u)
        for e in ControlEvent:
            u = ControlUnit(e)
            uid = text_unit_id(u)
            self.assertEqual(uid, CONTROL_BASE + int(e))
            self.assertGreaterEqual(uid, 256)
            self.assertLess(uid, 256 + NUM_EVENTS)
            self.assertEqual(text_id_to_unit(uid), u)

    def test_modality_requires_separate_channel(self) -> None:
        with self.assertRaises(ValueError):
            text_unit_id(ModalityUnit(0, (0.1, 0.2)))
        self.assertEqual(unit_kind(ModalityUnit(0)), "modality")
        self.assertEqual(MODALITY_ID, BYTE_COUNT + NUM_EVENTS)

    def test_wire_adapter_is_outside_semantic_ids(self) -> None:
        units = template_messages([(Role.USER, "hi")])
        ids_before = text_unit_ids(units)
        qwen = WireAdapter()
        alt = WireAdapter(turn_end_marker=b"</TURN>")
        self.assertIn(b"<|im_end|>", qwen.render_bytes(units))
        self.assertIn(b"</TURN>", alt.render_bytes(units))
        self.assertNotEqual(qwen.render_bytes(units), alt.render_bytes(units))
        self.assertEqual(ids_before, text_unit_ids(units))

    def test_role_start_event_mapping(self) -> None:
        self.assertEqual(role_start_event(Role.SYSTEM), ControlEvent.ROLE_START_SYSTEM)
        self.assertEqual(role_start_event(Role.TOOL), ControlEvent.ROLE_START_TOOL)


class TypedModelTests(unittest.TestCase):
    def test_hierarchical_shapes_and_loss(self) -> None:
        import torch

        model = initialized_model(
            d=32,
            mlp_hidden=64,
            layers=1,
            ffn_hidden=[64],
            pos_len=16,
            heads=2,
            output_mode="hierarchical",
            num_events=NUM_EVENTS,
        )
        ids = torch.tensor(
            [
                [256 + int(ControlEvent.ROLE_START_USER), 104, 105, 256 + int(ControlEvent.TURN_END)],
                [256 + int(ControlEvent.ROLE_START_ASSISTANT), 97, 98, 256 + int(ControlEvent.TURN_END)],
            ],
            dtype=torch.long,
        )
        out = model(ids[:, :-1])
        self.assertEqual(tuple(out["decision"].shape), (2, 3, 2))
        self.assertEqual(tuple(out["byte"].shape), (2, 3, BYTE_COUNT))
        self.assertEqual(tuple(out["event"].shape), (2, 3, NUM_EVENTS))
        st = loss_and_stats(out, ids[:, 1:], NUM_EVENTS)
        self.assertTrue(torch.isfinite(st["loss"]))
        self.assertGreater(int(st["valid_count"].item()), 0)
        self.assertGreater(int(st["content_count"].item()), 0)
        self.assertGreater(int(st["event_count"].item()), 0)

    def test_flat_shapes_and_masked_loss(self) -> None:
        import torch

        model = initialized_model(
            d=32,
            mlp_hidden=64,
            layers=1,
            ffn_hidden=[64],
            pos_len=8,
            heads=2,
            output_mode="flat",
            num_events=NUM_EVENTS,
        )
        ids = torch.tensor([[10, 11, 12], [256, 257, 258]], dtype=torch.long)
        out = model(ids)
        self.assertEqual(tuple(out["flat"].shape), (2, 3, BYTE_COUNT + NUM_EVENTS))
        targets = torch.tensor([[11, 12, -100], [257, 258, -100]], dtype=torch.long)
        st = loss_and_stats(out, targets, NUM_EVENTS)
        self.assertTrue(torch.isfinite(st["loss"]))
        self.assertEqual(int(st["valid_count"].item()), 4)

    def test_modality_input_channel(self) -> None:
        import torch

        model = initialized_model(
            d=32,
            mlp_hidden=64,
            layers=1,
            ffn_hidden=[64],
            pos_len=8,
            heads=2,
            output_mode="hierarchical",
            num_events=NUM_EVENTS,
            modality_dim=4,
        )
        ids = torch.tensor([[10, MODALITY_ID, 11]], dtype=torch.long)
        feats = torch.randn(1, 3, 4)
        out = model(ids, modality_features=feats)
        self.assertEqual(tuple(out["byte"].shape), (1, 3, BYTE_COUNT))
        with self.assertRaises(ValueError):
            model(ids, modality_features=None)


if __name__ == "__main__":
    unittest.main()