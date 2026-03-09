"""Tests for aggregate tool."""

import json
import subprocess
from pathlib import Path

TOOL_DIR = Path(__file__).parent
RUN_SCRIPT = TOOL_DIR / "run.py"

SAMPLE_DATA = [
    {"name": "MSCI World", "sector": "ETF", "value": 15000, "region": "Global"},
    {"name": "S&P 500", "sector": "ETF", "value": 8000, "region": "US"},
    {"name": "Apple", "sector": "Tech", "value": 5000, "region": "US"},
    {"name": "Google", "sector": "Tech", "value": 3000, "region": "US"},
    {"name": "Allianz", "sector": "Insurance", "value": 2000, "region": "EU"},
]


def run_tool(arguments: dict) -> dict:
    result = subprocess.run(
        ["python3", str(RUN_SCRIPT)],
        input=json.dumps(arguments),
        capture_output=True, text=True, timeout=10,
    )
    return json.loads(result.stdout)


class TestSum:

    def test_sum_by_sector(self):
        r = run_tool({
            "data": SAMPLE_DATA,
            "group_by": "sector",
            "aggregations": [{"column": "value", "function": "sum"}],
        })
        groups = {g["sector"]: g for g in r["groups"]}
        assert groups["ETF"]["value_sum"] == 23000
        assert groups["Tech"]["value_sum"] == 8000
        assert groups["Insurance"]["value_sum"] == 2000

    def test_group_count(self):
        r = run_tool({
            "data": SAMPLE_DATA,
            "group_by": "sector",
            "aggregations": [{"column": "value", "function": "sum"}],
        })
        assert r["group_count"] == 3


class TestAvg:

    def test_avg_by_sector(self):
        r = run_tool({
            "data": SAMPLE_DATA,
            "group_by": "sector",
            "aggregations": [{"column": "value", "function": "avg"}],
        })
        groups = {g["sector"]: g for g in r["groups"]}
        assert groups["ETF"]["value_avg"] == 11500.0
        assert groups["Tech"]["value_avg"] == 4000.0

    def test_avg_precision(self):
        """Avg of 1, 2, 3 = 2.0 exactly."""
        data = [{"g": "A", "v": 1}, {"g": "A", "v": 2}, {"g": "A", "v": 3}]
        r = run_tool({
            "data": data,
            "group_by": "g",
            "aggregations": [{"column": "v", "function": "avg"}],
        })
        assert r["groups"][0]["v_avg"] == 2.0


class TestMinMax:

    def test_min(self):
        r = run_tool({
            "data": SAMPLE_DATA,
            "group_by": "sector",
            "aggregations": [{"column": "value", "function": "min"}],
        })
        groups = {g["sector"]: g for g in r["groups"]}
        assert groups["ETF"]["value_min"] == 8000
        assert groups["Tech"]["value_min"] == 3000

    def test_max(self):
        r = run_tool({
            "data": SAMPLE_DATA,
            "group_by": "sector",
            "aggregations": [{"column": "value", "function": "max"}],
        })
        groups = {g["sector"]: g for g in r["groups"]}
        assert groups["ETF"]["value_max"] == 15000
        assert groups["Tech"]["value_max"] == 5000


class TestCount:

    def test_count(self):
        r = run_tool({
            "data": SAMPLE_DATA,
            "group_by": "sector",
            "aggregations": [{"column": "name", "function": "count"}],
        })
        groups = {g["sector"]: g for g in r["groups"]}
        assert groups["ETF"]["name_count"] == 2
        assert groups["Tech"]["name_count"] == 2
        assert groups["Insurance"]["name_count"] == 1


class TestDistinct:

    def test_distinct_regions(self):
        r = run_tool({
            "data": SAMPLE_DATA,
            "group_by": "sector",
            "aggregations": [{"column": "region", "function": "distinct"}],
        })
        groups = {g["sector"]: g for g in r["groups"]}
        assert sorted(groups["Tech"]["region_distinct"]) == ["US"]
        assert sorted(groups["ETF"]["region_distinct"]) == ["Global", "US"]


class TestAlias:

    def test_alias(self):
        r = run_tool({
            "data": SAMPLE_DATA,
            "group_by": "sector",
            "aggregations": [{"column": "value", "function": "sum", "alias": "total_value"}],
        })
        groups = {g["sector"]: g for g in r["groups"]}
        assert "total_value" in groups["ETF"]
        assert groups["ETF"]["total_value"] == 23000


class TestMultipleAggregations:

    def test_sum_and_count(self):
        r = run_tool({
            "data": SAMPLE_DATA,
            "group_by": "sector",
            "aggregations": [
                {"column": "value", "function": "sum", "alias": "total"},
                {"column": "name", "function": "count", "alias": "n"},
            ],
        })
        groups = {g["sector"]: g for g in r["groups"]}
        assert groups["ETF"]["total"] == 23000
        assert groups["ETF"]["n"] == 2


class TestEmptyValues:

    def test_empty_values_ignored_in_sum(self):
        data = [
            {"g": "A", "v": 10},
            {"g": "A", "v": None},
            {"g": "A", "v": ""},
            {"g": "A", "v": 20},
        ]
        r = run_tool({
            "data": data,
            "group_by": "g",
            "aggregations": [{"column": "v", "function": "sum"}],
        })
        assert r["groups"][0]["v_sum"] == 30

    def test_avg_ignores_none(self):
        data = [
            {"g": "A", "v": 10},
            {"g": "A", "v": None},
            {"g": "A", "v": 20},
        ]
        r = run_tool({
            "data": data,
            "group_by": "g",
            "aggregations": [{"column": "v", "function": "avg"}],
        })
        assert r["groups"][0]["v_avg"] == 15.0


class TestDecimalPrecision:

    def test_financial_precision(self):
        """Ensure no floating-point artifacts like 0.1 + 0.2 = 0.30000000000000004."""
        data = [
            {"g": "A", "v": "0.1"},
            {"g": "A", "v": "0.2"},
        ]
        r = run_tool({
            "data": data,
            "group_by": "g",
            "aggregations": [{"column": "v", "function": "sum"}],
        })
        assert r["groups"][0]["v_sum"] == 0.3


class TestErrors:

    def test_no_group_by(self):
        r = run_tool({"data": SAMPLE_DATA, "group_by": "", "aggregations": [{"column": "v", "function": "sum"}]})
        assert "error" in r

    def test_no_aggregations(self):
        r = run_tool({"data": SAMPLE_DATA, "group_by": "sector", "aggregations": []})
        assert "error" in r

    def test_unknown_function(self):
        r = run_tool({
            "data": SAMPLE_DATA,
            "group_by": "sector",
            "aggregations": [{"column": "v", "function": "median"}],
        })
        assert "error" in r

    def test_data_not_array(self):
        r = run_tool({
            "data": "nope",
            "group_by": "sector",
            "aggregations": [{"column": "v", "function": "sum"}],
        })
        assert "error" in r
