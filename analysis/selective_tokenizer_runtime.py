"""Runtime for the selective exact-lexicon tokenizer.

Vocabulary rows come from vocab.jsonl: token identity is the raw byte string.
Encoding splits allowed special tokens first, then segments each span with the
minimum number of tokens over the vocabulary byte trie, falling back to single
byte tokens. Protected tokens (catalog entries) are never split by a boundary.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable


def _insert(children: list[dict[int, int]], ends: list[int], raw: bytes, token_id: int) -> None:
    node = 0
    for byte in raw:
        nxt = children[node].get(byte)
        if nxt is None:
            nxt = len(children)
            children[node][byte] = nxt
            children.append({})
            ends.append(-1)
        node = nxt
    ends[node] = token_id


class SelectiveTokenizer:
    """Exact-match vocabulary tokenizer with byte fallback."""

    def __init__(self, rows: list[dict], name: str = "qwen4-selective"):
        rows = sorted(rows, key=lambda row: row["id"])
        if [row["id"] for row in rows] != list(range(len(rows))):
            raise ValueError("vocabulary ids must be contiguous from zero")
        if not rows:
            raise ValueError("vocabulary is empty")

        self.name = name
        self.rows = rows
        self.n_vocab = len(rows)
        self.max_token_value = self.n_vocab - 1

        self._bytes: list[bytes] = []
        self._id_by_bytes: dict[bytes, int] = {}
        self.special_tokens: dict[str, int] = {}
        self.special_ids: set[int] = set()

        children: list[dict[int, int]] = [{}]
        ends: list[int] = [-1]
        prot_children: list[dict[int, int]] = [{}]
        prot_ends: list[int] = [-1]
        spec_children: list[dict[int, int]] = [{}]
        spec_ends: list[int] = [-1]
        max_len = 0
        max_prot_len = 0
        max_special_len = 0

        for row in rows:
            raw = bytes.fromhex(row["bytes_hex"])
            if raw in self._id_by_bytes:
                raise ValueError(f"duplicate token bytes: {raw.hex()}")
            token_id = row["id"]
            self._id_by_bytes[raw] = token_id
            self._bytes.append(raw)
            if row["tier"] == "special":
                text = row["text"]
                if text is None or text.encode("utf-8") != raw:
                    raise ValueError(f"special token is not UTF-8 text: {raw.hex()}")
                self.special_tokens[text] = token_id
                self.special_ids.add(token_id)
                _insert(spec_children, spec_ends, raw, token_id)
                max_special_len = max(max_special_len, len(raw))
                continue
            _insert(children, ends, raw, token_id)
            max_len = max(max_len, len(raw))
            if row.get("protected"):
                _insert(prot_children, prot_ends, raw, token_id)
                max_prot_len = max(max_prot_len, len(raw))

        self._children = children
        self._ends = ends
        self._prot_children = prot_children
        self._prot_ends = prot_ends
        self._spec_children = spec_children
        self._spec_ends = spec_ends
        self._max_len = max_len
        self._max_prot_len = max_prot_len
        self._max_special_len = max_special_len
        self._has_protected = max_prot_len > 0

    @classmethod
    def load(cls, output: Path) -> "SelectiveTokenizer":
        output = Path(output)
        rows = [
            json.loads(line)
            for line in (output / "vocab.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        manifest_path = output / "manifest.json"
        name = output.name
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            name = manifest.get("name", name)
            if manifest.get("total_tokens", len(rows)) != len(rows):
                raise ValueError(
                    f"manifest total_tokens {manifest['total_tokens']} != {len(rows)} rows"
                )
        return cls(rows, name=name)

    def _allowed_special_ids(self, allowed_special: Iterable[str] | str) -> set[int] | None:
        if allowed_special == "all":
            return None
        ids: set[int] = set()
        for text in allowed_special:
            if text not in self.special_tokens:
                raise ValueError(f"unknown special token: {text!r}")
            ids.add(self.special_tokens[text])
        return ids

    def _special_match(self, data: bytes, position: int, allowed: set[int] | None) -> tuple[int, int] | None:
        node = 0
        best: tuple[int, int] | None = None
        limit = min(len(data), position + self._max_special_len)
        j = position
        while j < limit:
            node = self._spec_children[node].get(data[j])
            if node is None:
                break
            token_id = self._spec_ends[node]
            if token_id >= 0 and (allowed is None or token_id in allowed):
                best = (j + 1, token_id)
            j += 1
        return best

    def _blocked(self, data: bytes) -> bytearray:
        """Positions strictly inside a greedy longest-match protected occurrence."""
        n = len(data)
        blocked = bytearray(n + 1)
        if not self._has_protected:
            return blocked
        children = self._prot_children
        ends = self._prot_ends
        max_len = self._max_prot_len
        position = 0
        while position < n:
            node = 0
            best_end = -1
            limit = min(n, position + max_len)
            j = position
            while j < limit:
                node = children[node].get(data[j])
                if node is None:
                    break
                if ends[node] >= 0:
                    best_end = j + 1
                j += 1
            if best_end >= 0:
                for boundary in range(position + 1, best_end):
                    blocked[boundary] = 1
                position = best_end
            else:
                position += 1
        return blocked

    def _encode_span(self, data: bytes) -> list[int]:
        n = len(data)
        if n == 0:
            return []
        blocked = self._blocked(data)
        infinity = n + 1
        dp = [infinity] * (n + 1)
        next_id = [-1] * n
        next_end = [0] * n
        dp[n] = 0
        children = self._children
        ends = self._ends
        max_len = self._max_len
        for i in range(n - 1, -1, -1):
            if blocked[i]:
                continue
            node = 0
            best_cost = infinity
            best_end = -1
            best_id = -1
            limit = min(n, i + max_len)
            j = i
            while j < limit:
                node = children[node].get(data[j])
                if node is None:
                    break
                token_id = ends[node]
                end = j + 1
                if token_id >= 0 and not blocked[end]:
                    rest = dp[end]
                    if rest < infinity:
                        cost = rest + 1
                        if cost < best_cost or (cost == best_cost and end > best_end):
                            best_cost = cost
                            best_end = end
                            best_id = token_id
                j += 1
            dp[i] = best_cost
            next_id[i] = best_id
            next_end[i] = best_end
        if dp[0] >= infinity:
            raise ValueError(f"cannot segment bytes: {data.hex()}")
        ids: list[int] = []
        position = 0
        while position < n:
            token_id = next_id[position]
            if token_id < 0:
                raise ValueError(f"cannot segment bytes: {data.hex()}")
            ids.append(token_id)
            position = next_end[position]
        return ids

    def encode(self, text: str, *, allowed_special: Iterable[str] | str = ()) -> list[int]:
        data = text.encode("utf-8")
        allowed = self._allowed_special_ids(allowed_special)
        if self._max_special_len == 0 or (allowed is not None and not allowed):
            return self._encode_span(data)
        ids: list[int] = []
        start = 0
        position = 0
        n = len(data)
        while position < n:
            match = self._special_match(data, position, allowed)
            if match is None:
                position += 1
                continue
            end, token_id = match
            if position > start:
                ids.extend(self._encode_span(data[start:position]))
            ids.append(token_id)
            position = end
            start = end
        if start < n:
            ids.extend(self._encode_span(data[start:]))
        return ids

    def decode_bytes(self, ids: Iterable[int]) -> bytes:
        parts: list[bytes] = []
        n = self.n_vocab
        for token_id in ids:
            if not 0 <= token_id < n:
                raise IndexError(f"token id out of range: {token_id}")
            parts.append(self._bytes[token_id])
        return b"".join(parts)

    def decode(self, ids: Iterable[int]) -> str:
        return self.decode_bytes(ids).decode("utf-8")

    def encode_single_token(self, text: str) -> int:
        ids = self.encode(text)
        if len(ids) != 1:
            raise ValueError(f"not a single token: {text!r} -> {ids}")
        return ids[0]

    def decode_single_token_bytes(self, token_id: int) -> bytes:
        if not 0 <= token_id < self.n_vocab:
            raise IndexError(f"token id out of range: {token_id}")
        return self._bytes[token_id]