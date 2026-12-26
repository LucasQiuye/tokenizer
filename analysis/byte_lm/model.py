"""PyTorch implementation of the typed byte-level LM.

Supports:
  - content bytes: 8-bit features -> shared MLP -> d
  - semantic control events: small event embedding -> d
  - modality slots: external features projected to d
  - flat 256+K output, or hierarchical decision(byte/event) + byte/event heads
"""

from __future__ import annotations

import math

import torch
import torch.nn as nn
import torch.nn.functional as F

from typed_tokenizer.units import BYTE_COUNT, NUM_EVENTS


class TypedBlock(nn.Module):
    def __init__(self, d: int, heads: int, causal: bool, ffn_hidden: int):
        super().__init__()
        self.heads = heads
        self.causal = causal
        self.ln1 = nn.LayerNorm(d)
        self.qkv = nn.Linear(d, 3 * d, bias=False)
        self.proj = nn.Linear(d, d, bias=False)
        self.ln2 = nn.LayerNorm(d)
        self.fc1 = nn.Linear(d, ffn_hidden, bias=False)
        self.fc2 = nn.Linear(ffn_hidden, d, bias=False)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        batch, length, channels = x.shape
        h = self.ln1(x)
        q, k, v = self.qkv(h).view(batch, length, 3, self.heads, channels // self.heads).unbind(2)
        q, k, v = q.transpose(1, 2), k.transpose(1, 2), v.transpose(1, 2)
        y = F.scaled_dot_product_attention(q, k, v, is_causal=self.causal)
        y = y.transpose(1, 2).contiguous().view(batch, length, channels)
        x = x + self.proj(y)
        x = x + self.fc2(F.gelu(self.fc1(self.ln2(x))))
        return x


class TypedByteLM(nn.Module):
    def __init__(
        self,
        *,
        d: int = 128,
        mlp_hidden: int = 512,
        layers: int = 2,
        ffn_hidden: list[int] | None = None,
        pos_len: int = 512,
        heads: int = 4,
        output_mode: str = "hierarchical",
        num_events: int = NUM_EVENTS,
        modality_dim: int | None = None,
    ):
        super().__init__()
        if output_mode not in {"flat", "hierarchical"}:
            raise ValueError(f"unknown output_mode: {output_mode}")
        if output_mode == "hierarchical" and num_events <= 0:
            raise ValueError("hierarchical output requires at least one control event")

        self.d = d
        self.num_events = num_events
        self.modality_id = BYTE_COUNT + num_events
        self.output_mode = output_mode
        self.modality_dim = modality_dim

        byte_bits = torch.tensor(
            [[((b >> k) & 1) * 2 - 1 for k in range(8)] for b in range(BYTE_COUNT)],
            dtype=torch.float32,
        )
        self.register_buffer("byte_bits", byte_bits, persistent=False)

        self.byte_mlp = nn.Sequential(
            nn.Linear(8, mlp_hidden),
            nn.GELU(),
            nn.Linear(mlp_hidden, d),
        )
        self.event_emb = nn.Embedding(num_events, d) if num_events > 0 else None
        self.modality_proj = (
            nn.Linear(modality_dim, d, bias=False) if modality_dim is not None else None
        )

        self.pos_emb = nn.Parameter(torch.empty(pos_len, d))
        nn.init.normal_(self.pos_emb, 0.0, 0.02)

        if ffn_hidden is None:
            ffn_hidden = [4 * d] * layers
        if len(ffn_hidden) != layers:
            raise ValueError(f"ffn_hidden must have {layers} entries")

        self.blocks = nn.ModuleList(
            TypedBlock(d, heads, causal=True, ffn_hidden=ffn_hidden[i])
            for i in range(layers)
        )
        self.ln_f = nn.LayerNorm(d)

        if output_mode == "flat":
            self.flat_head = nn.Linear(d, BYTE_COUNT + num_events)
            self.decision_head = None
            self.byte_head = None
            self.event_head = None
        else:
            self.flat_head = None
            self.decision_head = nn.Linear(d, 2)
            self.byte_head = nn.Linear(d, BYTE_COUNT)
            self.event_head = nn.Linear(d, num_events)

    def input_embeddings(
        self,
        ids: torch.Tensor,
        modality_features: torch.Tensor | None = None,
    ) -> torch.Tensor:
        """Convert mixed typed ids to embeddings.

        ids == 0..255: content bytes
        ids == 256..256+num_events-1: control events
        ids == 256+num_events: modality slot; requires modality_features [B,L,modality_dim]
        """
        batch, length = ids.shape
        byte_mask = (ids >= 0) & (ids < BYTE_COUNT)
        control_mask = (
            (ids >= BYTE_COUNT) & (ids < BYTE_COUNT + self.num_events)
            if self.num_events > 0
            else torch.zeros_like(ids, dtype=torch.bool)
        )
        modality_mask = ids == self.modality_id

        byte_ids = ids.clamp(0, BYTE_COUNT - 1)
        byte_vec = self.byte_mlp(self.byte_bits[byte_ids])
        x = byte_vec * byte_mask.unsqueeze(-1).to(byte_vec.dtype)

        if self.event_emb is not None:
            event_ids = (ids - BYTE_COUNT).clamp(0, self.num_events - 1)
            event_vec = self.event_emb(event_ids)
            x = x + event_vec * control_mask.unsqueeze(-1).to(event_vec.dtype)

        if bool(modality_mask.any()):
            if self.modality_proj is None:
                raise ValueError("modality ids present but modality_dim is not configured")
            if modality_features is None:
                raise ValueError("modality ids present but modality_features is None")
            if modality_features.shape[0] != batch or modality_features.shape[1] != length:
                raise ValueError(
                    f"modality_features shape {tuple(modality_features.shape)} "
                    f"does not match ids {(batch, length)}"
                )
            modality_vec = self.modality_proj(modality_features)
            x = x + modality_vec * modality_mask.unsqueeze(-1).to(modality_vec.dtype)

        return x

    def forward(
        self,
        ids: torch.Tensor,
        modality_features: torch.Tensor | None = None,
    ) -> dict[str, torch.Tensor]:
        x = self.input_embeddings(ids, modality_features)
        length = ids.size(1)
        if length > self.pos_emb.size(0):
            raise ValueError(f"sequence length {length} exceeds pos_len {self.pos_emb.size(0)}")
        x = x + self.pos_emb[:length]
        for block in self.blocks:
            x = block(x)
        h = self.ln_f(x)
        if self.output_mode == "flat":
            return {"flat": self.flat_head(h)}
        return {
            "decision": self.decision_head(h),
            "byte": self.byte_head(h),
            "event": self.event_head(h),
        }


def initialized_model(**kwargs) -> TypedByteLM:
    model = TypedByteLM(**kwargs)
    for name, p in model.named_parameters():
        if name == "pos_emb":
            continue
        if p.dim() == 2:
            nn.init.normal_(p, 0.0, 0.02)
        elif p.dim() == 1:
            nn.init.zeros_(p)
    for block in getattr(model, "blocks", []):
        nn.init.normal_(block.proj.weight, 0.0, 0.02 / math.sqrt(2 * max(1, len(model.blocks))))
        nn.init.normal_(block.fc2.weight, 0.0, 0.02 / math.sqrt(2 * max(1, len(model.blocks))))
    for mod in model.byte_mlp:
        if isinstance(mod, nn.Linear):
            mod.reset_parameters()
    return model


def loss_and_stats(
    outputs: dict[str, torch.Tensor],
    targets: torch.Tensor,
    num_events: int,
) -> dict[str, torch.Tensor]:
    """Compute training loss and additive stats for flat/hierarchical heads.

    Targets are text unit ids in 0..255+num_events-1, or -100 to ignore.
    """
    valid = targets != -100
    content_mask = valid & (targets < BYTE_COUNT)
    event_mask = valid & (targets >= BYTE_COUNT)
    target_is_event = (targets >= BYTE_COUNT).long()
    valid_count = valid.sum()
    content_count = content_mask.sum()
    event_count = event_mask.sum()

    if "flat" in outputs:
        logits = outputs["flat"]
        vocab = logits.size(-1)
        targets_safe = torch.where(valid, targets, torch.zeros_like(targets))
        nll = F.cross_entropy(
            logits.reshape(-1, vocab), targets_safe.reshape(-1), reduction="none"
        ).view_as(targets)
        nll = nll * valid.to(nll.dtype)
        total_nll_sum = nll.sum()
        content_nll_sum = (nll * content_mask).sum()
        event_nll_sum = (nll * event_mask).sum()
        decision_nll_sum = torch.zeros((), dtype=nll.dtype, device=nll.device)
        argmax = logits.argmax(-1)
        decision_correct = ((argmax >= BYTE_COUNT).long() == target_is_event)[valid].sum()
        content_correct = (argmax == targets)[content_mask].sum()
        event_correct = (argmax == targets)[event_mask].sum()
    else:
        decision_logits = outputs["decision"]
        byte_logits = outputs["byte"]
        event_logits = outputs["event"]

        decision_nll = F.cross_entropy(
            decision_logits.reshape(-1, 2), target_is_event.reshape(-1), reduction="none"
        ).view_as(targets)
        decision_nll = decision_nll * valid.to(decision_nll.dtype)
        decision_nll_sum = decision_nll.sum()

        content_safe = torch.where(content_mask, targets, torch.zeros_like(targets))
        byte_nll = F.cross_entropy(
            byte_logits.reshape(-1, BYTE_COUNT), content_safe.reshape(-1), reduction="none"
        ).view_as(targets)
        byte_nll = byte_nll * content_mask.to(byte_nll.dtype)
        content_nll_sum = byte_nll.sum()

        event_safe = torch.where(
            event_mask,
            (targets - BYTE_COUNT).clamp(0, max(0, num_events - 1)),
            torch.zeros_like(targets),
        )
        event_nll = F.cross_entropy(
            event_logits.reshape(-1, num_events), event_safe.reshape(-1), reduction="none"
        ).view_as(targets)
        event_nll = event_nll * event_mask.to(event_nll.dtype)
        event_nll_sum = event_nll.sum()

        total_nll_sum = decision_nll_sum + content_nll_sum + event_nll_sum
        decision_correct = (decision_logits.argmax(-1) == target_is_event)[valid].sum()
        content_correct = (byte_logits.argmax(-1) == targets)[content_mask].sum()
        event_correct = (event_logits.argmax(-1) == event_safe)[event_mask].sum()

    valid_denom = torch.clamp(valid_count.to(total_nll_sum.dtype), min=1.0)
    loss = total_nll_sum / valid_denom
    return {
        "loss": loss,
        "total_nll_sum": total_nll_sum.detach(),
        "content_nll_sum": content_nll_sum.detach(),
        "event_nll_sum": event_nll_sum.detach(),
        "decision_nll_sum": decision_nll_sum.detach(),
        "valid_count": valid_count.detach(),
        "content_count": content_count.detach(),
        "event_count": event_count.detach(),
        "decision_correct": decision_correct.detach(),
        "content_correct": content_correct.detach(),
        "event_correct": event_correct.detach(),
    }