#!/usr/bin/env python3
"""weighted_average — Weighted average calculator with Decimal precision."""

import json
import sys
from decimal import Decimal, ROUND_HALF_UP


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    values = input_data.get("values", [])
    weights = input_data.get("weights", [])
    normalize = input_data.get("normalize", True)
    precision = min(input_data.get("precision", 4), 20)

    if not values or not weights:
        json.dump({"error": "Both values and weights are required and must not be empty"}, sys.stdout)
        sys.exit(1)

    if len(values) != len(weights):
        json.dump({"error": f"values ({len(values)}) and weights ({len(weights)}) must have same length"}, sys.stdout)
        sys.exit(1)

    quantize_str = "1." + "0" * precision if precision > 0 else "1"
    q = Decimal(quantize_str)

    try:
        dec_values = [Decimal(str(v)) for v in values]
        dec_weights = [Decimal(str(w)) for w in weights]
    except Exception as e:
        json.dump({"error": f"Invalid number: {e}"}, sys.stdout)
        sys.exit(1)

    weight_sum = sum(dec_weights)
    if weight_sum == 0:
        json.dump({"error": "Sum of weights must not be 0"}, sys.stdout)
        sys.exit(1)

    # Normalize weights if requested
    if normalize:
        dec_weights = [w / weight_sum for w in dec_weights]
        weight_sum_normalized = Decimal("1")
    else:
        weight_sum_normalized = weight_sum

    # Calculate weighted average and contributions
    contributions = []
    weighted_sum = Decimal("0")
    for v, w in zip(dec_values, dec_weights):
        contrib = v * w
        weighted_sum += contrib
        contributions.append({
            "value": float(v),
            "weight": float(w.quantize(q, rounding=ROUND_HALF_UP)),
            "contribution": float(contrib.quantize(q, rounding=ROUND_HALF_UP)),
        })

    if not normalize:
        weighted_sum = weighted_sum / weight_sum_normalized

    result = weighted_sum.quantize(q, rounding=ROUND_HALF_UP)

    json.dump({
        "weighted_average": float(result),
        "values": values,
        "weights": [c["weight"] for c in contributions],
        "weights_normalized": normalize,
        "weight_sum": float(sum(Decimal(str(w)) for w in weights)),
        "contributions": contributions,
    }, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
