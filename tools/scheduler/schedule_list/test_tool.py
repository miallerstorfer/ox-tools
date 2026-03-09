"""Tests for schedule_list tool."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

TOOL_DIR = Path(__file__).parent
RUN_SCRIPT = TOOL_DIR / "run.py"
SHARED_DIR = TOOL_DIR.parent / "_shared"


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


def add_test_job(db_path: str, name: str, run_at: str = "+1h"):
    """Helper: add a job directly via scheduler_db."""
    sys.path.insert(0, str(SHARED_DIR))
    from scheduler_db import add_job
    return add_job(
        name=name, job_type="once", tool_name="system_info",
        arguments={}, agent="reader", run_at=run_at, db_path=db_path,
    )


class TestScheduleList:

    def test_empty_list(self, tmp_db):
        result = run_tool({}, tmp_db)
        assert result["total"] == 0
        assert result["jobs"] == []

    def test_list_active_jobs(self, tmp_db):
        add_test_job(tmp_db, "job-1")
        add_test_job(tmp_db, "job-2")
        result = run_tool({}, tmp_db)
        assert result["total"] == 2
        names = {j["name"] for j in result["jobs"]}
        assert names == {"job-1", "job-2"}

    def test_filter_by_status(self, tmp_db):
        sys.path.insert(0, str(SHARED_DIR))
        from scheduler_db import add_job, cancel_job
        add_job(name="active-job", job_type="once", tool_name="system_info",
                arguments={}, agent="reader", run_at="+1h", db_path=tmp_db)
        job = add_job(name="cancelled-job", job_type="once", tool_name="system_info",
                      arguments={}, agent="reader", run_at="+2h", db_path=tmp_db)
        cancel_job(job_id=job["job_id"], db_path=tmp_db)

        # Only active
        result = run_tool({"status": "active"}, tmp_db)
        assert result["total"] == 1
        assert result["jobs"][0]["name"] == "active-job"

        # Only cancelled
        result = run_tool({"status": "cancelled"}, tmp_db)
        assert result["total"] == 1
        assert result["jobs"][0]["name"] == "cancelled-job"

        # All
        result = run_tool({"status": "all"}, tmp_db)
        assert result["total"] == 2

    def test_limit(self, tmp_db):
        for i in range(5):
            add_test_job(tmp_db, f"job-{i}")
        result = run_tool({"limit": 3}, tmp_db)
        assert result["total"] == 3

    def test_limit_cap_100(self, tmp_db):
        # Requesting more than 100 should be capped
        result = run_tool({"limit": 200}, tmp_db)
        assert result["total"] == 0  # no jobs, but no error
