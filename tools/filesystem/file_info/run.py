#!/usr/bin/env python3
"""file_info — Returns file/directory metadata."""

import json
import mimetypes
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from path_validator import validate_path


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    path = input_data.get("path", "").strip()
    if not path:
        json.dump({"error": "No path provided"}, sys.stdout)
        sys.exit(1)

    # Validate path
    allowed, canonical, error = validate_path(path)
    if not allowed:
        json.dump({"path": path, "exists": False, "error": error}, sys.stdout)
        sys.exit(1)

    if not os.path.exists(canonical):
        json.dump({"path": path, "exists": False}, sys.stdout)
        sys.exit(0)

    try:
        stat = os.stat(canonical)

        # Type
        if os.path.islink(canonical):
            file_type = "symlink"
        elif os.path.isdir(canonical):
            file_type = "directory"
        elif os.path.isfile(canonical):
            file_type = "file"
        else:
            file_type = "unknown"

        # Dates
        created = ""
        if hasattr(stat, 'st_birthtime'):
            created = datetime.fromtimestamp(stat.st_birthtime, tz=timezone.utc).isoformat()
        modified = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat()

        # Permissions
        permissions = oct(stat.st_mode)[-3:]

        # MIME type
        mime_type = ""
        if file_type == "file":
            mime_type = mimetypes.guess_type(canonical)[0] or ""

        json.dump({
            "path": path,
            "exists": True,
            "type": file_type,
            "size_bytes": stat.st_size,
            "created": created,
            "modified": modified,
            "permissions": permissions,
            "mime_type": mime_type,
        }, sys.stdout)

    except Exception as e:
        json.dump({"path": path, "exists": True, "error": str(e)}, sys.stdout)
        sys.exit(1)


if __name__ == "__main__":
    main()
