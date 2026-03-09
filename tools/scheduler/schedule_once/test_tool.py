"""Tests for schedule_once tool."""

import json
import os
import subprocess
import tempfile
from datetime import datetime, timezone, timedelta
from pathlib import Path

import pytest

TOOL_DIR = Path(__file__).parent
RUN_SCRIPT = TOOL_DIR / "run.py"


@pytest.fixture
def tmp_db(tmp_path):
    """Provide a temporary DB path for test isolation."""
    return str(tmp_path / "test_scheduler.db")


def run_tool(arguments: dict, db_path: str) -> dict:
    env = os.environ.copy()
    env["SCHEDULER_DB_PATH"] = db_path
    result = subprocess.run(
        ["python3", str(RUN_SCRIPT)],
        input=json.dumps(arguments),
        capture_output=True, text=True, timeout=10,
        env=env,
    )
    return json.loads(result.stdout)


class TestScheduleOnce:

    def test_relative_time_2h(self, tmp_db):
        result = run_tool({
            "name": "test-job",
            "tool_name": "system_info",
            "run_at": "+2h",
        }, tmp_db)
        assert "error" not in result
        assert result["job_id"]
        assert result["name"] == "test-job"
        assert result["status"] == "active"
        # next_run should be ~2 hours from now
        next_run = datetime.fromisoformat(result["next_run"])
        expected = datetime.now(timezone.utc) + timedelta(hours=2)
        assert abs((next_run - expected).total_seconds()) < 60

    def test_relative_time_30m(self, tmp_db):
        result = run_tool({
            "name": "quick-job",
            "tool_name": "system_info",
            "run_at": "+30m",
        }, tmp_db)
        assert "error" not in result
        next_run = datetime.fromisoformat(result["next_run"])
        expected = datetime.now(timezone.utc) + timedelta(minutes=30)
        assert abs((next_run - expected).total_seconds()) < 60

    def test_iso_8601(self, tmp_db):
        future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        result = run_tool({
            "name": "tomorrow-job",
            "tool_name": "system_info",
            "run_at": future,
        }, tmp_db)
        assert "error" not in result
        assert result["next_run"]

    def test_missing_name(self, tmp_db):
        result = run_tool({
            "tool_name": "system_info",
            "run_at": "+1h",
        }, tmp_db)
        assert "error" in result

    def test_missing_tool_name(self, tmp_db):
        result = run_tool({
            "name": "test",
            "run_at": "+1h",
        }, tmp_db)
        assert "error" in result

    def test_missing_run_at(self, tmp_db):
        result = run_tool({
            "name": "test",
            "tool_name": "system_info",
        }, tmp_db)
        assert "error" in result

    def test_invalid_run_at(self, tmp_db):
        result = run_tool({
            "name": "test",
            "tool_name": "system_info",
            "run_at": "not-a-date",
        }, tmp_db)
        assert "error" in result

    def test_with_arguments(self, tmp_db):
        result = run_tool({
            "name": "arg-job",
            "tool_name": "web_fetch",
            "arguments": {"url": "https://example.com"},
            "run_at": "+1h",
        }, tmp_db)
        assert "error" not in result
        assert result["tool_name"] == "web_fetch"

    def test_with_agent(self, tmp_db):
        result = run_tool({
            "name": "agent-job",
            "tool_name": "system_info",
            "run_at": "+1h",
            "agent": "writer",
        }, tmp_db)
        assert "error" not in result
