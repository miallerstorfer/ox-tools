#!/usr/bin/env python3
"""aggregate — Group and aggregate structured data rows."""

import json
import sys
from collections import defaultdict
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

VALID_FUNCTIONS = {"sum", "avg", "min", "max", "count", "distinct"}


def _to_decimal(val):
    """Try converting to Decimal for precise numeric operations."""
    try:
        if val is None or str(val).strip() == "":
            return None
        return Decimal(str(val))
    except (InvalidOperation, ValueError):
        return None


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    data = input_data.get("data", [])
    group_by = input_data.get("group_by", "").strip()
    aggregations = input_data.get("aggregations", [])

    if not isinstance(data, list):
        json.dump({"error": "data must be an array of objects"}, sys.stdout)
        sys.exit(1)
    if not group_by:
        json.dump({"error": "No group_by column provided"}, sys.stdout)
        sys.exit(1)
    if not aggregations:
        json.dump({"error": "No aggregations provided"}, sys.stdout)
        sys.exit(1)

    # Validate functions
    for agg in aggregations:
        func = agg.get("function", "")
        if func not in VALID_FUNCTIONS:
            json.dump({"error": f"Unknown function: '{func}'. Valid: {', '.join(sorted(VALID_FUNCTIONS))}"}, sys.stdout)
            sys.exit(1)

    # Group rows
    groups = defaultdict(list)
    for row in data:
        key = row.get(group_by, "")
        groups[key].append(row)

    # Aggregate
    result = []
    for group_key, rows in groups.items():
        group_result = {group_by: group_key}

        for agg in aggregations:
            col = agg.get("column", "")
            func = agg.get("function", "")
            alias = agg.get("alias", f"{col}_{func}")

            values = [row.get(col) for row in rows]

            if func == "count":
                group_result[alias] = len(values)

            elif func == "distinct":
                distinct = list(set(str(v) for v in values if v is not None and str(v).strip() != ""))
                distinct.sort()
                group_result[alias] = distinct

            elif func == "sum":
                nums = [d for d in (_to_decimal(v) for v in values) if d is not None]
                total = sum(nums, Decimal("0"))
                group_result[alias] = float(total)

            elif func == "avg":
                nums = [d for d in (_to_decimal(v) for v in values) if d is not None]
                if nums:
                    avg = sum(nums, Decimal("0")) / Decimal(str(len(nums)))
                    group_result[alias] = float(avg.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))
                else:
                    group_result[alias] = None

            elif func == "min":
                nums = [d for d in (_to_decimal(v) for v in values) if d is not None]
                group_result[alias] = float(min(nums)) if nums else None

            elif func == "max":
                nums = [d for d in (_to_decimal(v) for v in values) if d is not None]
                group_result[alias] = float(max(nums)) if nums else None

        result.append(group_result)

    json.dump({
        "groups": result,
        "group_count": len(result),
    }, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
