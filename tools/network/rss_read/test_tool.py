"""Tests for rss_read tool."""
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
class TestRssRead:

    def test_read_valid_feed(self):
        """Read a known, stable RSS feed."""
        result = run_tool({
            "url": "https://feeds.bbci.co.uk/news/world/rss.xml",
            "count": 3,
        })
        assert result["entry_count"] <= 3
        assert result["feed_title"] != ""
        assert len(result["entries"]) > 0

    def test_entry_structure(self):
        """Each entry should have title, url, published, summary."""
        result = run_tool({
            "url": "https://feeds.bbci.co.uk/news/world/rss.xml",
            "count": 1,
        })
        entry = result["entries"][0]
        assert "title" in entry
        assert "url" in entry
        assert "published" in entry
        assert "summary" in entry

    def test_count_limit(self):
        """Count parameter limits results."""
        result = run_tool({
            "url": "https://feeds.bbci.co.uk/news/world/rss.xml",
            "count": 2,
        })
        assert result["entry_count"] <= 2

    def test_since_filter(self):
        """Since parameter filters old entries."""
        # Use a future date — should return 0 entries
        result = run_tool({
            "url": "https://feeds.bbci.co.uk/news/world/rss.xml",
            "since": "2099-01-01T00:00:00",
        })
        assert result["entry_count"] == 0

    def test_invalid_feed_url(self):
        """Invalid feed URL should error gracefully."""
        result = run_tool({
            "url": "https://thisdomaindoesnotexist12345.com/feed.xml",
        })
        assert result["entry_count"] == 0

    def test_empty_url(self):
        """Empty URL should error."""
        result = run_tool({"url": ""})
        assert "error" in result

    def test_html_stripped_from_summary(self):
        """HTML tags should be stripped from summaries."""
        result = run_tool({
            "url": "https://feeds.bbci.co.uk/news/world/rss.xml",
            "count": 1,
        })
        if result["entries"]:
            summary = result["entries"][0]["summary"]
            assert "<" not in summary or ">" not in summary
