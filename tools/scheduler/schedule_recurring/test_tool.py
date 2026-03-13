"""Tests for schedule_recurring tool."""

import json
import os
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

TOOL_DIR = Path(__file__).parent
RUN_SCRIPT = TOOL_DIR / "run.py"


@pytest.fixture
def tmp_db(tmp_path):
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


class TestScheduleRecurring:

    def test_every_30_min(self, tmp_db):
        result = run_tool({
            "name": "half-hourly",
            "tool_name": "system_info",
            "cron": "*/30 * * * *",
        }, tmp_db)
        assert "error" not in result
        assert result["job_id"]
        assert result["cron"] == "*/30 * * * *"
        assert result["status"] == "active"
        # next_run should be within 30 minutes
        next_run = datetime.fromisoformat(result["next_run"])
        now = datetime.now(timezone.utc)
        diff = (next_run - now).total_seconds()
        assert 0 < diff <= 1800 + 60  # 30min + tolerance

    def test_daily_7am(self, tmp_db):
        result = run_tool({
            "name": "morning-briefing",
            "tool_name": "weather_current",
            "cron": "0 7 * * *",
        }, tmp_db)
        assert "error" not in result
        next_run = datetime.fromisoformat(result["next_run"])
        assert next_run.hour == 7
        assert next_run.minute == 0

    def test_hourly_schedule(self, tmp_db):
        result = run_tool({
            "name": "hourly-check",
            "tool_name": "system_info",
            "cron": "0 * * * *",
        }, tmp_db)
        assert "error" not in result
        next_run = datetime.fromisoformat(result["next_run"])
        assert next_run.minute == 0
        now = datetime.now(timezone.utc)
        diff = (next_run - now).total_seconds()
        assert 0 < diff <= 3660  # within the next hour + tolerance

    def test_invalid_cron_too_few_fields(self, tmp_db):
        result = run_tool({
            "name": "bad-cron",
            "tool_name": "system_info",
            "cron": "* * *",
        }, tmp_db)
        assert "error" in result

    def test_invalid_cron_out_of_range(self, tmp_db):
        result = run_tool({
            "name": "bad-cron",
            "tool_name": "system_info",
            "cron": "99 * * * *",
        }, tmp_db)
        assert "error" in result

    def test_missing_name(self, tmp_db):
        result = run_tool({
            "tool_name": "system_info",
            "cron": "0 7 * * *",
        }, tmp_db)
        assert "error" in result

    def test_missing_tool_name(self, tmp_db):
        result = run_tool({
            "name": "test",
            "cron": "0 7 * * *",
        }, tmp_db)
        assert "error" in result

    def test_missing_cron(self, tmp_db):
        result = run_tool({
            "name": "test",
            "tool_name": "system_info",
        }, tmp_db)
        assert "error" in result
