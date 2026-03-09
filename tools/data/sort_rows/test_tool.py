"""Tests for sort_rows tool."""

import json
import subprocess
from pathlib import Path

TOOL_DIR = Path(__file__).parent
RUN_SCRIPT = TOOL_DIR / "run.py"

SAMPLE_DATA = [
    {"name": "Charlie", "value": 300, "region": "EU"},
    {"name": "Alice", "value": 100, "region": "US"},
    {"name": "Bob", "value": 200, "region": "US"},
    {"name": "Diana", "value": 100, "region": "EU"},
]


def run_tool(arguments: dict) -> dict:
    result = subprocess.run(
        ["python3", str(RUN_SCRIPT)],
        input=json.dumps(arguments),
        capture_output=True, text=True, timeout=10,
    )
    return json.loads(result.stdout)


class TestBasicSort:

    def test_ascending_string(self):
        r = run_tool({"data": SAMPLE_DATA, "sort_by": [{"column": "name", "order": "asc"}]})
        names = [row["name"] for row in r["rows"]]
        assert names == ["Alice", "Bob", "Charlie", "Diana"]

    def test_descending_string(self):
        r = run_tool({"data": SAMPLE_DATA, "sort_by": [{"column": "name", "order": "desc"}]})
        names = [row["name"] for row in r["rows"]]
        assert names == ["Diana", "Charlie", "Bob", "Alice"]

    def test_ascending_numeric(self):
        r = run_tool({"data": SAMPLE_DATA, "sort_by": [{"column": "value", "order": "asc", "numeric": True}]})
        values = [row["value"] for row in r["rows"]]
        assert values == [100, 100, 200, 300]

    def test_descending_numeric(self):
        r = run_tool({"data": SAMPLE_DATA, "sort_by": [{"column": "value", "order": "desc", "numeric": True}]})
        values = [row["value"] for row in r["rows"]]
        assert values == [300, 200, 100, 100]


class TestNumericVsString:

    def test_numeric_true_correct_order(self):
        """Without numeric=true, '9' > '10' as strings."""
        data = [{"n": "10"}, {"n": "9"}, {"n": "2"}, {"n": "100"}]
        r = run_tool({"data": data, "sort_by": [{"column": "n", "order": "asc", "numeric": True}]})
        vals = [row["n"] for row in r["rows"]]
        assert vals == ["2", "9", "10", "100"]

    def test_string_sort_different_from_numeric(self):
        data = [{"n": "10"}, {"n": "9"}, {"n": "2"}]
        r = run_tool({"data": data, "sort_by": [{"column": "n", "order": "asc"}]})
        vals = [row["n"] for row in r["rows"]]
        # String sort: "10" < "2" < "9"
        assert vals == ["10", "2", "9"]


class TestMultiColumn:

    def test_two_columns(self):
        r = run_tool({"data": SAMPLE_DATA, "sort_by": [
            {"column": "region", "order": "asc"},
            {"column": "name", "order": "asc"},
        ]})
        names = [row["name"] for row in r["rows"]]
        # EU first (Charlie, Diana), then US (Alice, Bob)
        assert names == ["Charlie", "Diana", "Alice", "Bob"]

    def test_stable_sort(self):
        """Items with equal sort keys maintain original relative order."""
        data = [
            {"group": "A", "seq": 1},
            {"group": "A", "seq": 2},
            {"group": "A", "seq": 3},
        ]
        r = run_tool({"data": data, "sort_by": [{"column": "group", "order": "asc"}]})
        seqs = [row["seq"] for row in r["rows"]]
        assert seqs == [1, 2, 3]


class TestEmptyValues:

    def test_empty_values_sort_last_numeric(self):
        data = [{"n": 5}, {"n": ""}, {"n": 1}, {"n": None}]
        r = run_tool({"data": data, "sort_by": [{"column": "n", "order": "asc", "numeric": True}]})
        vals = [row["n"] for row in r["rows"]]
        # 1, 5 first, then empty/None last
        assert vals[0] == 1
        assert vals[1] == 5

    def test_empty_values_sort_last_string(self):
        data = [{"s": "B"}, {"s": ""}, {"s": "A"}]
        r = run_tool({"data": data, "sort_by": [{"column": "s", "order": "asc"}]})
        vals = [row["s"] for row in r["rows"]]
        assert vals == ["A", "B", ""]


class TestErrors:

    def test_no_sort_by(self):
        r = run_tool({"data": SAMPLE_DATA, "sort_by": []})
        assert "error" in r

    def test_data_not_array(self):
        r = run_tool({"data": "nope", "sort_by": [{"column": "x"}]})
        assert "error" in r

    def test_row_count(self):
        r = run_tool({"data": SAMPLE_DATA, "sort_by": [{"column": "name"}]})
        assert r["row_count"] == 4
