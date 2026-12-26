"""Run typed-unit byte-LM experiments on templated content.

Compares three input/output encodings on the same records (same source content
exposure per batch):
  literal   : wire markers serialized as UTF-8 bytes; flat 256-way byte head
  flat      : typed content/control units; flat 256+K head
  hierarchical: typed units; decision(byte/event) + byte/event heads

Metrics:
  total_bits_per_content_byte includes every event/decision/wire-marker cost,
    normalized by the same number of source content bytes.
  content/event/decision accuracies are reported separately where meaningful.
"""

from __future__ import annotations

import argparse
import json
import math
import time
from dataclasses import dataclass
from pathlib import Path

import torch

from .model import initialized_model, loss_and_stats
from typed_tokenizer.units import (
    BYTE_COUNT,
    NUM_EVENTS,
    ControlEvent,
    ControlUnit,
    Role,
    WireAdapter,
    content_from_bytes,
    role_start_event,
    text_unit_ids,
)

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
TURN_BYTES = 32
RECORD_BYTES = 2 * TURN_BYTES
RECORDS_PER_SAMPLE = 2
SOURCE_CONTENT_PER_SAMPLE = RECORD_BYTES * RECORDS_PER_SAMPLE
VAL_BYTES = 24_000
DEFAULT_STEPS = 1200


@dataclass
class Samples:
    typed: torch.Tensor
    literal: torch.Tensor
    source_content_per_sample: int


def default_corpus_text() -> str:
    paths: list[Path] = []
    for name in ("README.md", "CHARTER.md"):
        p = REPO / name
        if p.exists():
            paths.append(p)
    paths += sorted(REPO.glob("design/*.md"))
    paths += sorted(REPO.glob("formalization/*.lean"))
    paths += sorted(REPO.glob("analysis/*.py"))
    texts = [p.read_text(encoding="utf-8", errors="ignore") for p in paths]
    return "\n\n".join(texts)


def load_corpus_text(path: str | None) -> str:
    if path is not None:
        return Path(path).read_text(encoding="utf-8")
    return default_corpus_text()


def make_record_units(data: bytes) -> list:
    """One fixed-shape templated record: user 32B -> assistant 32B."""
    if len(data) != RECORD_BYTES:
        raise ValueError(f"record needs {RECORD_BYTES} bytes, got {len(data)}")
    units = []
    units.append(ControlUnit(role_start_event(Role.USER)))
    units.extend(content_from_bytes(data[:TURN_BYTES]))
    units.append(ControlUnit(ControlEvent.TURN_END))
    units.append(ControlUnit(role_start_event(Role.ASSISTANT)))
    units.extend(content_from_bytes(data[TURN_BYTES:]))
    units.append(ControlUnit(ControlEvent.TURN_END))
    return units


def build_samples(
    text: str,
    *,
    val_bytes: int = VAL_BYTES,
    adapter: WireAdapter | None = None,
) -> tuple[Samples, Samples, int, int]:
    data = text.encode("utf-8")
    if len(data) < val_bytes + RECORD_BYTES * RECORDS_PER_SAMPLE * 4:
        raise ValueError("corpus too small")
    train_bytes = data[:-val_bytes]
    val_data = data[-val_bytes:]
    adapter = adapter or WireAdapter()

    def records(buf: bytes) -> list[list]:
        n = len(buf) // RECORD_BYTES
        return [make_record_units(buf[i * RECORD_BYTES:(i + 1) * RECORD_BYTES]) for i in range(n)]

    def samples(recs: list[list]) -> Samples:
        n = (len(recs) // RECORDS_PER_SAMPLE) * RECORDS_PER_SAMPLE
        typed_rows = []
        literal_rows = []
        for i in range(0, n, RECORDS_PER_SAMPLE):
            units = recs[i] + recs[i + 1]
            typed_rows.append(text_unit_ids(units))
            literal_rows.append(list(adapter.render_bytes(units)))
        return Samples(
            typed=torch.tensor(typed_rows, dtype=torch.long),
            literal=torch.tensor(literal_rows, dtype=torch.long),
            source_content_per_sample=SOURCE_CONTENT_PER_SAMPLE,
        )

    tr = samples(records(train_bytes))
    va = samples(records(val_data))
    return tr, va, len(train_bytes), len(val_data)


def evaluate(
    model,
    samples: Samples,
    *,
    use_literal: bool,
    batch: int = 16,
) -> dict:
    model.eval()
    if use_literal:
        seq = samples.literal
        num_events = 0
    else:
        seq = samples.typed
        num_events = NUM_EVENTS
    x_all = seq[:, :-1]
    y_all = seq[:, 1:]
    accum = {
        "total_nll_sum": 0.0,
        "content_nll_sum": 0.0,
        "event_nll_sum": 0.0,
        "decision_nll_sum": 0.0,
        "valid_count": 0,
        "content_count": 0,
        "event_count": 0,
        "decision_correct": 0,
        "content_correct": 0,
        "event_correct": 0,
    }
    n = seq.size(0)
    source_count = samples.source_content_per_sample * n
    with torch.no_grad():
        for start in range(0, n, batch):
            xb = x_all[start:start + batch]
            yb = y_all[start:start + batch]
            out = model(xb)
            st = loss_and_stats(out, yb, num_events)
            for key in accum:
                accum[key] += float(st[key].item())

    total_nll = accum["total_nll_sum"]
    content_count = max(1.0, accum["content_count"])
    event_count = max(1.0, accum["event_count"])
    valid_count = max(1.0, accum["valid_count"])
    source_count = max(1, source_count)
    return {
        "samples": n,
        "source_content_bytes": source_count,
        "total_nll_sum": total_nll,
        "total_bits_per_content_byte": total_nll / source_count / math.log(2),
        "total_nats_per_content_byte": total_nll / source_count,
        "target_nats_per_valid_unit": total_nll / valid_count,
        "target_bits_per_valid_unit": total_nll / valid_count / math.log(2),
        "content_bits_per_content_target": accum["content_nll_sum"] / content_count / math.log(2),
        "event_bits_per_event_target": accum["event_nll_sum"] / event_count / math.log(2),
        "decision_bits_per_valid_unit": accum["decision_nll_sum"] / valid_count / math.log(2),
        "decision_accuracy": accum["decision_correct"] / valid_count,
        "content_accuracy": accum["content_correct"] / content_count,
        "event_accuracy": accum["event_correct"] / event_count,
        "counts": {
            "valid": int(accum["valid_count"]),
            "content": int(accum["content_count"]),
            "event": int(accum["event_count"]),
        },
    }


def train_one(
    name: str,
    mode: str,
    tr: Samples,
    va: Samples,
    *,
    steps: int,
    batch: int,
    lr: float,
    threads: int,
    seed: int,
    log_steps: list[int],
    checkpoint_dir: Path | None = None,
    resume: bool = False,
    previous_logs: list[dict] | None = None,
) -> dict:
    if mode not in {"literal", "flat", "hierarchical"}:
        raise ValueError(mode)
    torch.set_num_threads(threads)
    torch.manual_seed(seed)
    use_literal = mode == "literal"
    seq = tr.literal if use_literal else tr.typed
    pos_len = max(seq.size(1), 1)
    model = initialized_model(
        d=128,
        mlp_hidden=512,
        layers=2,
        ffn_hidden=[512, 512],
        pos_len=pos_len,
        output_mode="flat" if mode == "literal" else mode,
        num_events=0 if use_literal else NUM_EVENTS,
    )
    params = sum(p.numel() for p in model.parameters())
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    gen = torch.Generator().manual_seed(seed + 1)
    x_all = seq[:, :-1]
    y_all = seq[:, 1:]
    logs = list(previous_logs or [])
    start_step = 1
    checkpoint_path = Path(checkpoint_dir) / f"{name}.pt" if checkpoint_dir is not None else None
    if resume:
        if checkpoint_path is None or not checkpoint_path.exists():
            raise FileNotFoundError(f"resume checkpoint not found: {checkpoint_path}")
        cp = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
        model.load_state_dict(cp["model"])
        opt.load_state_dict(cp["optimizer"])
        start_step = int(cp["step"]) + 1
        if "gen_state" in cp:
            gen.set_state(cp["gen_state"])

    def save_checkpoint(step_done: int) -> None:
        if checkpoint_path is None:
            return
        checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
        torch.save(
            {
                "model": model.state_dict(),
                "optimizer": opt.state_dict(),
                "step": step_done,
                "gen_state": gen.get_state(),
            },
            checkpoint_path,
        )

    t0 = time.time()
    num_events = 0 if use_literal else NUM_EVENTS
    for step in range(start_step, steps + 1):
        model.train()
        idx = torch.randint(0, seq.size(0), (batch,), generator=gen)
        xb = x_all[idx]
        yb = y_all[idx]
        out = model(xb)
        st = loss_and_stats(out, yb, num_events)
        loss = st["loss"]
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        if step <= 100:
            cur_lr = lr * step / 100
        else:
            prog = (step - 100) / max(1, steps - 100)
            cur_lr = lr * (0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * prog)))
        for g in opt.param_groups:
            g["lr"] = cur_lr
        opt.step()
        if step in log_steps:
            r = evaluate(model, va, use_literal=use_literal)
            r["step"] = step
            logs.append(r)
            print(f"[{name}] step {step} {json.dumps(r, ensure_ascii=False)}", flush=True)
            save_checkpoint(step)

    final = evaluate(model, va, use_literal=use_literal)
    save_checkpoint(steps)
    result = {
        "name": name,
        "mode": mode,
        "params": params,
        "d": 128,
        "layers": 2,
        "ffn_hidden": [512, 512],
        "steps": steps,
        "batch": batch,
        "lr": lr,
        "seed": seed,
        "pos_len": pos_len,
        "num_events": num_events,
        "train_samples": int(seq.size(0)),
        "val_samples": int((va.literal if use_literal else va.typed).size(0)),
        "source_content_bytes": SOURCE_CONTENT_PER_SAMPLE,
        "record_template": {
            "content_bytes": RECORD_BYTES,
            "records_per_sample": RECORDS_PER_SAMPLE,
            "events_per_record": 4,
        },
        "elapsed_s": round(time.time() - t0, 2),
        "final": final,
        "log": logs,
    }
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=["literal", "flat", "hierarchical"], required=True)
    ap.add_argument("--corpus", default=None)
    ap.add_argument("--steps", type=int, default=DEFAULT_STEPS)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--lr", type=float, default=3e-3)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--log_steps", type=int, nargs="*", default=[300, 600, 900, 1200])
    ap.add_argument("--name", default=None)
    ap.add_argument("--out_dir", default=str(HERE / "results"))
    ap.add_argument("--checkpoint_dir", default=str(HERE / "checkpoints"))
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args()

    text = load_corpus_text(args.corpus)
    tr, va, train_bytes, val_bytes = build_samples(text)
    name = args.name or f"typed_{args.model}"
    print(
        f"corpus chars={len(text)} bytes={len(text.encode('utf-8'))} "
        f"train_bytes={train_bytes} val_bytes={val_bytes} "
        f"typed_sample_len={tr.typed.size(1)} literal_sample_len={tr.literal.size(1)}"
    )
    result_path = Path(args.out_dir) / f"{name}.json"
    previous_logs = []
    if args.resume and result_path.exists():
        previous_logs = json.loads(result_path.read_text(encoding="utf-8")).get("log", [])
    result = train_one(
        name,
        args.model,
        tr,
        va,
        steps=args.steps,
        batch=args.batch,
        lr=args.lr,
        threads=args.threads,
        seed=args.seed,
        log_steps=args.log_steps,
        checkpoint_dir=Path(args.checkpoint_dir),
        resume=args.resume,
        previous_logs=previous_logs,
    )
    result["corpus"] = {
        "path": args.corpus or "repo-default",
        "chars": len(text),
        "bytes": len(text.encode("utf-8")),
        "train_bytes": train_bytes,
        "val_bytes": val_bytes,
    }
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    result_path.write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        f"[{name}] DONE "
        f"{json.dumps({k: result[k] for k in ('name', 'mode', 'params', 'steps', 'elapsed_s', 'final')}, ensure_ascii=False)}",
        flush=True,
    )


if __name__ == "__main__":
    main()