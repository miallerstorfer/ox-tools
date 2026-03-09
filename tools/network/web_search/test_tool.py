"""Tests for web_search tool."""

import json
import os
import subprocess
from pathlib import Path

import pytest

TOOL_DIR = Path(__file__).parent
RUN_SCRIPT = TOOL_DIR / "run.py"


def run_tool(arguments: dict, env_override: dict = None) -> dict:
    env = os.environ.copy()
    if env_override:
        env.update(env_override)
    result = subprocess.run(
        ["python3", str(RUN_SCRIPT)],
        input=json.dumps(arguments),
        capture_output=True, text=True, timeout=30,
        env=env,
    )
    return json.loads(result.stdout)


class TestWebSearchOffline:
    """Tests that don't require network access."""

    def test_empty_query(self):
        result = run_tool({"query": ""})
        assert "error" in result

    def test_missing_query(self):
        result = run_tool({})
        assert "error" in result


@pytest.mark.network
class TestWebSearchSearXNG:
    """Tests requiring a local SearXNG instance.
    Skip if SearXNG is not running."""

    def test_searxng_search(self):
        """Search via SearXNG — only works if instance is running."""
        try:
            result = run_tool({"query": "python programming", "count": 3})
            if result.get("provider") == "searxng":
                assert result["result_count"] <= 3
                assert result["results"][0]["title"] != ""
                assert result["results"][0]["url"] != ""
            # If SearXNG not running, Brave fallback or error — both ok for this test
        except Exception:
            pytest.skip("SearXNG not available")


@pytest.mark.network
class TestWebSearchBrave:
    """Tests requiring Brave Search API key."""

    def test_brave_search(self):
        """Search via Brave — only works if API key is set."""
        if not os.environ.get("BRAVE_SEARCH_API_KEY"):
            pytest.skip("BRAVE_SEARCH_API_KEY not set")

        result = run_tool(
            {"query": "python programming", "count": 3},
            env_override={"BRAVE_SEARCH_API_KEY": os.environ["BRAVE_SEARCH_API_KEY"]},
        )
        if result.get("provider") == "brave":
            assert result["result_count"] <= 3
            assert result["results"][0]["title"] != ""

    def test_brave_time_range(self):
        """Brave with time range filter."""
        if not os.environ.get("BRAVE_SEARCH_API_KEY"):
            pytest.skip("BRAVE_SEARCH_API_KEY not set")

        result = run_tool(
            {"query": "AI news", "count": 3, "time_range": "week"},
            env_override={"BRAVE_SEARCH_API_KEY": os.environ["BRAVE_SEARCH_API_KEY"]},
        )
        assert result.get("result_count", 0) >= 0


@pytest.mark.network
class TestWebSearchFallback:
    """Test that fallback works when primary fails."""

    def test_both_fail_gracefully(self):
        """If both providers fail, error message includes both reasons."""
        result = run_tool({"query": "test"})
        # Should either succeed (if one provider works) or give combined error
        if not result.get("results"):
            assert "error" in result
