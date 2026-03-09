"""Tests for web_fetch tool."""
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
        capture_output=True, text=True, timeout=30,
    )
    return json.loads(result.stdout)


@pytest.mark.network
class TestWebFetch:

    def test_fetch_simple_page(self):
        """Fetch a reliable public page."""
        result = run_tool({"url": "https://example.com"})
        assert result["success"] is True
        assert result["url"] == "https://example.com"
        assert result["word_count"] > 0

    def test_fetch_with_title(self):
        """Extracted title should not be empty."""
        result = run_tool({"url": "https://example.com"})
        assert result["title"] != ""

    def test_blocked_domain(self):
        """Blocked domains should fail gracefully."""
        result = run_tool({"url": "https://www.wsj.com/some-article"})
        assert result["success"] is False
        assert "blocked" in result.get("error", "").lower()

    def test_invalid_url(self):
        """Invalid URL scheme should error."""
        result = run_tool({"url": "ftp://example.com"})
        assert "error" in result

    def test_empty_url(self):
        result = run_tool({"url": ""})
        assert "error" in result

    def test_nonexistent_domain(self):
        result = run_tool({"url": "https://thisdomaindoesnotexist12345.com"})
        assert result["success"] is False

    def test_timeout_respected(self):
        """Short timeout should not hang."""
        result = run_tool({"url": "https://example.com", "timeout": 2})
        assert result["url"] == "https://example.com"
