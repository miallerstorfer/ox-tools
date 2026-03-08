#!/bin/bash
set -eo pipefail
INPUT=$(cat)

PATTERN=$(echo "$INPUT" | jq -r '.pattern')
SEARCH_PATH=$(echo "$INPUT" | jq -r '.path // "."')
GLOB_FILTER=$(echo "$INPUT" | jq -r '.glob // ""')
CONTEXT=$(echo "$INPUT" | jq -r '.context_lines // 0')
MAX_RESULTS=$(echo "$INPUT" | jq -r '.max_results // 50')
CASE_SENSITIVE=$(echo "$INPUT" | jq -r '.case_sensitive // true')

# Temp-Datei für rg-Output
RG_TMPFILE=$(mktemp)
trap "rm -f $RG_TMPFILE" EXIT

# rg-Argumente als Array (kein eval nötig)
set +u
ARGS=()
ARGS+=(--json)
ARGS+=(-C "$CONTEXT")
ARGS+=(-m "$MAX_RESULTS")

if [ "$CASE_SENSITIVE" = "false" ]; then
    ARGS+=(-i)
fi

if [ -n "$GLOB_FILTER" ]; then
    ARGS+=(--glob "$GLOB_FILTER")
fi

ARGS+=("--")
ARGS+=("$PATTERN")
ARGS+=("$SEARCH_PATH")
set -u

# rg ausführen (exit code 1 = keine Matches)
rg "${ARGS[@]}" > "$RG_TMPFILE" 2>/dev/null || true

MATCHES="[]"
TOTAL=0

if [ -s "$RG_TMPFILE" ]; then
    MATCHES=$(jq -s '[
        .[] | select(.type == "match") | {
            file: .data.path.text,
            line_number: .data.line_number,
            content: .data.lines.text,
            submatches: [.data.submatches[] | {start: .start, end: .end, text: .match.text}]
        }
    ] | .[0:'"$MAX_RESULTS"']' < "$RG_TMPFILE")
    TOTAL=$(echo "$MATCHES" | jq 'length')
fi

jq -n \
    --argjson matches "$MATCHES" \
    --argjson total_matches "$TOTAL" \
    '{matches: $matches, total_matches: $total_matches}'
