"""Count the base classes of the vendored Qwen4 tokenizer."""

import ast
import base64
from collections import Counter
import json
from pathlib import Path
import unicodedata


SOURCE = Path(__file__).resolve().parents[1] / "assets" / "qwen4-35b-a3b"
UNICODE_GROUPS = {
    "L": "letter",
    "N": "number",
    "P": "punctuation",
    "S": "symbol",
    "M": "combining_mark",
}


def character_class(character: str) -> str:
    if character.isspace():
        return "whitespace"
    if character == "〇" or unicodedata.name(character, "").startswith(
        ("CJK UNIFIED IDEOGRAPH-", "CJK COMPATIBILITY IDEOGRAPH-")
    ):
        return "han_ideograph"
    return UNICODE_GROUPS.get(unicodedata.category(character)[0], "other")


def token_character_classes(text: str) -> list[str]:
    return sorted({character_class(character) for character in text})


def special_token_settings() -> tuple[int, dict[int, str]]:
    # Read the reserve count without importing or executing the upstream code.
    module = ast.parse((SOURCE / "tokenization_qwen4.py").read_bytes())
    tokenizer = next(
        node for node in module.body
        if isinstance(node, ast.ClassDef) and node.name == "Qwen4Tokenizer"
    )
    special_slots = next(
        ast.literal_eval(node.value)
        for node in tokenizer.body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "num_reserved_special_tokens"
            for target in node.targets
        )
    )
    config = json.loads((SOURCE / "tokenizer_config.json").read_bytes())
    named_tokens = {
        int(token_id): token["content"]
        for token_id, token in config["added_tokens_decoder"].items()
    }
    return special_slots, named_tokens


def inventory() -> None:
    groups: Counter[str] = Counter()
    mixtures: Counter[tuple[str, ...]] = Counter()
    ranks = set()
    byte_sequences = set()

    for line in (SOURCE / "tiktoken.model").read_bytes().splitlines():
        encoded, raw_rank = line.split()
        rank = int(raw_rank)
        token = base64.b64decode(encoded, validate=True)
        if rank in ranks or token in byte_sequences or not token:
            raise ValueError(f"Duplicate rank, duplicate bytes, or empty token at rank {rank}")
        ranks.add(rank)
        byte_sequences.add(token)
        try:
            text = token.decode("utf-8")
        except UnicodeDecodeError:
            groups["byte_fragment"] += 1
            continue

        classes = tuple(token_character_classes(text))
        if len(classes) == 1:
            groups[classes[0]] += 1
        else:
            groups["mixed"] += 1
            mixtures[classes] += 1

    if ranks != set(range(len(ranks))) or sum(groups.values()) != len(ranks):
        raise ValueError("Ordinary ranks or base classes do not cover the vocabulary")
    single_bytes = {token for token in byte_sequences if len(token) == 1}
    if len(single_bytes) != 256:
        raise ValueError("The vocabulary is missing required single-byte tokens")

    special_slots, named_specials = special_token_settings()
    first_special = len(ranks)
    if not named_specials.keys() <= set(range(first_special, first_special + special_slots)):
        raise ValueError("Named special tokens fall outside the special ID range")

    print(f"Unicode {unicodedata.unidata_version}")
    print(f"Ordinary tokens: {len(ranks):,}")
    print(f"Single-byte tokens (cross-cutting): {len(single_bytes):,}")
    for group, count in sorted(groups.items()):
        print(f"{group}: {count:,}")
    print(f"Named special tokens: {len(named_specials):,}")
    print(f"Reserved special IDs: {special_slots - len(named_specials):,}")
    print(f"Total classified IDs: {sum(groups.values()) + special_slots:,}")
    print("Most common mixtures:")
    for classes, count in mixtures.most_common(5):
        print(f"{' + '.join(classes)}: {count:,}")


if __name__ == "__main__":
    inventory()
