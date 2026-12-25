"""Analyze the MNN-Pocket-0.3B tokenizer.

The tokenizer is byte-level BPE with a Qwen2-style pre-tokenizer regex.  This
script reimplements encoding in pure Python so the report is reproducible
without the `tokenizers`/`transformers` stack and every merge decision is
inspectable.  It checks three things:

1. structural consistency of `tokenizer.json` / `vocab.json` / `merges.txt`;
2. lineage: whether the vocabulary is a pruned Qwen3-0.6B vocabulary;
3. compression on fixed text samples against Qwen3-0.6B and Qwen4.

Qwen4 numbers go through `tiktoken` over `assets/qwen4-35b-a3b/tiktoken.model`
(already a project dependency).  Without the vendored Qwen3 tokenizer the
lineage and Qwen3 comparisons are skipped.

Usage:
    python3 analysis/mnn-pocket-0.3b/analyze_tokenizer.py
"""

from __future__ import annotations

import argparse
import base64
import json
import unicodedata
from collections import Counter
from pathlib import Path

import regex


HERE = Path(__file__).resolve().parent
QWEN4 = HERE.parents[1] / "assets" / "qwen4-35b-a3b"
QWEN3 = HERE / "qwen3-0.6b-tokenizer.json"
SELECTIVE = HERE.parents[1] / "analysis" / "out" / "qwen4-selective"
UNICODE_GROUPS = {"L": "letter", "N": "number", "P": "punctuation", "S": "symbol", "M": "combining_mark"}


# ---------------------------------------------------------------- byte mapping


def bytes_to_unicode() -> dict[int, str]:
    """GPT-2 byte <-> printable unicode mapping used by ByteLevel BPE."""
    bs = list(range(ord("!"), ord("~") + 1)) + list(range(ord("¡"), ord("¬") + 1)) + list(range(ord("®"), ord("ÿ") + 1))
    cs = bs[:]
    extra = 0
    for byte in range(256):
        if byte not in bs:
            bs.append(byte)
            cs.append(256 + extra)
            extra += 1
    return dict(zip(bs, (chr(code) for code in cs)))


BYTE_TO_CHAR = bytes_to_unicode()
CHAR_TO_BYTE = {char: byte for byte, char in BYTE_TO_CHAR.items()}


# ---------------------------------------------------------------- tokenizer


class ByteLevelBPE:
    """Minimal encoder for a `tokenizer.json` produced by Qwen2Tokenizer."""

    def __init__(self, spec: dict) -> None:
        self.spec = spec
        self.vocab: dict[str, int] = spec["model"]["vocab"]
        self.merges: list[list[str]] = spec["model"]["merges"]
        self.ranks = {tuple(pair): rank for rank, pair in enumerate(self.merges)}
        self.reverse_vocab = {token_id: token for token, token_id in self.vocab.items()}
        self.added = {token["id"]: token["content"] for token in spec["added_tokens"]}
        self.added_by_text = {content: token_id for token_id, content in self.added.items()}
        pretokenizers = spec["pre_tokenizer"]["pretokenizers"]
        assert pretokenizers[0]["type"] == "Split" and pretokenizers[1]["type"] == "ByteLevel"
        self.pattern = regex.compile(pretokenizers[0]["pattern"]["Regex"])
        alternation = "|".join(regex.escape(text) for text in sorted(self.added_by_text, key=len, reverse=True))
        self.added_pattern = regex.compile(alternation) if alternation else None

    @classmethod
    def from_file(cls, path: Path) -> "ByteLevelBPE":
        return cls(json.loads(path.read_text()))

    def token_bytes(self, token: str) -> bytes:
        return bytes(CHAR_TO_BYTE[char] for char in token)

    def bpe(self, piece: str) -> list[str]:
        word = list(piece)
        if len(word) < 2:
            return word
        while True:
            best_rank = None
            best_pair = None
            for pair in zip(word, word[1:]):
                rank = self.ranks.get(pair)
                if rank is not None and (best_rank is None or rank < best_rank):
                    best_rank, best_pair = rank, pair
            if best_pair is None:
                return word
            merged = best_pair[0] + best_pair[1]
            out: list[str] = []
            index = 0
            while index < len(word):
                if index + 1 < len(word) and word[index] == best_pair[0] and word[index + 1] == best_pair[1]:
                    out.append(merged)
                    index += 2
                else:
                    out.append(word[index])
                    index += 1
            word = out
            if len(word) == 1:
                return word

    def encode_ordinary(self, text: str) -> list[int]:
        ids: list[int] = []
        for piece in self.pattern.findall(text):
            mapped = "".join(BYTE_TO_CHAR[byte] for byte in piece.encode("utf-8"))
            ids.extend(self.vocab[token] for token in self.bpe(mapped))
        return ids

    def normalize(self, text: str) -> str:
        """Apply the tokenizer.json normalizer (NFC here) outside added tokens."""
        if self.spec.get("normalizer", {}).get("type") != "NFC":
            return text
        if self.added_pattern is None:
            return unicodedata.normalize("NFC", text)
        out = []
        position = 0
        for match in self.added_pattern.finditer(text):
            out.append(unicodedata.normalize("NFC", text[position : match.start()]))
            out.append(match.group())
            position = match.end()
        out.append(unicodedata.normalize("NFC", text[position:]))
        return "".join(out)

    def encode(self, text: str) -> list[int]:
        text = self.normalize(text)
        if self.added_pattern is None:
            return self.encode_ordinary(text)
        ids: list[int] = []
        position = 0
        for match in self.added_pattern.finditer(text):
            if match.start() > position:
                ids.extend(self.encode_ordinary(text[position : match.start()]))
            ids.append(self.added_by_text[match.group()])
            position = match.end()
        if position < len(text):
            ids.extend(self.encode_ordinary(text[position:]))
        return ids

    def decode(self, ids: list[int]) -> str:
        pieces = []
        for token_id in ids:
            if token_id in self.added:
                pieces.append(self.added[token_id].encode("utf-8"))
            else:
                pieces.append(self.token_bytes(self.reverse_vocab[token_id]))
        return b"".join(pieces).decode("utf-8", errors="replace")


# ---------------------------------------------------------------- vocabulary facts


def character_class(character: str) -> str:
    if character.isspace():
        return "whitespace"
    if character == "〇" or unicodedata.name(character, "").startswith(
        ("CJK UNIFIED IDEOGRAPH-", "CJK COMPATIBILITY IDEOGRAPH-")
    ):
        return "han_ideograph"
    return UNICODE_GROUPS.get(unicodedata.category(character)[0], "other")


def categorize(token: bytes) -> str:
    try:
        text = token.decode("utf-8")
    except UnicodeDecodeError:
        return "byte_fragment"
    classes = {character_class(character) for character in text}
    return classes.pop() if len(classes) == 1 else "mixed"


def gb2312_chars() -> tuple[set[str], set[str]]:
    """GB2312-80 level 1 (0xB0A1-0xD7F9) and level 2 (0xD8A1-0xF7FE) hanzi."""
    level1: set[str] = set()
    level2: set[str] = set()

    def collect(start_lead: int, end_lead: int, target: set[str]) -> None:
        for lead in range(start_lead, end_lead + 1):
            for trail in range(0xA1, 0xFF):
                try:
                    char = bytes([lead, trail]).decode("gb2312")
                except UnicodeDecodeError:
                    continue
                if len(char) == 1:
                    target.add(char)

    collect(0xB0, 0xD7, level1)
    collect(0xD8, 0xF7, level2)
    return level1, level2


def vocabulary_facts(tokenizer: ByteLevelBPE) -> dict:
    decoded = {token: tokenizer.token_bytes(token) for token in tokenizer.vocab}
    groups = Counter(categorize(data) for data in decoded.values())
    mixtures = Counter()
    single_han: set[str] = set()
    for data in decoded.values():
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        classes = tuple(sorted({character_class(character) for character in text}))
        if len(classes) > 1:
            mixtures[classes] += 1
        if len(text) == 1 and character_class(text) == "han_ideograph":
            single_han.add(text)

    level1, level2 = gb2312_chars()
    return {
        "decoded": decoded,
        "groups": groups,
        "mixtures": mixtures,
        "single_han": single_han,
        "gb2312_level1": level1,
        "gb2312_level2": level2,
        "length_histogram": Counter(len(data) for data in decoded.values()),
    }


def emoji_only(facts: dict) -> list[str]:
    def emoji(character: str) -> bool:
        code = ord(character)
        return (
            0x1F300 <= code <= 0x1FAFF
            or 0x1F1E6 <= code <= 0x1F1FF
            or 0x2600 <= code <= 0x27BF
            or code in (0x200D, 0xFE0F, 0x20E3)
        )

    found = []
    for data in facts["decoded"].values():
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        if text and all(emoji(character) for character in text):
            found.append(text)
    return found


def mean_token_cost(tokenizer, characters: set[str]) -> float:
    return sum(len(tokenizer.encode(character)) for character in characters) / len(characters)


EMOJI_PRESENTATION = regex.compile(r"^\p{Emoji_Presentation}$")


def is_han_character(character: str) -> bool:
    return character == "〇" or unicodedata.name(character, "").startswith(
        ("CJK UNIFIED IDEOGRAPH-", "CJK COMPATIBILITY IDEOGRAPH-")
    )


def token_profile(tokens: set[bytes]) -> dict:
    single_han: set[str] = set()
    single_kana: set[str] = set()
    multi_han = 0
    emoji_tokens = 0
    emoji_unique: set[str] = set()
    for data in tokens:
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        if len(text) == 1 and (0x3040 <= ord(text) <= 0x309F or 0x30A0 <= ord(text) <= 0x30FF):
            single_kana.add(text)
        if text and all(is_han_character(character) for character in text):
            if len(text) == 1:
                single_han.add(text)
            else:
                multi_han += 1
        stripped = text.lstrip(" ")
        if len(stripped) == 1 and EMOJI_PRESENTATION.match(stripped):
            emoji_tokens += 1
            emoji_unique.add(stripped)
    level1, level2 = gb2312_chars()
    return {
        "single_han": single_han,
        "single_kana": single_kana,
        "multi_han": multi_han,
        "gb1": len(level1 & single_han),
        "gb2": len(level2 & single_han),
        "emoji_tokens": emoji_tokens,
        "emoji_unique": len(emoji_unique),
        "leading_space": sum(1 for data in tokens if data.startswith(b" ")),
        "max_len": max(len(data) for data in tokens),
    }


def load_selective(path: Path):
    import sys

    root = str(HERE.parents[1])
    if root not in sys.path:
        sys.path.insert(0, root)
    from analysis.selective_tokenizer_runtime import SelectiveTokenizer

    return SelectiveTokenizer.load(path)


def load_qwen4() -> tuple[dict[bytes, int], str, dict[str, int]]:
    ranks: dict[bytes, int] = {}
    for line in (QWEN4 / "tiktoken.model").read_text().splitlines():
        encoded, raw_rank = line.split()
        ranks[base64.b64decode(encoded, validate=True)] = int(raw_rank)
    config = json.loads((QWEN4 / "tokenizer_config.json").read_text())
    special = {token["content"]: int(token_id) for token_id, token in config["added_tokens_decoder"].items()}
    return ranks, config["pretokenize_regex"], special


class Qwen4Encoder:
    def __init__(self) -> None:
        import tiktoken

        ranks, pattern, special = load_qwen4()
        self.tokens = set(ranks)
        self.encoding = tiktoken.Encoding(name="qwen4", pat_str=pattern, mergeable_ranks=ranks, special_tokens=special)

    def encode(self, text: str) -> list[int]:
        return self.encoding.encode(text, allowed_special="all")

    def decode(self, ids: list[int]) -> str:
        return self.encoding.decode(ids)


SAMPLES = {
    "英文段落": "The quick brown fox jumps over the lazy dog. Tokenization decides how many steps a language model must take to read a text, so small vocabularies trade memory for sequence length.",
    "中文段落": "人工智能正在改变软件开发的方式。大语言模型可以阅读代码、解释错误并生成测试，但推理成本仍然是端侧部署的主要障碍。",
    "聊天气泡": "<|im_start|>user\n请用 Python 写一个二分查找函数。<|im_end|>\n<|im_start|>assistant\n",
    "Python 代码": "def binary_search(items: list[int], target: int) -> int:\n    lo, hi = 0, len(items) - 1\n    while lo <= hi:\n        mid = (lo + hi) // 2\n        if items[mid] == target:\n            return mid\n        if items[mid] < target:\n            lo = mid + 1\n        else:\n            hi = mid - 1\n    return -1\n",
    "JSON": '{"name":"MNN-Pocket","vocab_size":65536,"special_tokens":["<|im_start|>","<|im_end|>"],"on_device":true}',
    "数字与日期": "2026-12-14 3.1415926535 1,234,567 65,536",
    "Emoji": "👍🏽 🚀 😀 🇨🇳 👨‍👩‍👧‍👦",
    "组合附加符号": "q\u0307 e\u0301 n\u0303",
    "空白缩进": "line one\n    indented line\n\t\ttabbed\n\n\n",
}


def compression(tokenizer: ByteLevelBPE, qwen3: ByteLevelBPE | None, selective, qwen4: Qwen4Encoder) -> None:
    print("\n[compression: tokens per sample, bytes/token in brackets]")
    header = f"{'sample':<14}{'bytes':>6}{'chars':>6}{'pocket':>18}"
    if qwen3:
        header += f"{'qwen3':>18}"
    header += f"{'qwen4':>18}"
    if selective:
        header += f"{'selective':>18}"
    if qwen3:
        header += f"{'vs qwen3':>10}"
    print(header)
    total = Counter()
    for name, text in SAMPLES.items():
        raw = len(text.encode("utf-8"))
        pocket_ids = tokenizer.encode(text)
        if tokenizer.decode(pocket_ids) != tokenizer.normalize(text):
            raise ValueError(f"roundtrip failed on {name!r}")
        qwen3_ids = qwen3.encode(text) if qwen3 else None
        qwen4_ids = qwen4.encode(text)
        selective_ids = selective.encode(text, allowed_special="all") if selective else None
        cell = lambda ids: f"{len(ids)} ({raw / len(ids):.2f})"
        line = f"{name:<14}{raw:>6}{len(text):>6}{cell(pocket_ids):>18}"
        if qwen3_ids is not None:
            line += f"{cell(qwen3_ids):>18}"
        line += f"{cell(qwen4_ids):>18}"
        if selective_ids is not None:
            line += f"{cell(selective_ids):>18}"
        if qwen3_ids is not None:
            line += f"{len(pocket_ids) / len(qwen3_ids) - 1:>+9.1%}"
            total["pocket"] += len(pocket_ids)
            total["qwen3"] += len(qwen3_ids)
            total["qwen4"] += len(qwen4_ids)
            total["bytes"] += raw
            if selective_ids is not None:
                total["selective"] += len(selective_ids)
        print(line)
    if qwen3:
        line = (
            f"合计 {total['bytes']} bytes: pocket {total['pocket']} ({total['bytes'] / total['pocket']:.2f} b/t), "
            f"qwen3 {total['qwen3']} ({total['bytes'] / total['qwen3']:.2f} b/t), "
            f"qwen4 {total['qwen4']} ({total['bytes'] / total['qwen4']:.2f} b/t)"
        )
        if selective:
            line += f", selective {total['selective']} ({total['bytes'] / total['selective']:.2f} b/t)"
        print(line)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=HERE, help="directory with the MNN-Pocket tokenizer files")
    parser.add_argument("--qwen3", type=Path, default=QWEN3, help="Qwen3-0.6B tokenizer.json for the lineage check")
    args = parser.parse_args()

    tokenizer = ByteLevelBPE.from_file(args.dir / "tokenizer.json")
    config = json.loads((args.dir / "config.json").read_text())
    tokenizer_config = json.loads((args.dir / "tokenizer_config.json").read_text())
    qwen4 = Qwen4Encoder()
    qwen3 = ByteLevelBPE.from_file(args.qwen3) if args.qwen3.exists() else None
    selective = load_selective(SELECTIVE) if SELECTIVE.exists() else None

    print(f"Unicode {unicodedata.unidata_version}")
    print(f"base tokens: {len(tokenizer.vocab):,}")
    print(f"merges: {len(tokenizer.merges):,}")
    print(f"added tokens: {len(tokenizer.added):,}")
    print(f"total ids: {len(tokenizer.vocab) + len(tokenizer.added):,}")
    print(f"pretokenizer regex: {tokenizer.pattern.pattern}")
    print(f"normalizer: {tokenizer.spec['normalizer']}")
    print(f"model_max_length: {tokenizer_config['model_max_length']:,}")
    print(f"config max_position_embeddings: {config['max_position_embeddings']:,}")

    # Structure: base ids are 0..N-1, N = 256 bytes + merges, merge i owns id 256+i.
    assert len(tokenizer.vocab) == 256 + len(tokenizer.merges)
    assert sorted(tokenizer.vocab.values()) == list(range(len(tokenizer.vocab)))
    assert len(tokenizer.reverse_vocab) == len(tokenizer.vocab)
    for rank, (left, right) in enumerate(tokenizer.merges):
        assert tokenizer.vocab[left + right] == 256 + rank
    bases = [tokenizer.token_bytes(token) for token in tokenizer.vocab]
    assert len(set(bases)) == len(bases)
    single_bytes = [data for data in bases if len(data) == 1]
    assert len(single_bytes) == 256
    assert {token for token in tokenizer.added_by_text} == {token["content"] for token in tokenizer.spec["added_tokens"]}
    assert max(tokenizer.vocab.values()) < min(tokenizer.added)
    assert all(token not in tokenizer.vocab for token in tokenizer.added_by_text)

    vocab_file = json.loads((args.dir / "vocab.json").read_text())
    assert vocab_file == tokenizer.vocab
    merge_lines = (args.dir / "merges.txt").read_text().splitlines()
    assert merge_lines[0] == "#version: 0.2"
    assert [line.split(" ") for line in merge_lines[1:]] == tokenizer.merges

    facts = vocabulary_facts(tokenizer)
    print("\n[composition of the base vocabulary]")
    for group, count in facts["groups"].most_common():
        print(f"{group}: {count:,}")
    print(f"mixed-class tokens: {sum(facts['mixtures'].values()):,}")
    for classes, count in facts["mixtures"].most_common(4):
        print(f"  {' + '.join(classes)}: {count:,}")
    print(f"byte-length histogram: {dict(sorted(facts['length_histogram'].items()))}")
    longest = sorted(facts["decoded"].items(), key=lambda item: len(item[1]), reverse=True)[:5]
    print("longest tokens:", [(data.decode('utf-8', 'replace'), len(data)) for _, data in longest])
    leading_space = sum(1 for token in tokenizer.vocab if token.startswith("Ġ"))
    print(f"tokens with leading space: {leading_space:,} ({leading_space / len(tokenizer.vocab):.1%})")
    space_runs = [len(token) for token in tokenizer.vocab if token.strip("Ġ") == "" and len(token) > 1]
    print(f"pure-space tokens: {len(space_runs):,}, longest {max(space_runs)} spaces")
    print(f"tokens containing a newline: {sum(1 for token in tokenizer.vocab if 'Ċ' in token):,}")

    level1, level2 = facts["gb2312_level1"], facts["gb2312_level2"]
    print(f"single Han-character tokens: {len(facts['single_han']):,}")
    print(f"GB2312 level 1 covered: {len(level1 & facts['single_han']):,}/{len(level1):,}")
    print(f"GB2312 level 2 covered: {len(level2 & facts['single_han']):,}/{len(level2):,}")
    printable = {chr(code).encode() for code in range(0x20, 0x7F)}
    print(f"printable ASCII single-char tokens: {len(set(single_bytes) & printable)}/95")

    # Special tokens.
    print("\n[special tokens]")
    print("eos:", tokenizer_config["eos_token"], "| pad:", tokenizer_config["pad_token"], "| bos:", tokenizer_config["bos_token"], "| unk:", tokenizer_config["unk_token"])
    print("special=true:", [token["content"] for token in tokenizer.spec["added_tokens"] if token["special"]])
    print("special=false:", [token["content"] for token in tokenizer.spec["added_tokens"] if not token["special"]])
    print("additional_special_tokens:", tokenizer_config["additional_special_tokens"])

    # Lineage.
    if qwen3 is None:
        print(f"\n[lineage] skipped: {args.qwen3} not found")
    else:
        print("\n[lineage: pruned Qwen3-0.6B vocabulary?]")
        qwen3_merges = [tuple(pair) for pair in qwen3.merges]
        qwen3_rank = {pair: rank for rank, pair in enumerate(qwen3_merges)}
        pocket_merges = [tuple(pair) for pair in tokenizer.merges]
        positions = [qwen3_rank.get(pair, -1) for pair in pocket_merges]
        print(f"merges present in Qwen3: {sum(1 for p in positions if p >= 0):,}/{len(positions):,}")
        print(f"merge order preserved: {all(a < b for a, b in zip(positions, positions[1:]))}")
        qwen3_tokens = {qwen3.token_bytes(token) for token in qwen3.vocab}
        pocket_tokens = set(facts["decoded"].values())
        print(f"base tokens present in Qwen3: {len(pocket_tokens & qwen3_tokens):,}/{len(pocket_tokens):,}")
        print(f"added tokens identical to Qwen3: {[(t['content'], t['special']) for t in tokenizer.spec['added_tokens']] == [(t['content'], t['special']) for t in qwen3.spec['added_tokens']]}")
        qwen3_id_by_token = {qwen3.token_bytes(token): token_id for token, token_id in qwen3.vocab.items()}
        same_id = sum(
            1 for token, data in facts["decoded"].items() if qwen3_id_by_token.get(data) == tokenizer.vocab[token]
        )
        print(f"shared tokens keeping the same id: {same_id:,}/{len(pocket_tokens):,} (ids repacked)")
        kept = [rank for rank in positions if rank >= 0]
        deciles = Counter(rank * 10 // len(qwen3_merges) for rank in kept)
        print("retained merges per Qwen3 rank decile:", [deciles.get(decile, 0) for decile in range(10)])
        offsets = {qwen3_token["id"] - pocket_token["id"] for qwen3_token, pocket_token in zip(qwen3.spec["added_tokens"], tokenizer.spec["added_tokens"])}
        print("added-token id offset:", offsets)

        qwen3_facts = vocabulary_facts(qwen3)
        print("\n[category retention vs Qwen3]")
        for group, count in facts["groups"].most_common():
            total = qwen3_facts["groups"].get(group, 0)
            print(f"{group}: {count:,}/{total:,} ({count / total:.1%})")
        for label, level in (("level 1", level1), ("level 2", level2)):
            print(
                f"GB2312 {label}: pocket {len(level & facts['single_han']):,}/{len(level):,} "
                f"({mean_token_cost(tokenizer, level):.3f} tokens/char), "
                f"Qwen3 {len(level & qwen3_facts['single_han']):,}/{len(level):,} "
                f"({mean_token_cost(qwen3, level):.3f} tokens/char)"
            )
        print(f"single Han-character tokens: pocket {len(facts['single_han']):,}, Qwen3 {len(qwen3_facts['single_han']):,}")
        print(f"emoji-only tokens: pocket {len(emoji_only(facts)):,}, Qwen3 {len(emoji_only(qwen3_facts)):,}")

    # Overlap with Qwen4.
    pocket_tokens = set(facts["decoded"].values())
    qwen4_tokens = qwen4.tokens
    print("\n[overlap with Qwen4 base vocabulary]")
    print(f"pocket tokens also in Qwen4: {len(pocket_tokens & qwen4_tokens):,}/{len(pocket_tokens):,} ({len(pocket_tokens & qwen4_tokens) / len(pocket_tokens):.1%})")
    print(f"Qwen4 tokens also in pocket: {len(pocket_tokens & qwen4_tokens):,}/{len(qwen4_tokens):,} ({len(pocket_tokens & qwen4_tokens) / len(qwen4_tokens):.2%})")
    dropped = sorted(pocket_tokens - qwen4_tokens, key=len, reverse=True)[:8]
    print("pocket tokens absent from Qwen4 (longest):", [data.decode("utf-8", "replace") for data in dropped])

    if selective is not None:
        special_ids = set(selective.special_tokens.values())
        selective_tokens = {
            selective.decode_single_token_bytes(token_id)
            for token_id in range(selective.n_vocab)
            if token_id not in special_ids
        }
        qwen4_profile = token_profile(qwen4_tokens)
        selective_profile = token_profile(selective_tokens)
        pocket_profile = token_profile(pocket_tokens)
        lean4_entries = []
        lean4_path = SELECTIVE / "lean4.jsonl"
        if lean4_path.exists():
            lean4_entries = [
                json.loads(line)
                for line in lean4_path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
        lean4_extensions = [
            row["text"]
            for row in selective.rows
            if row["origin"] in ("catalog:lean4", "catalog:lean4:piece")
        ]
        lean4_dense = "theorem add_comm (a b : Nat) : a + b = b + a := by\n  exact Nat.add_comm a b\n#check_assertions linter.unusedVariables linter.unreachableTactic\n@[simp, implemented_by] noncomputable def foo := maxHeartbeats 400000\n#show_deprecated_modules register_tactic_tag wellFoundedRelation\n"
        print("\n[comparison with our tokenizers]")
        print(f"{'item':<26}{'Qwen4':>12}{'selective':>12}{'MNN-Pocket':>13}")
        rows = [
            ("total ids", 248320, selective.n_vocab, len(tokenizer.vocab) + len(tokenizer.added)),
            ("base tokens", len(qwen4_tokens), len(selective_tokens), len(tokenizer.vocab)),
            ("named specials", 33, len(selective.special_tokens), len(tokenizer.added)),
            ("reserved / catalog", 243, len(lean4_extensions), 0),
            ("non-byte / merges", len(qwen4_tokens) - 256, len(selective_tokens) - 256, len(tokenizer.merges)),
            ("single Han", len(qwen4_profile["single_han"]), len(selective_profile["single_han"]), len(pocket_profile["single_han"])),
            ("multi Han", qwen4_profile["multi_han"], selective_profile["multi_han"], pocket_profile["multi_han"]),
            ("single kana", len(qwen4_profile["single_kana"]), len(selective_profile["single_kana"]), len(pocket_profile["single_kana"])),
            ("GB2312 L1 single", qwen4_profile["gb1"], selective_profile["gb1"], pocket_profile["gb1"]),
            ("GB2312 L2 single", qwen4_profile["gb2"], selective_profile["gb2"], pocket_profile["gb2"]),
            ("emoji tokens/unique", f"{qwen4_profile['emoji_tokens']}/{qwen4_profile['emoji_unique']}", f"{selective_profile['emoji_tokens']}/{selective_profile['emoji_unique']}", f"{pocket_profile['emoji_tokens']}/{pocket_profile['emoji_unique']}"),
            ("leading-space tokens", qwen4_profile["leading_space"], selective_profile["leading_space"], pocket_profile["leading_space"]),
            ("longest token bytes", qwen4_profile["max_len"], selective_profile["max_len"], pocket_profile["max_len"]),
        ]
        for label, *values in rows:
            print(f"{label:<26}{values[0]:>12,}{values[1]:>12,}{values[2]:>13,}" if all(isinstance(value, int) for value in values) else f"{label:<26}{str(values[0]):>12}{str(values[1]):>12}{str(values[2]):>13}")
        print("embedding params at hidden 896:", {name: count * 896 for name, count in (("qwen4", 248320), ("selective", selective.n_vocab), ("pocket", len(tokenizer.vocab) + len(tokenizer.added)))})
        print(f"selective tokens also in Qwen4: {len(selective_tokens & qwen4_tokens):,}/{len(selective_tokens):,}")
        print(f"selective tokens also in pocket: {len(selective_tokens & pocket_tokens):,}/{len(selective_tokens):,}")
        qwen4_rank_by_token = {data: token_id for data, token_id in load_qwen4()[0].items()}
        same_qwen4 = sum(
            1
            for row in selective.rows
            if qwen4_rank_by_token.get(bytes.fromhex(row["bytes_hex"])) == row["id"]
        )
        print(f"selective ids shared with Qwen4: {same_qwen4:,}/{len(selective_tokens):,}")
        print("\n[Lean 4]")
        for name, encoder in (("pocket", tokenizer), ("qwen3", qwen3), ("qwen4", qwen4), ("selective", selective)):
            if encoder is None:
                continue
            dense = len(encoder.encode(lean4_dense))
            catalog = sum(len(encoder.encode(entry["text"])) for entry in lean4_entries)
            singles = sum(1 for entry in lean4_entries if len(encoder.encode(entry["text"])) == 1)
            print(f"{name}: dense sample {dense} tokens; {len(lean4_entries)} catalog strings {catalog} ids ({singles} single-token)")
        example = "hello world 人工智能"
        print("\nmixed example:", {name: [encoder.decode([token_id]) for token_id in encoder.encode(example)] for name, encoder in (("pocket", tokenizer), ("qwen4", qwen4), ("selective", selective))})

    compression(tokenizer, qwen3, selective, qwen4)

    print("\n[sample encodings (pocket)]")
    for name in ("中文段落", "Python 代码", "JSON"):
        text = SAMPLES[name]
        ids = tokenizer.encode(text)
        tokens = [tokenizer.decode([token_id]) for token_id in ids]
        print(f"{name}: {len(ids)} tokens")
        print("  ", tokens[:28])


if __name__ == "__main__":
    main()
