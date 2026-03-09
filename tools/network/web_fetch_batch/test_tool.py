"""Tests for web_fetch_batch tool."""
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
        capture_output=True, text=True, timeout=60,
    )
    return json.loads(result.stdout)


@pytest.mark.network
class TestWebFetchBatch:

    def test_batch_two_urls(self):
        result = run_tool({
            "urls": ["https://example.com", "https://httpbin.org/html"]
        })
        assert result["total"] == 2
        assert result["successful"] >= 1

    def test_batch_preserves_order(self):
        urls = ["https://example.com", "https://httpbin.org/html"]
        result = run_tool({"urls": urls})
        result_urls = [r["url"] for r in result["results"]]
        assert result_urls == urls

    def test_batch_max_exceeded(self):
        urls = [f"https://example.com/{i}" for i in range(6)]
        result = run_tool({"urls": urls})
        assert "error" in result

    def test_batch_empty(self):
        result = run_tool({"urls": []})
        assert "error" in result

    def test_batch_mixed_success_failure(self):
        result = run_tool({
            "urls": [
                "https://example.com",
                "https://thisdomaindoesnotexist12345.com"
            ]
        })
        assert result["total"] == 2
        assert result["successful"] == 1
        assert result["failed"] == 1

    def test_batch_with_blocked_domain(self):
        result = run_tool({
            "urls": [
                "https://example.com",
                "https://www.wsj.com/article"
            ]
        })
        assert result["successful"] >= 1
        assert result["failed"] >= 1
