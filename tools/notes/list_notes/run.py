#!/usr/bin/env python3
"""list_notes — List all notes with metadata."""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from notes_helper import NOTES_DIR, parse_frontmatter


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    tag_filter = input_data.get("tag", "").strip().lower()
    sort_by = input_data.get("sort_by", "updated")
    limit = min(input_data.get("limit", 50), 500)

    if sort_by not in ("updated", "created", "key"):
        sort_by = "updated"

    notes_path = Path(NOTES_DIR)
    if not notes_path.exists():
        json.dump({"notes": [], "total": 0}, sys.stdout)
        return

    notes = []
    for f in notes_path.glob("*.md"):
        try:
            content = f.read_text(encoding="utf-8")
            metadata, body = parse_frontmatter(content)

            tags = metadata.get("tags", [])
            if tag_filter and tag_filter not in [t.lower() for t in tags]:
                continue

            first_line = body.split("\n")[0].strip() if body else ""
            if len(first_line) > 100:
                first_line = first_line[:100] + "..."

            notes.append({
                "key": metadata.get("key", f.stem),
                "tags": tags,
                "created": metadata.get("created", ""),
                "updated": metadata.get("updated", ""),
                "size_bytes": f.stat().st_size,
                "first_line": first_line,
            })
        except (OSError, UnicodeDecodeError):
            continue

    # Sort
    if sort_by == "key":
        notes.sort(key=lambda n: n["key"])
    elif sort_by == "created":
        notes.sort(key=lambda n: n["created"], reverse=True)
    else:  # updated
        notes.sort(key=lambda n: n["updated"], reverse=True)

    notes = notes[:limit]

    json.dump({
        "notes": notes,
        "total": len(notes),
    }, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
