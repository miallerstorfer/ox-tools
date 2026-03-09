#!/usr/bin/env python3
"""diff — Compare files, texts, or JSON objects."""

import difflib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "filesystem" / "_shared"))
from path_validator import validate_read


def _compare_text(text_a: str, text_b: str, context: int) -> dict:
    lines_a = text_a.splitlines(keepends=True)
    lines_b = text_b.splitlines(keepends=True)

    diff = list(difflib.unified_diff(lines_a, lines_b, fromfile="a", tofile="b", n=context))
    changes = sum(1 for line in diff if line.startswith("+") and not line.startswith("+++")) + \
              sum(1 for line in diff if line.startswith("-") and not line.startswith("---"))

    return {
        "identical": text_a == text_b,
        "changes_count": changes,
        "diff": "".join(diff),
    }


def _compare_json(obj_a, obj_b, path="") -> list:
    """Recursively compare two JSON objects. Returns list of changes."""
    changes = []

    if type(obj_a) != type(obj_b):
        changes.append({"path": path or "(root)", "type": "type_changed",
                        "old": repr(obj_a), "new": repr(obj_b)})
        return changes

    if isinstance(obj_a, dict):
        all_keys = set(list(obj_a.keys()) + list(obj_b.keys()))
        for key in sorted(all_keys):
            key_path = f"{path}.{key}" if path else key
            if key not in obj_a:
                changes.append({"path": key_path, "type": "added", "value": obj_b[key]})
            elif key not in obj_b:
                changes.append({"path": key_path, "type": "removed", "value": obj_a[key]})
            elif obj_a[key] != obj_b[key]:
                if isinstance(obj_a[key], (dict, list)) and isinstance(obj_b[key], (dict, list)):
                    changes.extend(_compare_json(obj_a[key], obj_b[key], key_path))
                else:
                    changes.append({"path": key_path, "type": "changed",
                                    "old": obj_a[key], "new": obj_b[key]})
    elif isinstance(obj_a, list):
        max_len = max(len(obj_a), len(obj_b))
        for i in range(max_len):
            idx_path = f"{path}[{i}]"
            if i >= len(obj_a):
                changes.append({"path": idx_path, "type": "added", "value": obj_b[i]})
            elif i >= len(obj_b):
                changes.append({"path": idx_path, "type": "removed", "value": obj_a[i]})
            elif obj_a[i] != obj_b[i]:
                if isinstance(obj_a[i], (dict, list)) and isinstance(obj_b[i], (dict, list)):
                    changes.extend(_compare_json(obj_a[i], obj_b[i], idx_path))
                else:
                    changes.append({"path": idx_path, "type": "changed",
                                    "old": obj_a[i], "new": obj_b[i]})
    else:
        if obj_a != obj_b:
            changes.append({"path": path or "(root)", "type": "changed",
                            "old": obj_a, "new": obj_b})

    return changes


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    operation = input_data.get("operation", "").strip()
    source_a = input_data.get("source_a", "")
    source_b = input_data.get("source_b", "")
    context = input_data.get("context_lines", 3)

    if not operation:
        json.dump({"error": "No operation specified"}, sys.stdout)
        sys.exit(1)

    if operation not in ("compare_files", "compare_text", "compare_json"):
        json.dump({"error": f"Unknown operation: {operation}"}, sys.stdout)
        sys.exit(1)

    if operation == "compare_files":
        for label, path in [("source_a", source_a), ("source_b", source_b)]:
            ok, canonical, err = validate_read(path)
            if not ok:
                json.dump({"error": f"{label}: {err}"}, sys.stdout)
                sys.exit(1)
            if not os.path.exists(canonical):
                json.dump({"error": f"{label}: File not found: {path}"}, sys.stdout)
                sys.exit(1)

        ok_a, can_a, _ = validate_read(source_a)
        ok_b, can_b, _ = validate_read(source_b)
        with open(can_a) as f:
            text_a = f.read()
        with open(can_b) as f:
            text_b = f.read()
        result = _compare_text(text_a, text_b, context)

    elif operation == "compare_text":
        result = _compare_text(source_a, source_b, context)

    elif operation == "compare_json":
        try:
            obj_a = json.loads(source_a)
        except (json.JSONDecodeError, TypeError) as e:
            json.dump({"error": f"source_a is not valid JSON: {e}"}, sys.stdout)
            sys.exit(1)
        try:
            obj_b = json.loads(source_b)
        except (json.JSONDecodeError, TypeError) as e:
            json.dump({"error": f"source_b is not valid JSON: {e}"}, sys.stdout)
            sys.exit(1)

        changes = _compare_json(obj_a, obj_b)
        result = {
            "identical": len(changes) == 0,
            "changes_count": len(changes),
            "changes": changes,
        }

    json.dump(result, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
