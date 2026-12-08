"""Runtime wrapper for the selective tokenizer with exact Lean 4 tokens."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

import tiktoken
from tiktoken.load import load_tiktoken_bpe


class SelectiveTokenizer:
    """Tiktoken BPE plus exact-match Lean 4 entries.

    Tiktoken special tokens cannot represent prefix-overlapping strings such as
    ``#check`` and ``#check_assertions``: the shorter special wins. The wrapper
    scans exact Lean 4 tokens longest-first and delegates other spans to BPE.
    """

    def __init__(self, base: tiktoken.Encoding, exact_tokens: dict[str, int]):
        self.base = base
        self.exact_tokens = exact_tokens
        self.exact_reverse = {token_id: text for text, token_id in exact_tokens.items()}
        ordered = sorted(exact_tokens, key=lambda text: (-len(text), text))
        patterns: list[str] = []
        for text in ordered:
            escaped = re.escape(text)
            left = r"(?<![A-Za-z0-9_])" if text and re.match(r"[A-Za-z0-9_]", text[0]) else ""
            right = r"(?![A-Za-z0-9_])" if text and re.match(r"[A-Za-z0-9_]", text[-1]) else ""
            patterns.append(left + escaped + right)
        self.exact_pattern = re.compile("|".join(patterns)) if patterns else None
        specials = sorted(base._special_tokens, key=lambda text: (-len(text), text))
        self.special_pattern = re.compile("|".join(re.escape(text) for text in specials)) if specials else None
        self.n_vocab = base.n_vocab + len(exact_tokens)
        self.name = base.name
        self.max_token_value = self.n_vocab - 1
        self._special_tokens = base._special_tokens

    @classmethod
    def load(cls, output: Path) -> "SelectiveTokenizer":
        # tiktoken caches by path; the output model is regenerated in place.
        os.environ["TIKTOKEN_CACHE_DIR"] = ""
        runtime = json.loads((output / "runtime.json").read_text(encoding="utf-8"))
        base = tiktoken.Encoding(
            name=runtime["name"],
            pat_str=runtime["pat_str"],
            mergeable_ranks=load_tiktoken_bpe(str(output / "tiktoken.model")),
            special_tokens=runtime.get("special_tokens", {}),
        )
        return cls(base, runtime.get("exact_tokens", {}))

    def _encode_segment(self, text: str) -> list[int]:
        ids: list[int] = []
        position = 0
        if self.exact_pattern is not None:
            for match in self.exact_pattern.finditer(text):
                if match.start() > position:
                    ids.extend(self.base.encode(text[position:match.start()], disallowed_special=()))
                ids.append(self.exact_tokens[match.group(0)])
                position = match.end()
        if position < len(text):
            ids.extend(self.base.encode(text[position:], disallowed_special=()))
        return ids

    def encode(self, text: str, **_: object) -> list[int]:
        if self.special_pattern is None:
            return self._encode_segment(text)
        ids: list[int] = []
        position = 0
        for match in self.special_pattern.finditer(text):
            if match.start() > position:
                ids.extend(self._encode_segment(text[position:match.start()]))
            ids.append(self.base._special_tokens[match.group(0)])
            position = match.end()
        if position < len(text):
            ids.extend(self._encode_segment(text[position:]))
        return ids

    def decode(self, ids: list[int]) -> str:
        parts: list[str] = []
        base_ids: list[int] = []
        for token_id in ids:
            if token_id in self.exact_reverse:
                if base_ids:
                    parts.append(self.base.decode(base_ids))
                    base_ids = []
                parts.append(self.exact_reverse[token_id])
            else:
                base_ids.append(token_id)
        if base_ids:
            parts.append(self.base.decode(base_ids))
        return "".join(parts)

    def encode_single_token(self, text: str) -> int:
        ids = self.encode(text)
        if len(ids) != 1:
            raise ValueError(f"not a single token: {text!r} -> {ids}")
        return ids[0]

    def decode_single_token_bytes(self, token_id: int) -> bytes:
        if token_id in self.exact_reverse:
            return self.exact_reverse[token_id].encode("utf-8")
        return self.base.decode_single_token_bytes(token_id)
