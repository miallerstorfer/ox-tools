#!/usr/bin/env python3
"""compound_interest — Compound interest calculator with DCA support."""

import json
import sys
from decimal import Decimal, ROUND_HALF_UP


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    try:
        principal = Decimal(str(input_data.get("principal", 0)))
        rate = Decimal(str(input_data.get("rate", 0)))
        years = int(input_data.get("years", 0))
        n = int(input_data.get("compounds_per_year", 1))
        monthly = Decimal(str(input_data.get("monthly_contribution", 0)))
        precision = min(int(input_data.get("precision", 2)), 20)
    except (ValueError, TypeError) as e:
        json.dump({"error": f"Invalid parameter: {e}"}, sys.stdout)
        sys.exit(1)

    if years <= 0:
        json.dump({"error": "years must be > 0"}, sys.stdout)
        sys.exit(1)
    if years > 100:
        json.dump({"error": "years must be <= 100"}, sys.stdout)
        sys.exit(1)
    if n < 1:
        json.dump({"error": "compounds_per_year must be >= 1"}, sys.stdout)
        sys.exit(1)

    quantize_str = "1." + "0" * precision if precision > 0 else "1"
    q = Decimal(quantize_str)

    r = rate / Decimal("100")  # annual rate as decimal
    r_per_period = r / Decimal(str(n))  # rate per compounding period
    periods_per_year = n

    # Calculate year by year for the table
    balance = principal
    total_contributions = principal
    year_by_year = []

    for year in range(1, years + 1):
        # Compound interest for this year, period by period
        for period in range(periods_per_year):
            balance = balance * (Decimal("1") + r_per_period)
            # Add monthly contributions (distributed across periods)
            # If compounding monthly (n=12), add once per period
            # If compounding annually (n=1), add 12x monthly at once
            if monthly > 0:
                months_per_period = Decimal("12") / Decimal(str(n))
                balance += monthly * months_per_period
                total_contributions += monthly * months_per_period

        interest_earned = balance - total_contributions
        year_by_year.append({
            "year": year,
            "balance": float(balance.quantize(q, rounding=ROUND_HALF_UP)),
            "contributions": float(total_contributions.quantize(q, rounding=ROUND_HALF_UP)),
            "interest": float(interest_earned.quantize(q, rounding=ROUND_HALF_UP)),
        })

    future_value = balance.quantize(q, rounding=ROUND_HALF_UP)
    total_interest = (balance - total_contributions).quantize(q, rounding=ROUND_HALF_UP)
    total_contributions = total_contributions.quantize(q, rounding=ROUND_HALF_UP)

    # Effective annual rate (EAR)
    ear = ((Decimal("1") + r_per_period) ** n - Decimal("1")) * Decimal("100")
    ear = ear.quantize(q, rounding=ROUND_HALF_UP)

    json.dump({
        "principal": float(principal),
        "rate_percent": float(rate),
        "years": years,
        "compounds_per_year": n,
        "monthly_contribution": float(monthly),
        "future_value": float(future_value),
        "total_contributions": float(total_contributions),
        "total_interest": float(total_interest),
        "effective_annual_rate": float(ear),
        "year_by_year": year_by_year,
    }, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
