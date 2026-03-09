#!/usr/bin/env python3
"""save_note — Save a note as a markdown file with YAML frontmatter."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from notes_helper import (
    slugify, note_path, ensure_notes_dir, now_iso,
    write_frontmatter, parse_frontmatter,
    MAX_NOTE_BYTES, MAX_NOTES, count_notes,
)


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    key = input_data.get("key", "").strip()
    text = input_data.get("text", "")
    tags = input_data.get("tags", [])
    append = input_data.get("append", False)

    if not key:
        json.dump({"error": "No key provided"}, sys.stdout)
        sys.exit(1)
    if not text:
        json.dump({"error": "No text provided"}, sys.stdout)
        sys.exit(1)

    slug = slugify(key)
    path = note_path(key)

    # Check size limit
    if len(text.encode("utf-8")) > MAX_NOTE_BYTES:
        json.dump({"error": f"Note too large ({len(text.encode('utf-8'))} bytes, max {MAX_NOTE_BYTES})"}, sys.stdout)
        sys.exit(1)

    ensure_notes_dir()

    now = now_iso()

    if path.exists():
        # Read existing note
        existing = path.read_text(encoding="utf-8")
        metadata, body = parse_frontmatter(existing)
        created = metadata.get("created", now)
        existing_tags = metadata.get("tags", [])

        if append:
            text = body + "\n\n" + text
            # Merge tags
            merged_tags = list(set(existing_tags + tags))
        else:
            merged_tags = tags if tags else existing_tags
    else:
        # New note — check max_notes limit
        if count_notes() >= MAX_NOTES:
            json.dump({"error": f"Max notes reached ({MAX_NOTES})"}, sys.stdout)
            sys.exit(1)
        created = now
        merged_tags = tags

    content = write_frontmatter(slug, merged_tags, created, now) + text
    path.write_text(content, encoding="utf-8")

    json.dump({
        "key": slug,
        "path": str(path),
        "created": created,
        "updated": now,
        "tags": merged_tags,
        "size_bytes": len(content.encode("utf-8")),
        "appended": append and path.exists(),
    }, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
