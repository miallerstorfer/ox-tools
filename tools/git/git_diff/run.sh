#!/bin/bash
set -eo pipefail
INPUT=$(cat)

REPO_PATH=$(echo "$INPUT" | jq -r '.repo_path // "."')
STAGED=$(echo "$INPUT" | jq -r '.staged // false')
COMMIT=$(echo "$INPUT" | jq -r '.commit // ""')
STAT=$(echo "$INPUT" | jq -r '.stat // false')
FILE_PATH=$(echo "$INPUT" | jq -r '.path // ""')

cd "$REPO_PATH"

DIFF_CMD="git diff"

if [ "$STAGED" = "true" ]; then
    DIFF_CMD="$DIFF_CMD --cached"
fi

if [ -n "$COMMIT" ]; then
    DIFF_CMD="$DIFF_CMD $COMMIT"
fi

if [ "$STAT" = "true" ]; then
    DIFF_CMD="$DIFF_CMD --stat"
fi

if [ -n "$FILE_PATH" ]; then
    DIFF_CMD="$DIFF_CMD -- $FILE_PATH"
fi

DIFF_OUTPUT=$(eval $DIFF_CMD 2>/dev/null || echo "")

# Anzahl geänderter Dateien
FILES_CHANGED=0
if [ -n "$DIFF_OUTPUT" ]; then
    FILES_CHANGED=$(eval "$DIFF_CMD --name-only" 2>/dev/null | wc -l | tr -d ' ')
fi

jq -n \
    --arg diff "$DIFF_OUTPUT" \
    --argjson files_changed "$FILES_CHANGED" \
    '{diff: $diff, files_changed: $files_changed}'
