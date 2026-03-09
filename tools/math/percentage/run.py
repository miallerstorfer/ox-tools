#!/usr/bin/env python3
"""percentage — Percentage calculations with Decimal precision."""

import json
import sys
from decimal import Decimal, ROUND_HALF_UP


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    operation = input_data.get("operation", "").strip().lower()
    precision = min(input_data.get("precision", 4), 20)

    if not operation:
        json.dump({"error": "No operation provided"}, sys.stdout)
        sys.exit(1)

    try:
        value = Decimal(str(input_data.get("value", 0)))
        percent = Decimal(str(input_data.get("percent", 0)))
        value2 = Decimal(str(input_data.get("value2", 0)))
    except Exception as e:
        json.dump({"error": f"Invalid number: {e}"}, sys.stdout)
        sys.exit(1)

    quantize_str = "1." + "0" * precision if precision > 0 else "1"
    q = Decimal(quantize_str)

    try:
        if operation == "of":
            # X% of Y
            result = (percent / Decimal("100")) * value
            result = result.quantize(q, rounding=ROUND_HALF_UP)
            desc = f"{percent}% of {value} = {result}"

        elif operation == "change":
            # percentage change from value to value2
            if value == 0:
                json.dump({"error": "Cannot calculate percentage change from 0"}, sys.stdout)
                sys.exit(1)
            result = ((value2 - value) / value) * Decimal("100")
            result = result.quantize(q, rounding=ROUND_HALF_UP)
            sign = "+" if result > 0 else ""
            desc = f"Change from {value} to {value2} = {sign}{result}%"

        elif operation == "add":
            # value + percent%
            addition = value * (percent / Decimal("100"))
            result = (value + addition).quantize(q, rounding=ROUND_HALF_UP)
            desc = f"{value} + {percent}% = {result}"

        elif operation == "subtract":
            # value - percent%
            subtraction = value * (percent / Decimal("100"))
            result = (value - subtraction).quantize(q, rounding=ROUND_HALF_UP)
            desc = f"{value} - {percent}% = {result}"

        elif operation == "ratio":
            # value is ?% of value2
            if value2 == 0:
                json.dump({"error": "Cannot calculate ratio with denominator 0"}, sys.stdout)
                sys.exit(1)
            result = (value / value2) * Decimal("100")
            result = result.quantize(q, rounding=ROUND_HALF_UP)
            desc = f"{value} is {result}% of {value2}"

        else:
            json.dump({"error": f"Unknown operation: {operation}. Use: of, change, add, subtract, ratio"}, sys.stdout)
            sys.exit(1)

        json.dump({
            "result": float(result),
            "description": desc,
        }, sys.stdout, ensure_ascii=False)

    except Exception as e:
        json.dump({"error": str(e)}, sys.stdout)
        sys.exit(1)


if __name__ == "__main__":
    main()
