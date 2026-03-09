#!/usr/bin/env python3
"""sort_rows — Sort structured data rows by columns."""

import json
import sys


def _sort_key(row: dict, criteria: list):
    """Build a sort key tuple for a row."""
    keys = []
    for crit in criteria:
        col = crit.get("column", "")
        numeric = crit.get("numeric", False)
        val = row.get(col, "")

        if numeric:
            try:
                num = float(val) if val != "" and val is not None else float("inf")
            except (ValueError, TypeError):
                num = float("inf")
            keys.append(num)
        else:
            # Empty strings sort last
            s = str(val) if val is not None else ""
            keys.append(("" if s else "\xff", s))
    return tuple(keys)


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    data = input_data.get("data", [])
    sort_by = input_data.get("sort_by", [])

    if not isinstance(data, list):
        json.dump({"error": "data must be an array of objects"}, sys.stdout)
        sys.exit(1)

    if not sort_by:
        json.dump({"error": "No sort_by criteria provided"}, sys.stdout)
        sys.exit(1)

    # Determine sort direction — use the primary sort's order for the main sort
    # For multi-column sort, we sort stably in reverse order of criteria
    # (last criterion first, then second-to-last, etc.)
    # This leverages Python's stable sort guarantee.
    result = list(data)
    for crit in reversed(sort_by):
        col = crit.get("column", "")
        order = crit.get("order", "asc").lower()
        numeric = crit.get("numeric", False)
        reverse = order == "desc"

        def make_key(row, c=col, n=numeric):
            val = row.get(c, "")
            if n:
                try:
                    num = float(val) if val != "" and val is not None else float("inf")
                except (ValueError, TypeError):
                    num = float("inf")
                return num
            else:
                s = str(val) if val is not None else ""
                return (0 if s else 1, s)

        result.sort(key=make_key, reverse=reverse)

    json.dump({
        "rows": result,
        "row_count": len(result),
    }, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
