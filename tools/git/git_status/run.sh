#!/bin/bash
set -euo pipefail
INPUT=$(cat)

REPO_PATH=$(echo "$INPUT" | jq -r '.repo_path // "."')

cd "$REPO_PATH"

# Branch ermitteln
BRANCH=$(git branch --show-current 2>/dev/null || echo "HEAD detached")

# Staged files
STAGED=$(git diff --cached --name-only 2>/dev/null | jq -R -s 'split("\n") | map(select(. != ""))')

# Modified files (unstaged)
MODIFIED=$(git diff --name-only 2>/dev/null | jq -R -s 'split("\n") | map(select(. != ""))')

# Untracked files
UNTRACKED=$(git ls-files --others --exclude-standard 2>/dev/null | jq -R -s 'split("\n") | map(select(. != ""))')

# Dirty-Status
CLEAN=true
if [ "$(git status --porcelain 2>/dev/null | head -1)" != "" ]; then
    CLEAN=false
fi

jq -n \
    --arg branch "$BRANCH" \
    --argjson staged "$STAGED" \
    --argjson modified "$MODIFIED" \
    --argjson untracked "$UNTRACKED" \
    --argjson clean "$CLEAN" \
    '{branch: $branch, staged: $staged, modified: $modified, untracked: $untracked, clean: $clean}'
