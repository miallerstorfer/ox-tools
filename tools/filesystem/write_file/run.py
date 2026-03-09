#!/usr/bin/env python3
"""write_file — Writes content to a file with path sandbox validation."""

import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from path_validator import validate_write


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    path = input_data.get("path", "").strip()
    content = input_data.get("content", "")
    backup = input_data.get("backup", False)
    create_dirs = input_data.get("create_dirs", False)

    if not path:
        json.dump({"error": "No path provided"}, sys.stdout)
        sys.exit(1)

    # Validate path
    allowed, canonical, error = validate_write(path, len(content.encode("utf-8")))
    if not allowed:
        print(error, file=sys.stderr)
        sys.exit(1)

    # Create directories if requested
    if create_dirs:
        os.makedirs(os.path.dirname(canonical), exist_ok=True)

    # Backup if requested
    backup_path = ""
    if backup and os.path.isfile(canonical):
        backup_path = canonical + ".bak"
        shutil.copy2(canonical, backup_path)

    # Write file
    with open(canonical, "w", encoding="utf-8") as f:
        f.write(content)

    size_bytes = os.path.getsize(canonical)

    json.dump({
        "path": path,
        "size_bytes": size_bytes,
        "backup_path": backup_path,
    }, sys.stdout)


if __name__ == "__main__":
    main()
