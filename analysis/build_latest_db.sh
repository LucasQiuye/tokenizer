#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

CACHE=${CACHE:-$PWD/.cache/tokenizer}
DATABASE=${DATABASE:-$PWD/token-tags.duckdb}
DUCKDB=${DUCKDB:-duckdb}
V1=${V1:-$CACHE/v1.duckdb}

# v1 scripts refresh their own v1 report files; preserve the v2 docs.
doc_backup=$(mktemp -d)
cp semantic-coverage.md tag-pdca.md "$doc_backup"/
trap 'cp "$doc_backup"/semantic-coverage.md "$doc_backup"/tag-pdca.md ./; rm -rf "$doc_backup"' EXIT

python3 fetch_v1_inputs.py --cache "$CACHE"
rm -f "$V1"

echo "== v1: base vocabulary and pilot evidence =="
python3 build_token_tags.py --output "$V1"
echo "== v1: CEDICT and WordNet tags =="
python3 batch_semantic_tags.py --database "$V1" \
    --cedict "$CACHE/cedict.gz" --wordnet "$CACHE/wordnet.zip"
echo "== v1: Chinese lengths =="
python3 tag_chinese_length.py --database "$V1"
echo "== v1: language lengths =="
python3 tag_language_lengths.py --database "$V1" --wordnet "$CACHE/wordnet.zip"
echo "== v1: refine dictionaries and normal forms =="
python3 refine_token_tags.py --database "$V1" \
    --cedict "$CACHE/cedict.gz" --wordnet "$CACHE/wordnet.zip" --sources "$CACHE/sources"

echo "== v2: migrations and gates =="
tmp="$DATABASE.tmp"
rm -f "$tmp"
DUCKDB="$DUCKDB" SOURCE="$V1" TARGET="$tmp" ./rebuild-v2.sh
mv "$tmp" "$DATABASE"
python3 check_schema.py --database "$DATABASE"
python3 check_tokenizer_gate.py --database "$DATABASE"

echo "== generated tokenizer and web data =="
python3 build_selective_tokenizer.py --database "$DATABASE"
python3 check_selective_tokenizer.py
python3 ../web/scripts/export-tokens.py --database "$DATABASE"
python3 ../web/scripts/export-selective-vocab.py
echo "latest database: $DATABASE"
