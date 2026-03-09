#!/usr/bin/env python3
"""move_file — Move/rename a file within allowed directories."""

import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from path_validator import validate_move


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    source = input_data.get("source", "").strip()
    destination = input_data.get("destination", "").strip()

    if not source or not destination:
        json.dump({"error": "Source and destination required"}, sys.stdout)
        sys.exit(1)

    # Validate both paths
    allowed, src_canonical, dst_canonical, error = validate_move(source, destination)
    if not allowed:
        json.dump({
            "source": source,
            "destination": destination,
            "success": False,
            "error": error,
        }, sys.stdout)
        sys.exit(1)

    # Check source exists
    if not os.path.exists(src_canonical):
        json.dump({
            "source": source,
            "destination": destination,
            "success": False,
            "error": f"Source not found: {source}",
        }, sys.stdout)
        sys.exit(1)

    # Create destination directory if needed
    dst_dir = os.path.dirname(dst_canonical)
    os.makedirs(dst_dir, exist_ok=True)

    # Move
    try:
        shutil.move(src_canonical, dst_canonical)
        json.dump({
            "source": source,
            "destination": destination,
            "success": True,
        }, sys.stdout)
    except Exception as e:
        json.dump({
            "source": source,
            "destination": destination,
            "success": False,
            "error": f"Move failed: {str(e)}",
        }, sys.stdout)
        sys.exit(1)


if __name__ == "__main__":
    main()
