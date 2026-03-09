"""Tests for compound_interest tool."""

import json
import subprocess
from pathlib import Path

import pytest

TOOL_DIR = Path(__file__).parent
RUN_SCRIPT = TOOL_DIR / "run.py"


def run_tool(arguments: dict) -> dict:
    result = subprocess.run(
        ["python3", str(RUN_SCRIPT)],
        input=json.dumps(arguments),
        capture_output=True, text=True, timeout=10,
    )
    return json.loads(result.stdout)


class TestCompoundInterest:

    def test_annual_compounding(self):
        """10000 at 5% for 10 years, annual compounding."""
        r = run_tool({"principal": 10000, "rate": 5, "years": 10})
        # A = P(1 + r/n)^(nt) = 10000 * 1.05^10 = 16288.95
        assert r["future_value"] == 16288.95

    def test_monthly_compounding(self):
        """10000 at 5% for 10 years, monthly compounding."""
        r = run_tool({"principal": 10000, "rate": 5, "years": 10, "compounds_per_year": 12})
        # 10000 * (1 + 0.05/12)^(120) ≈ 16470.09
        assert abs(r["future_value"] - 16470.09) < 0.10

    def test_year_by_year_count(self):
        r = run_tool({"principal": 10000, "rate": 5, "years": 10})
        assert len(r["year_by_year"]) == 10

    def test_year_by_year_increasing(self):
        r = run_tool({"principal": 10000, "rate": 5, "years": 5})
        balances = [y["balance"] for y in r["year_by_year"]]
        for i in range(1, len(balances)):
            assert balances[i] > balances[i - 1]

    def test_total_interest(self):
        r = run_tool({"principal": 10000, "rate": 5, "years": 10})
        assert abs(r["total_interest"] - (r["future_value"] - r["total_contributions"])) < 0.01

    def test_with_monthly_contribution(self):
        """DCA: 0 initial, 500/month, 7% for 30 years."""
        r = run_tool({
            "principal": 0, "rate": 7, "years": 30,
            "monthly_contribution": 500, "compounds_per_year": 1,
        })
        assert r["future_value"] > 500 * 12 * 30  # must beat simple savings
        assert r["total_contributions"] == 500 * 12 * 30

    def test_effective_annual_rate(self):
        """Monthly compounding at 5% → EAR > 5%."""
        r = run_tool({"principal": 10000, "rate": 5, "years": 1, "compounds_per_year": 12})
        assert r["effective_annual_rate"] > 5.0
        # EAR = (1 + 0.05/12)^12 - 1 ≈ 5.1162%
        assert abs(r["effective_annual_rate"] - 5.12) < 0.01

    def test_zero_rate(self):
        r = run_tool({"principal": 10000, "rate": 0, "years": 10})
        assert r["future_value"] == 10000
        assert r["total_interest"] == 0


class TestEdgeCases:

    def test_zero_years_error(self):
        r = run_tool({"principal": 10000, "rate": 5, "years": 0})
        assert "error" in r

    def test_too_many_years_error(self):
        r = run_tool({"principal": 10000, "rate": 5, "years": 200})
        assert "error" in r

    def test_principal_zero_no_contribution(self):
        r = run_tool({"principal": 0, "rate": 5, "years": 10})
        assert r["future_value"] == 0

    def test_fields_present(self):
        r = run_tool({"principal": 10000, "rate": 5, "years": 5})
        assert "principal" in r
        assert "rate_percent" in r
        assert "years" in r
        assert "future_value" in r
        assert "total_contributions" in r
        assert "total_interest" in r
        assert "effective_annual_rate" in r
        assert "year_by_year" in r
