"""Tests for schedule_cancel tool."""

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


def add_test_job(db_path: str, name: str):
    sys.path.insert(0, str(SHARED_DIR))
    from scheduler_db import add_job
    return add_job(
        name=name, job_type="once", tool_name="system_info",
        arguments={}, agent="reader", run_at="+1h", db_path=db_path,
    )


class TestScheduleCancel:

    def test_cancel_by_id(self, tmp_db):
        job = add_test_job(tmp_db, "cancel-me")
        result = run_tool({"job_id": job["job_id"]}, tmp_db)
        assert result["status"] == "cancelled"
        assert result["job_id"] == job["job_id"]
        assert result["name"] == "cancel-me"

    def test_cancel_by_name(self, tmp_db):
        add_test_job(tmp_db, "named-job")
        result = run_tool({"name": "named-job"}, tmp_db)
        assert result["status"] == "cancelled"
        assert result["name"] == "named-job"

    def test_cancel_not_found(self, tmp_db):
        result = run_tool({"job_id": "nonexistent"}, tmp_db)
        assert "error" in result

    def test_cancel_name_not_found(self, tmp_db):
        result = run_tool({"name": "nonexistent"}, tmp_db)
        assert "error" in result

    def test_cancel_no_id_or_name(self, tmp_db):
        result = run_tool({}, tmp_db)
        assert "error" in result

    def test_cancel_then_list(self, tmp_db):
        """Cancelled job should not appear in active list."""
        job = add_test_job(tmp_db, "to-cancel")
        run_tool({"job_id": job["job_id"]}, tmp_db)

        # List active — should be empty
        list_script = TOOL_DIR.parent / "schedule_list" / "run.py"
        env = os.environ.copy()
        env["SCHEDULER_DB_PATH"] = tmp_db
        list_result = subprocess.run(
            ["python3", str(list_script)],
            input=json.dumps({}),
            capture_output=True, text=True, timeout=10,
            env=env,
        )
        data = json.loads(list_result.stdout)
        assert data["total"] == 0


class TestSchedulerDB:
    """Tests for shared scheduler_db functions."""

    def test_get_due_jobs(self, tmp_db):
        sys.path.insert(0, str(SHARED_DIR))
        from scheduler_db import add_job, get_due_jobs, get_db

        # Add a job that's already due (next_run in the past)
        add_job(name="due-job", job_type="once", tool_name="system_info",
                arguments={}, agent="reader", run_at="+1h", db_path=tmp_db)

        # Manually set next_run to the past
        db = get_db(tmp_db)
        db.execute("UPDATE scheduled_jobs SET next_run = '2020-01-01T00:00:00+00:00'")
        db.commit()
        db.close()

        due = get_due_jobs(db_path=tmp_db)
        assert len(due) == 1
        assert due[0]["name"] == "due-job"

    def test_mark_completed_once(self, tmp_db):
        sys.path.insert(0, str(SHARED_DIR))
        from scheduler_db import add_job, mark_job_completed, get_db

        job = add_job(name="one-shot", job_type="once", tool_name="system_info",
                      arguments={}, agent="reader", run_at="+1h", db_path=tmp_db)

        mark_job_completed(job["job_id"], success=True, db_path=tmp_db)

        db = get_db(tmp_db)
        row = db.execute("SELECT * FROM scheduled_jobs WHERE id = ?",
                         (job["job_id"],)).fetchone()
        db.close()
        assert row["status"] == "completed"
        assert row["run_count"] == 1

    def test_mark_failed_recurring(self, tmp_db):
        sys.path.insert(0, str(SHARED_DIR))
        from scheduler_db import add_job, mark_job_completed, get_db

        job = add_job(name="recurring-fail", job_type="recurring", tool_name="system_info",
                      arguments={}, agent="reader", cron_expression="0 7 * * *",
                      db_path=tmp_db)

        # First failure — should stay active
        mark_job_completed(job["job_id"], success=False, error="timeout", db_path=tmp_db)
        db = get_db(tmp_db)
        row = db.execute("SELECT * FROM scheduled_jobs WHERE id = ?",
                         (job["job_id"],)).fetchone()
        db.close()
        assert row["status"] == "active"
        assert row["fail_count"] == 1

    def test_max_retries_fails_job(self, tmp_db):
        sys.path.insert(0, str(SHARED_DIR))
        from scheduler_db import add_job, mark_job_completed, get_db

        job = add_job(name="will-fail", job_type="recurring", tool_name="system_info",
                      arguments={}, agent="reader", cron_expression="0 7 * * *",
                      db_path=tmp_db)

        # Fail MAX_RETRIES times (default 3)
        for _ in range(3):
            mark_job_completed(job["job_id"], success=False, error="err", db_path=tmp_db)

        db = get_db(tmp_db)
        row = db.execute("SELECT * FROM scheduled_jobs WHERE id = ?",
                         (job["job_id"],)).fetchone()
        db.close()
        assert row["status"] == "failed"
