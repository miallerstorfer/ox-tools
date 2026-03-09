"""Tests for filter_rows tool."""

import json
import subprocess
from pathlib import Path

TOOL_DIR = Path(__file__).parent
RUN_SCRIPT = TOOL_DIR / "run.py"

SAMPLE_DATA = [
    {"name": "MSCI World", "sector": "ETF", "value": 15000, "region": "Global"},
    {"name": "S&P 500", "sector": "ETF", "value": 8000, "region": "US"},
    {"name": "Apple", "sector": "Tech", "value": 5000, "region": "US"},
    {"name": "Allianz", "sector": "Insurance", "value": 3000, "region": "EU"},
    {"name": "Empty Corp", "sector": "", "value": 0, "region": ""},
]


def run_tool(arguments: dict) -> dict:
    result = subprocess.run(
        ["python3", str(RUN_SCRIPT)],
        input=json.dumps(arguments),
        capture_output=True, text=True, timeout=10,
    )
    return json.loads(result.stdout)


class TestOperators:

    def test_eq(self):
        r = run_tool({"data": SAMPLE_DATA, "filters": [{"column": "sector", "operator": "eq", "value": "ETF"}]})
        assert r["matched"] == 2
        assert all(row["sector"] == "ETF" for row in r["rows"])

    def test_neq(self):
        r = run_tool({"data": SAMPLE_DATA, "filters": [{"column": "sector", "operator": "neq", "value": "ETF"}]})
        assert r["matched"] == 3

    def test_contains(self):
        r = run_tool({"data": SAMPLE_DATA, "filters": [{"column": "name", "operator": "contains", "value": "500"}]})
        assert r["matched"] == 1
        assert r["rows"][0]["name"] == "S&P 500"

    def test_contains_case_insensitive(self):
        r = run_tool({"data": SAMPLE_DATA, "filters": [{"column": "name", "operator": "contains", "value": "msci"}]})
        assert r["matched"] == 1

    def test_gt(self):
        r = run_tool({"data": SAMPLE_DATA, "filters": [{"column": "value", "operator": "gt", "value": 5000}]})
        assert r["matched"] == 2

    def test_lt(self):
        r = run_tool({"data": SAMPLE_DATA, "filters": [{"column": "value", "operator": "lt", "value": 5000}]})
        assert r["matched"] == 2

    def test_gte(self):
        r = run_tool({"data": SAMPLE_DATA, "filters": [{"column": "value", "operator": "gte", "value": 5000}]})
        assert r["matched"] == 3

    def test_lte(self):
        r = run_tool({"data": SAMPLE_DATA, "filters": [{"column": "value", "operator": "lte", "value": 5000}]})
        assert r["matched"] == 3

    def test_in(self):
        r = run_tool({"data": SAMPLE_DATA, "filters": [{"column": "region", "operator": "in", "value": ["US", "EU"]}]})
        assert r["matched"] == 3

    def test_is_empty(self):
        r = run_tool({"data": SAMPLE_DATA, "filters": [{"column": "region", "operator": "is_empty"}]})
        assert r["matched"] == 1
        assert r["rows"][0]["name"] == "Empty Corp"

    def test_is_not_empty(self):
        r = run_tool({"data": SAMPLE_DATA, "filters": [{"column": "region", "operator": "is_not_empty"}]})
        assert r["matched"] == 4


class TestMultipleFilters:

    def test_and_logic(self):
        r = run_tool({"data": SAMPLE_DATA, "filters": [
            {"column": "region", "operator": "eq", "value": "US"},
            {"column": "value", "operator": "gt", "value": 5000},
        ]})
        assert r["matched"] == 1
        assert r["rows"][0]["name"] == "S&P 500"

    def test_no_match(self):
        r = run_tool({"data": SAMPLE_DATA, "filters": [
            {"column": "sector", "operator": "eq", "value": "nonexistent"},
        ]})
        assert r["matched"] == 0
        assert r["rows"] == []


class TestErrors:

    def test_unknown_operator(self):
        r = run_tool({"data": SAMPLE_DATA, "filters": [{"column": "name", "operator": "like", "value": "x"}]})
        assert "error" in r

    def test_no_filters(self):
        r = run_tool({"data": SAMPLE_DATA, "filters": []})
        assert "error" in r

    def test_data_not_array(self):
        r = run_tool({"data": "not an array", "filters": [{"column": "x", "operator": "eq", "value": "y"}]})
        assert "error" in r

    def test_total_count(self):
        r = run_tool({"data": SAMPLE_DATA, "filters": [{"column": "sector", "operator": "eq", "value": "ETF"}]})
        assert r["total"] == 5
