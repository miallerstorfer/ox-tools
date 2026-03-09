#!/usr/bin/env python3
"""filter_rows — Filter structured data rows by column conditions."""

import json
import sys

VALID_OPERATORS = {"eq", "neq", "contains", "gt", "lt", "gte", "lte", "in", "is_empty", "is_not_empty"}


def _to_float(val):
    """Try converting to float for numeric comparison."""
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


def _matches(row: dict, filt: dict) -> bool:
    """Check if a row matches a single filter condition."""
    col = filt.get("column", "")
    op = filt.get("operator", "")
    value = filt.get("value")

    cell = row.get(col, "")

    if op == "eq":
        return str(cell) == str(value)
    elif op == "neq":
        return str(cell) != str(value)
    elif op == "contains":
        return str(value).lower() in str(cell).lower()
    elif op in ("gt", "lt", "gte", "lte"):
        cell_num = _to_float(cell)
        val_num = _to_float(value)
        if cell_num is None or val_num is None:
            return False
        if op == "gt":
            return cell_num > val_num
        elif op == "lt":
            return cell_num < val_num
        elif op == "gte":
            return cell_num >= val_num
        elif op == "lte":
            return cell_num <= val_num
    elif op == "in":
        if isinstance(value, list):
            return str(cell) in [str(v) for v in value]
        return str(cell) == str(value)
    elif op == "is_empty":
        return cell is None or str(cell).strip() == ""
    elif op == "is_not_empty":
        return cell is not None and str(cell).strip() != ""
    else:
        return False

    return False


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    data = input_data.get("data", [])
    filters = input_data.get("filters", [])

    if not isinstance(data, list):
        json.dump({"error": "data must be an array of objects"}, sys.stdout)
        sys.exit(1)

    if not filters:
        json.dump({"error": "No filters provided"}, sys.stdout)
        sys.exit(1)

    # Validate operators
    for f in filters:
        op = f.get("operator", "")
        if op not in VALID_OPERATORS:
            json.dump({"error": f"Unknown operator: '{op}'. Valid: {', '.join(sorted(VALID_OPERATORS))}"}, sys.stdout)
            sys.exit(1)

    # Filter rows (AND logic — all filters must match)
    matched = [row for row in data if all(_matches(row, f) for f in filters)]

    json.dump({
        "rows": matched,
        "matched": len(matched),
        "total": len(data),
    }, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
