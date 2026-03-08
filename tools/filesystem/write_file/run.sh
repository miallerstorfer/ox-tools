#!/bin/bash
set -euo pipefail
INPUT=$(cat)

PATH_ARG=$(echo "$INPUT" | jq -r '.path')
CONTENT=$(echo "$INPUT" | jq -r '.content')
BACKUP=$(echo "$INPUT" | jq -r '.backup // false')
CREATE_DIRS=$(echo "$INPUT" | jq -r '.create_dirs // false')

BACKUP_PATH=""

# Verzeichnisse erstellen falls gewünscht
if [ "$CREATE_DIRS" = "true" ]; then
    mkdir -p "$(dirname "$PATH_ARG")"
fi

# Backup erstellen falls gewünscht
if [ "$BACKUP" = "true" ] && [ -f "$PATH_ARG" ]; then
    BACKUP_PATH="${PATH_ARG}.bak"
    cp "$PATH_ARG" "$BACKUP_PATH"
fi

# Datei schreiben
echo -n "$CONTENT" > "$PATH_ARG"

SIZE_BYTES=$(stat -f%z "$PATH_ARG" 2>/dev/null || stat -c%s "$PATH_ARG" 2>/dev/null)

jq -n \
    --arg path "$PATH_ARG" \
    --argjson size_bytes "$SIZE_BYTES" \
    --arg backup_path "$BACKUP_PATH" \
    '{path: $path, size_bytes: $size_bytes, backup_path: $backup_path}'
