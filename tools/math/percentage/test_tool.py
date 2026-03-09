"""Tests for percentage tool."""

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


class TestPercentageOf:

    def test_15_of_200(self):
        r = run_tool({"operation": "of", "value": 200, "percent": 15})
        assert r["result"] == 30.0

    def test_100_of_50(self):
        r = run_tool({"operation": "of", "value": 50, "percent": 100})
        assert r["result"] == 50.0

    def test_0_of_value(self):
        r = run_tool({"operation": "of", "value": 200, "percent": 0})
        assert r["result"] == 0.0


class TestPercentageChange:

    def test_increase(self):
        r = run_tool({"operation": "change", "value": 100, "value2": 150})
        assert r["result"] == 50.0

    def test_decrease(self):
        r = run_tool({"operation": "change", "value": 100, "value2": 50})
        assert r["result"] == -50.0

    def test_no_change(self):
        r = run_tool({"operation": "change", "value": 100, "value2": 100})
        assert r["result"] == 0.0

    def test_from_zero_error(self):
        r = run_tool({"operation": "change", "value": 0, "value2": 100})
        assert "error" in r


class TestPercentageAdd:

    def test_add_19_percent(self):
        r = run_tool({"operation": "add", "value": 100, "percent": 19})
        assert r["result"] == 119.0

    def test_add_vat(self):
        r = run_tool({"operation": "add", "value": 84.03, "percent": 19, "precision": 2})
        assert r["result"] == 100.0


class TestPercentageSubtract:

    def test_subtract_19_percent(self):
        r = run_tool({"operation": "subtract", "value": 119, "percent": 19, "precision": 2})
        assert r["result"] == 96.39  # NOT 100!

    def test_subtract_50_percent(self):
        r = run_tool({"operation": "subtract", "value": 200, "percent": 50})
        assert r["result"] == 100.0


class TestPercentageRatio:

    def test_30_of_200(self):
        r = run_tool({"operation": "ratio", "value": 30, "value2": 200})
        assert r["result"] == 15.0

    def test_ratio_100_percent(self):
        r = run_tool({"operation": "ratio", "value": 200, "value2": 200})
        assert r["result"] == 100.0

    def test_ratio_zero_denominator(self):
        r = run_tool({"operation": "ratio", "value": 30, "value2": 0})
        assert "error" in r


class TestEdgeCases:

    def test_missing_operation(self):
        r = run_tool({"value": 100})
        assert "error" in r

    def test_unknown_operation(self):
        r = run_tool({"operation": "unknown", "value": 100})
        assert "error" in r

    def test_description_present(self):
        r = run_tool({"operation": "of", "value": 200, "percent": 15})
        assert "description" in r
        assert "15" in r["description"]
