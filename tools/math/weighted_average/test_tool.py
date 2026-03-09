"""Tests for weighted_average tool."""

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


class TestWeightedAverage:

    def test_equal_weights(self):
        """Equal weights should give normal average."""
        r = run_tool({"values": [10, 20, 30], "weights": [1, 1, 1]})
        assert r["weighted_average"] == 20.0

    def test_portfolio_returns(self):
        """Weighted portfolio return: 5.2*0.4 + 8.1*0.35 + 9.3*0.25."""
        r = run_tool({"values": [5.2, 8.1, 9.3], "weights": [40, 35, 25]})
        # 2.08 + 2.835 + 2.325 = 7.24
        assert r["weighted_average"] == 7.24

    def test_weights_normalized(self):
        """Weights [40, 35, 25] should be normalized to [0.4, 0.35, 0.25]."""
        r = run_tool({"values": [5.2, 8.1, 9.3], "weights": [40, 35, 25]})
        assert r["weights_normalized"] is True
        assert abs(sum(r["weights"]) - 1.0) < 0.001

    def test_no_normalize(self):
        r = run_tool({"values": [10, 20], "weights": [0.5, 0.5], "normalize": False})
        assert r["weighted_average"] == 15.0

    def test_single_value(self):
        r = run_tool({"values": [42], "weights": [1]})
        assert r["weighted_average"] == 42.0

    def test_contributions(self):
        r = run_tool({"values": [5.2, 8.1, 9.3], "weights": [40, 35, 25]})
        assert len(r["contributions"]) == 3
        assert r["contributions"][0]["value"] == 5.2

    def test_precision(self):
        r = run_tool({"values": [1, 2, 3], "weights": [1, 1, 1], "precision": 2})
        assert r["weighted_average"] == 2.0


class TestEdgeCases:

    def test_different_lengths_error(self):
        r = run_tool({"values": [1, 2, 3], "weights": [1, 2]})
        assert "error" in r

    def test_empty_arrays_error(self):
        r = run_tool({"values": [], "weights": []})
        assert "error" in r

    def test_all_weights_zero_error(self):
        r = run_tool({"values": [1, 2, 3], "weights": [0, 0, 0]})
        assert "error" in r

    def test_missing_values(self):
        r = run_tool({"weights": [1, 2]})
        assert "error" in r

    def test_missing_weights(self):
        r = run_tool({"values": [1, 2]})
        assert "error" in r
