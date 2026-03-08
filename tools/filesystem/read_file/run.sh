#!/bin/bash
set -euo pipefail
INPUT=$(cat)

PATH_ARG=$(echo "$INPUT" | jq -r '.path')
ENCODING=$(echo "$INPUT" | jq -r '.encoding // "utf-8"')
MAX_LINES=$(echo "$INPUT" | jq -r '.max_lines // 0')

if [ ! -f "$PATH_ARG" ]; then
    echo "Datei nicht gefunden: $PATH_ARG" >&2
    exit 1
fi

SIZE_BYTES=$(stat -f%z "$PATH_ARG" 2>/dev/null || stat -c%s "$PATH_ARG" 2>/dev/null)

if [ "$MAX_LINES" -gt 0 ]; then
    CONTENT=$(head -n "$MAX_LINES" "$PATH_ARG")
else
    CONTENT=$(cat "$PATH_ARG")
fi

LINE_COUNT=$(echo "$CONTENT" | wc -l | tr -d ' ')

# MIME-Type bestimmen
MIME_TYPE=$(file --brief --mime-type "$PATH_ARG" 2>/dev/null || echo "application/octet-stream")

# JSON-Output — jq escaped den Content korrekt
jq -n \
    --arg content "$CONTENT" \
    --argjson size_bytes "$SIZE_BYTES" \
    --argjson line_count "$LINE_COUNT" \
    --arg mime_type "$MIME_TYPE" \
    '{content: $content, size_bytes: $size_bytes, line_count: $line_count, mime_type: $mime_type}'
