#!/usr/bin/env python3
"""read_file — Reads file contents with path sandbox validation."""

import json
import mimetypes
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from path_validator import validate_read


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    path = input_data.get("path", "").strip()
    encoding = input_data.get("encoding", "utf-8")
    max_lines = input_data.get("max_lines", 0)

    if not path:
        json.dump({"error": "No path provided"}, sys.stdout)
        sys.exit(1)

    # Validate path
    allowed, canonical, error = validate_read(path)
    if not allowed:
        print(error, file=sys.stderr)
        sys.exit(1)

    if not os.path.isfile(canonical):
        print(f"Datei nicht gefunden: {path}", file=sys.stderr)
        sys.exit(1)

    size_bytes = os.path.getsize(canonical)

    # Read file
    try:
        with open(canonical, "r", encoding=encoding, errors="replace") as f:
            if max_lines > 0:
                lines = []
                for i, line in enumerate(f):
                    if i >= max_lines:
                        break
                    lines.append(line)
                content = "".join(lines)
            else:
                content = f.read()
    except UnicodeDecodeError:
        # Fallback to latin-1
        with open(canonical, "r", encoding="latin-1") as f:
            if max_lines > 0:
                lines = []
                for i, line in enumerate(f):
                    if i >= max_lines:
                        break
                    lines.append(line)
                content = "".join(lines)
            else:
                content = f.read()

    line_count = content.count("\n") + (1 if content and not content.endswith("\n") else 0)
    mime_type = mimetypes.guess_type(canonical)[0] or "application/octet-stream"

    json.dump({
        "content": content,
        "size_bytes": size_bytes,
        "line_count": line_count,
        "mime_type": mime_type,
    }, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
