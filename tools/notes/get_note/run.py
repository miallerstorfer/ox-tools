#!/usr/bin/env python3
"""get_note — Retrieve a note by key."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from notes_helper import slugify, note_path, parse_frontmatter


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    key = input_data.get("key", "").strip()
    if not key:
        json.dump({"error": "No key provided"}, sys.stdout)
        sys.exit(1)

    slug = slugify(key)
    path = note_path(key)

    if not path.exists():
        json.dump({"error": f"Note not found: {slug}"}, sys.stdout)
        sys.exit(1)

    content = path.read_text(encoding="utf-8")
    metadata, body = parse_frontmatter(content)

    json.dump({
        "key": slug,
        "text": body,
        "tags": metadata.get("tags", []),
        "created": metadata.get("created", ""),
        "updated": metadata.get("updated", ""),
    }, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
