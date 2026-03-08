#!/bin/bash
set -euo pipefail
INPUT=$(cat)

REPO_PATH=$(echo "$INPUT" | jq -r '.repo_path // "."')
LIMIT=$(echo "$INPUT" | jq -r '.limit // 10')
AUTHOR=$(echo "$INPUT" | jq -r '.author // ""')
SINCE=$(echo "$INPUT" | jq -r '.since // ""')

cd "$REPO_PATH"

# Strukturiertes Format: hash|author|date|subject
LOG_ARGS=("--format=%H|%an|%aI|%s" "-n" "$LIMIT")

if [ -n "$AUTHOR" ]; then
    LOG_ARGS+=("--author=$AUTHOR")
fi

if [ -n "$SINCE" ]; then
    LOG_ARGS+=("--since=$SINCE")
fi

COMMITS="[]"
TOTAL=0

if LOG_OUTPUT=$(git log "${LOG_ARGS[@]}" 2>/dev/null); then
    if [ -n "$LOG_OUTPUT" ]; then
        COMMITS=$(echo "$LOG_OUTPUT" | while IFS='|' read -r hash author date subject; do
            jq -n \
                --arg hash "$hash" \
                --arg author "$author" \
                --arg date "$date" \
                --arg subject "$subject" \
                '{hash: $hash, author: $author, date: $date, subject: $subject}'
        done | jq -s '.')
        TOTAL=$(echo "$COMMITS" | jq 'length')
    fi
fi

jq -n \
    --argjson commits "$COMMITS" \
    --argjson total "$TOTAL" \
    '{commits: $commits, total: $total}'
