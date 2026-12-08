#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

DUCKDB=${DUCKDB:-duckdb}
SOURCE=${SOURCE:-token-tags-v1.duckdb}
TARGET=${TARGET:-token-tags-v2.duckdb}

if [[ ! -f "$SOURCE" ]]; then
    echo "missing v1 source: $SOURCE" >&2
    echo "extract it from git history, for example:" >&2
    echo "  git show 71adc8c:analysis/token-tags.duckdb > analysis/token-tags-v1.duckdb" >&2
    exit 1
fi

rm -f "$TARGET"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

for file in migrate-v2/*.sql; do
    sed "s|'token-tags.duckdb'|'$SOURCE'|g" "$file" > "$work/$(basename "$file")"
    "$DUCKDB" "$TARGET" < "$work/$(basename "$file")"
done
echo "rebuilt $TARGET from $SOURCE"
