"""Tests for calculate tool — safe expression evaluator."""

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


class TestBasicArithmetic:

    def test_addition(self):
        r = run_tool({"expression": "2 + 3"})
        assert r["numeric"] == 5

    def test_subtraction(self):
        r = run_tool({"expression": "10 - 3"})
        assert r["numeric"] == 7

    def test_multiplication(self):
        r = run_tool({"expression": "4 * 5"})
        assert r["numeric"] == 20

    def test_division(self):
        r = run_tool({"expression": "10 / 3", "precision": 10})
        assert r["result"] == "3.3333333333"

    def test_parentheses(self):
        r = run_tool({"expression": "(2 + 3) * 4"})
        assert r["numeric"] == 20

    def test_power(self):
        r = run_tool({"expression": "2 ** 10"})
        assert r["numeric"] == 1024

    def test_modulo(self):
        r = run_tool({"expression": "17 % 5"})
        assert r["numeric"] == 2

    def test_floor_division(self):
        r = run_tool({"expression": "17 // 5"})
        assert r["numeric"] == 3

    def test_negative_number(self):
        r = run_tool({"expression": "-5 + 3"})
        assert r["numeric"] == -2

    def test_complex_expression(self):
        r = run_tool({"expression": "(100 + 15) / 3", "precision": 4})
        assert r["result"] == "38.3333"

    def test_decimal_multiplication(self):
        r = run_tool({"expression": "47.3 * 0.82", "precision": 2})
        assert r["result"] == "38.79"


class TestFunctions:

    def test_sqrt(self):
        r = run_tool({"expression": "sqrt(144)"})
        assert r["numeric"] == 12.0

    def test_abs(self):
        r = run_tool({"expression": "abs(-5)"})
        assert r["numeric"] == 5

    def test_round(self):
        r = run_tool({"expression": "round(3.14159, 2)"})
        assert r["numeric"] == 3.14

    def test_ceil(self):
        r = run_tool({"expression": "ceil(3.2)"})
        assert r["numeric"] == 4

    def test_floor(self):
        r = run_tool({"expression": "floor(3.8)"})
        assert r["numeric"] == 3

    def test_log10(self):
        r = run_tool({"expression": "log10(100)"})
        assert r["numeric"] == 2.0

    def test_min(self):
        r = run_tool({"expression": "min(3, 7, 1)"})
        assert r["numeric"] == 1

    def test_max(self):
        r = run_tool({"expression": "max(3, 7, 1)"})
        assert r["numeric"] == 7

    def test_nested_functions(self):
        r = run_tool({"expression": "sqrt(abs(-144))"})
        assert r["numeric"] == 12.0


class TestPrecision:

    def test_precision_6(self):
        r = run_tool({"expression": "1 / 3", "precision": 6})
        assert r["result"] == "0.333333"

    def test_precision_0(self):
        r = run_tool({"expression": "10 / 3", "precision": 0})
        assert r["result"] == "3"

    def test_precision_max_20(self):
        # precision capped at 20
        r = run_tool({"expression": "1 / 7", "precision": 50})
        # Should still work, capped at 20
        assert len(r["result"].split(".")[1]) == 20


class TestSecurity:

    def test_import_blocked(self):
        r = run_tool({"expression": "import os"})
        assert "error" in r

    def test_dunder_import_blocked(self):
        r = run_tool({"expression": "__import__('os')"})
        assert "error" in r

    def test_open_blocked(self):
        r = run_tool({"expression": "open('/etc/passwd')"})
        assert "error" in r

    def test_exec_blocked(self):
        r = run_tool({"expression": "exec('print(1)')"})
        assert "error" in r

    def test_attribute_access_blocked(self):
        r = run_tool({"expression": "'hello'.upper()"})
        assert "error" in r

    def test_variable_blocked(self):
        r = run_tool({"expression": "x + 1"})
        assert "error" in r

    def test_long_expression_blocked(self):
        r = run_tool({"expression": "1 + " * 200 + "1"})
        assert "error" in r

    def test_overflow_blocked(self):
        r = run_tool({"expression": "10 ** 10000"})
        assert "error" in r

    def test_list_comprehension_blocked(self):
        r = run_tool({"expression": "[x for x in range(10)]"})
        assert "error" in r


class TestEdgeCases:

    def test_empty_expression(self):
        r = run_tool({"expression": ""})
        assert "error" in r

    def test_missing_expression(self):
        r = run_tool({})
        assert "error" in r

    def test_division_by_zero(self):
        r = run_tool({"expression": "1 / 0"})
        assert "error" in r

    def test_float_precision(self):
        """0.1 + 0.2 should not be 0.30000000000000004."""
        r = run_tool({"expression": "0.1 + 0.2", "precision": 1})
        assert r["result"] == "0.3"
