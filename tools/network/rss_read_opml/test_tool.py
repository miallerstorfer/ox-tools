"""Tests for rss_read_opml tool."""
import json
import subprocess
import tempfile
from pathlib import Path
import pytest

TOOL_DIR = Path(__file__).parent
RUN_SCRIPT = TOOL_DIR / "run.py"

SAMPLE_OPML = """<?xml version="1.0" encoding="UTF-8"?>
<opml version="2.0">
  <head><title>Test Feeds</title></head>
  <body>
    <outline text="BBC World" xmlUrl="https://feeds.bbci.co.uk/news/world/rss.xml" />
    <outline text="Reuters Top" xmlUrl="https://feeds.reuters.com/reuters/topNews" />
  </body>
</opml>"""


def run_tool(arguments: dict) -> dict:
    result = subprocess.run(
        ["python3", str(RUN_SCRIPT)],
        input=json.dumps(arguments),
        capture_output=True, text=True, timeout=120,
    )
    return json.loads(result.stdout)


@pytest.mark.network
class TestRssReadOpml:

    def test_read_opml(self):
        """Read feeds from a valid OPML file."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.opml', delete=False) as f:
            f.write(SAMPLE_OPML)
            opml_path = f.name

        result = run_tool({"opml_path": opml_path, "count_per_feed": 2})
        assert result["total_feeds"] == 2
        assert result["total_entries"] > 0

    def test_opml_not_found(self):
        """Missing OPML file should error."""
        result = run_tool({"opml_path": "/nonexistent/feeds.opml"})
        assert "error" in result

    def test_opml_empty_path(self):
        result = run_tool({"opml_path": ""})
        assert "error" in result

    def test_opml_with_since(self):
        """Since filter should apply to all feeds."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.opml', delete=False) as f:
            f.write(SAMPLE_OPML)
            opml_path = f.name

        # Future date — no entries should match
        result = run_tool({
            "opml_path": opml_path,
            "since": "2099-01-01T00:00:00",
        })
        assert result["total_entries"] == 0

    def test_opml_count_per_feed(self):
        """Count per feed should be respected."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.opml', delete=False) as f:
            f.write(SAMPLE_OPML)
            opml_path = f.name

        result = run_tool({"opml_path": opml_path, "count_per_feed": 1})
        for feed in result["feeds"]:
            assert feed["entry_count"] <= 1
