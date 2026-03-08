#!/bin/bash
set -euo pipefail
INPUT=$(cat)

REPO_PATH=$(echo "$INPUT" | jq -r '.repo_path // "."')
MESSAGE=$(echo "$INPUT" | jq -r '.message')
ADD_ALL=$(echo "$INPUT" | jq -r '.add_all // false')

cd "$REPO_PATH"

# Dateien stagen
if [ "$ADD_ALL" = "true" ]; then
    git add -A
else
    # Spezifische Dateien stagen (falls angegeben)
    FILES=$(echo "$INPUT" | jq -r '.files // [] | .[]')
    if [ -n "$FILES" ]; then
        echo "$FILES" | while read -r f; do
            git add "$f"
        done
    fi
fi

# Commit erstellen
git commit -m "$MESSAGE" >/dev/null 2>&1

# Ergebnis
COMMIT_HASH=$(git rev-parse HEAD)
FILES_COMMITTED=$(git diff-tree --no-commit-id --name-only -r HEAD | wc -l | tr -d ' ')

jq -n \
    --arg commit_hash "$COMMIT_HASH" \
    --arg message "$MESSAGE" \
    --argjson files_committed "$FILES_COMMITTED" \
    '{commit_hash: $commit_hash, message: $message, files_committed: $files_committed}'
