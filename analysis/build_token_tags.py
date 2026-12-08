"""v1 build pipeline for the Qwen4 vocabulary and tag evidence.

The current database uses the v2 normalized schema. Use
analysis/rebuild-v2.sh (with the v1 database as source) or
analysis/schema-v2.sql for the current structure.
"""

import argparse
import base64
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

from token_inventory import SOURCE, special_token_settings, token_character_classes


ANALYSIS = Path(__file__).resolve().parent
STORAGE_CONFIG = {"storage_compatibility_version": "v1.5.0", "lambda_syntax": "ENABLE_SINGLE_ARROW"}
QWEN_REVISION = "849378c8db0d4537b7c6731738147378729d8920"
SOURCE_HASHES = {
    "tiktoken.model": "0962a705e31bbe4a227efd28017240ad97378a5aeb16ea0fa0b818048dda7315",
    "tokenizer_config.json": "905ca410d792e6ac350c8b3047f49ea51ab5e9a2e83f054226a68cf458112d15",
    "tokenization_qwen4.py": "ce4252e2cbc736892abbb28b20270c3aa72246c42699367d926de1128e6eaa18",
}
SCHEMA = """
CREATE TABLE tokens (
    token_id INTEGER PRIMARY KEY,
    source_rank INTEGER UNIQUE,
    source_revision VARCHAR NOT NULL,
    token_bytes BLOB,
    token_text VARCHAR,
    character_classes VARCHAR[] NOT NULL,
    reviews STRUCT(scope VARCHAR, status VARCHAR, reason VARCHAR)[] NOT NULL DEFAULT []
);
CREATE TABLE token_tags (
    token_id INTEGER,
    tag_id VARCHAR NOT NULL,
    evidence STRUCT(source_id VARCHAR, source VARCHAR, locator VARCHAR, method VARCHAR, details JSON)[]
        NOT NULL DEFAULT [],
    PRIMARY KEY (token_id, tag_id)
);
"""


def load_vocabulary(connection: duckdb.DuckDBPyConnection, classified: Path) -> int:
    with (SOURCE / "tiktoken.model").open("rb") as vocabulary, classified.open("w", encoding="utf-8") as output:
        for line in vocabulary:
            encoded, rank = line.split()
            token = base64.b64decode(encoded, validate=True)
            if not token:
                raise ValueError(f"Empty ordinary token at rank {int(rank)}")
            try:
                token_text = token.decode("utf-8")
            except UnicodeDecodeError:
                token_text = None
            classes = token_character_classes(token_text) if token_text is not None else []
            output.write(json.dumps({
                "source_rank": int(rank), "encoded": encoded.decode("ascii"),
                "token_text": token_text, "classes": classes,
            }, ensure_ascii=False) + "\n")
    connection.execute("""
        CREATE TEMP TABLE ordinary_input AS
        SELECT * FROM read_json(?, format = 'newline_delimited',
                                columns = {'source_rank': 'INTEGER', 'encoded': 'VARCHAR',
                                           'token_text': 'VARCHAR', 'classes': 'VARCHAR[]'})
    """, [str(classified)])
    connection.execute("""
        INSERT INTO tokens (token_id, source_rank, source_revision, token_bytes,
                            token_text, character_classes)
        SELECT source_rank, source_rank, ?, from_base64(encoded), token_text, classes
        FROM ordinary_input ORDER BY source_rank
    """, [QWEN_REVISION])
    connection.execute("""
        INSERT INTO token_tags (token_id, tag_id)
        SELECT source_rank, 'base.' || CASE
            WHEN token_text IS NULL THEN 'byte_fragment'
            WHEN len(classes) = 1 THEN classes[1]
            WHEN len(classes) > 1 THEN 'mixed'
            ELSE error('Empty ordinary token')
        END
        FROM ordinary_input ORDER BY source_rank
    """)
    count, first, last, unique_bytes, single_bytes = connection.execute("""
        SELECT count(*), min(source_rank), max(source_rank), count(DISTINCT token_bytes),
               count(*) FILTER (WHERE octet_length(token_bytes) = 1)
        FROM tokens
    """).fetchone()
    if first != 0 or last != count - 1 or unique_bytes != count or single_bytes != 256:
        raise ValueError("Ordinary vocabulary integrity check failed")

    slots, named_tokens = special_token_settings()
    special_ids = range(count, count + slots)
    if not named_tokens.keys() <= set(special_ids):
        raise ValueError("Named special token IDs fall outside the special range")
    connection.executemany(
        "INSERT INTO tokens (token_id, source_revision, token_text, character_classes)"
        " VALUES (?, ?, ?, [])",
        [
            (token_id, QWEN_REVISION, named_tokens.get(token_id, f"<|reserved_token_{token_id}|>"))
            for token_id in special_ids
        ],
    )
    connection.executemany(
        "INSERT INTO token_tags (token_id, tag_id) VALUES (?, ?)",
        [
            (token_id, "base.special_named" if token_id in named_tokens else "base.special_reserved")
            for token_id in special_ids
        ],
    )
    return count + slots


def load_semantic_evidence(connection: duckdb.DuckDBPyConnection) -> None:
    education = json.loads((ANALYSIS / "education-compound-tags.json").read_text(encoding="utf-8"))
    pilot = json.loads((ANALYSIS / "pilot-token-tags.json").read_text(encoding="utf-8"))
    if education["qwen_revision"] != QWEN_REVISION:
        raise ValueError("Education evidence was collected for a different vocabulary revision")
    sources = {**education["sources"], "pilot": {"method": "manual_exact_sample"}}
    evidence_rows = []
    review_rows = []
    for record in education["records"]:
        rank = record["source_rank"]
        token = connection.execute("SELECT token_text FROM tokens WHERE source_rank = ?", [rank]).fetchone()
        if token != (record["token_text"],):
            raise ValueError(f"Education evidence disagrees with vocabulary at rank {rank}")
        review_rows.append((rank, record["status"], record.get("reason")))
        if record["status"] == "tagged":
            evidence = record["evidence"]
            evidence_rows.extend((rank, tag_id, evidence["source"], evidence) for tag_id in record["tag_ids"])
    for record in pilot:
        token_text = record["token_text"]
        (rank,) = connection.execute(
            "SELECT source_rank FROM tokens WHERE token_text = ? AND source_rank IS NOT NULL",
            [token_text],
        ).fetchone()
        evidence_rows.extend(
            (rank, tag_id, "pilot", {"token_text": token_text})
            for tag_id in record["tag_ids"]
        )
    connection.execute("""
        CREATE TEMP TABLE input_evidence (
            token_id INTEGER, tag_id VARCHAR, source_id VARCHAR, source VARCHAR,
            locator VARCHAR, method VARCHAR, details JSON,
            PRIMARY KEY (token_id, tag_id, source_id)
        );
        CREATE TEMP TABLE input_reviews (token_id INTEGER PRIMARY KEY, status VARCHAR, reason VARCHAR);
    """)
    nested_evidence = []
    for rank, tag_id, source_id, record in evidence_rows:
        source_details = sources[source_id]
        attachment = source_details.get("attachments", {}).get(record.get("attachment"), {})
        locator = f"row {record['row']}" if "row" in record else None
        details = json.dumps({"source_details": source_details, "record": record}, ensure_ascii=False)
        nested_evidence.append((
            rank, tag_id, source_id, attachment.get("url", source_details.get("url")),
            locator, source_details.get("method", "exact_evidence_match"), details,
        ))
    connection.executemany("INSERT INTO input_evidence VALUES (?, ?, ?, ?, ?, ?, ?)", nested_evidence)
    connection.executemany("INSERT INTO input_reviews VALUES (?, ?, ?)", review_rows)
    connection.execute("""
        INSERT INTO token_tags
        SELECT token_id, tag_id,
               list(struct_pack(source_id := source_id, source := source, locator := locator,
                                method := method, details := details) ORDER BY source_id)
        FROM input_evidence GROUP BY token_id, tag_id;
        UPDATE tokens
        SET reviews = [struct_pack(scope := 'education', status := review.status, reason := review.reason)]
        FROM input_reviews AS review WHERE tokens.token_id = review.token_id;
    """)


def build(output: Path) -> None:
    if output.exists():
        raise FileExistsError(f"Database already exists: {output}")
    for filename, digest in SOURCE_HASHES.items():
        if hashlib.sha256((SOURCE / filename).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Official tokenizer file does not match registry revision: {filename}")
    with TemporaryDirectory(prefix=".token-tags-", dir=output.parent) as directory:
        staging = Path(directory) / output.name
        with duckdb.connect(str(staging), config=STORAGE_CONFIG) as connection:
            connection.execute(SCHEMA)
            total = load_vocabulary(connection, Path(directory) / "vocabulary.ndjson")
            load_semantic_evidence(connection)
            connection.execute((ANALYSIS / "tag-catalog.sql").read_text(encoding="utf-8"))
            if connection.execute("""
                SELECT 1 FROM token_tags AS hits
                LEFT JOIN tag_definitions AS defs USING (tag_id)
                LEFT JOIN tokens USING (token_id)
                WHERE tokens.token_id IS NULL OR defs.tag_id IS NULL OR NOT defs.assignable
                   OR (starts_with(hits.tag_id, 'base.') <> (defs.dimension = '基础类别'))
                LIMIT 1
            """).fetchone():
                raise ValueError("Assigned tag is missing from the correct tag dimension")
            if connection.execute("""
                SELECT 1 FROM tokens
                LEFT JOIN token_tags AS labels
                  ON tokens.token_id = labels.token_id AND starts_with(labels.tag_id, 'base.')
                GROUP BY tokens.token_id HAVING count(labels.tag_id) <> 1 LIMIT 1
            """).fetchone():
                raise ValueError("A token must have exactly one basic tag")
            semantic_tokens, semantic_tags = connection.execute("""
                SELECT count(DISTINCT token_id), count(*)
                FROM token_tags WHERE NOT starts_with(tag_id, 'base.')
            """).fetchone()
        # Publish the closed database and preserve any catalog already at the destination.
        output.hardlink_to(staging)
    print(f"{output}: {total:,} base tags, {semantic_tags:,} semantic tags across {semantic_tokens:,} tokens")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ANALYSIS / "token-tags.duckdb")
    build(parser.parse_args().output.resolve())
