"""
Shared database access for scheduler tools.

Single SQLite file, created on first access.
All tools import from here for consistent DB handling.
"""

import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Optional, List, Dict

import yaml


def _find_config() -> dict:
    """Find and load scheduler.yaml config."""
    candidates = [
        Path(os.environ.get("TOOL_SERVER_CONFIG", "")).parent / "scheduler.yaml",
        Path(__file__).resolve().parent.parent.parent.parent / "config" / "scheduler.yaml",
    ]
    for path in candidates:
        try:
            if path.exists():
                with open(path) as f:
                    return yaml.safe_load(f) or {}
        except (OSError, TypeError):
            continue
    return {}


_CONFIG = _find_config()

# DB path: check env override first (for tests), then config
_DB_PATH_ENV = os.environ.get("SCHEDULER_DB_PATH", "")
_DB_PATH_CONFIG = _CONFIG.get("database_path", "./data/scheduler.db")
DB_PATH = _DB_PATH_ENV or os.path.expanduser(_DB_PATH_CONFIG)

DEFAULT_TIMEZONE = _CONFIG.get("default_timezone", "Europe/Vienna")
MAX_ACTIVE_JOBS = _CONFIG.get("max_active_jobs", 100)
ALLOWED_TRIGGER_TOOLS: List[str] = _CONFIG.get("allowed_trigger_tools", [])
MAX_RETRIES = _CONFIG.get("max_retries", 3)

_SCHEMA = """\
CREATE TABLE IF NOT EXISTS scheduled_jobs (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    job_type TEXT NOT NULL,
    tool_name TEXT NOT NULL,
    arguments TEXT NOT NULL DEFAULT '{}',
    agent TEXT NOT NULL DEFAULT 'reader',
    run_at TEXT,
    cron_expression TEXT,
    timezone TEXT DEFAULT 'Europe/Vienna',
    status TEXT DEFAULT 'active',
    last_run TEXT,
    next_run TEXT,
    run_count INTEGER DEFAULT 0,
    fail_count INTEGER DEFAULT 0,
    last_error TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_next_run ON scheduled_jobs(next_run)
    WHERE status = 'active';
CREATE INDEX IF NOT EXISTS idx_status ON scheduled_jobs(status);
"""


def get_db(db_path: str = "") -> sqlite3.Connection:
    """Get database connection, create schema if needed."""
    path = db_path or DB_PATH
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(_SCHEMA)
    return conn


def generate_id() -> str:
    return str(uuid.uuid4())[:8]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_relative_time(relative: str) -> datetime:
    """Parse relative time strings like +2h, +30m, +1d, +15m."""
    relative = relative.strip()
    if not relative.startswith("+"):
        raise ValueError(f"Relative time must start with +: {relative}")

    value = relative[1:-1]
    unit = relative[-1].lower()

    try:
        num = int(value)
    except ValueError:
        raise ValueError(f"Invalid number in relative time: {relative}")

    now = datetime.now(timezone.utc)
    if unit == "m":
        return now + timedelta(minutes=num)
    elif unit == "h":
        return now + timedelta(hours=num)
    elif unit == "d":
        return now + timedelta(days=num)
    elif unit == "w":
        return now + timedelta(weeks=num)
    else:
        raise ValueError(f"Unknown time unit: {unit} (use m/h/d/w)")


def parse_run_at(run_at: str) -> str:
    """Parse run_at to ISO 8601 — supports absolute and relative."""
    if run_at.startswith("+"):
        dt = parse_relative_time(run_at)
        return dt.isoformat()
    else:
        dt = datetime.fromisoformat(run_at.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.isoformat()


def validate_cron(cron_expression: str) -> None:
    """Validate a 5-field cron expression."""
    fields = cron_expression.strip().split()
    if len(fields) != 5:
        raise ValueError(f"Cron expression must have 5 fields, got {len(fields)}: '{cron_expression}'")

    labels = ["minute", "hour", "day_of_month", "month", "day_of_week"]
    ranges = [(0, 59), (0, 23), (1, 31), (1, 12), (0, 6)]

    for i, (field, label, (lo, hi)) in enumerate(zip(fields, labels, ranges)):
        if field == "*":
            continue
        if field.startswith("*/"):
            try:
                step = int(field[2:])
                if step < 1:
                    raise ValueError
            except ValueError:
                raise ValueError(f"Invalid step in {label}: '{field}'")
            continue
        try:
            val = int(field)
            if not (lo <= val <= hi):
                raise ValueError(f"{label} value {val} out of range ({lo}-{hi})")
        except ValueError as e:
            if "out of range" in str(e):
                raise
            raise ValueError(f"Invalid {label} field: '{field}'")


def calculate_next_cron_run(cron_expression: str) -> str:
    """Calculate the next run time from a cron expression.

    Simple cron parser for 5-field expressions:
    minute hour day_of_month month day_of_week

    Supports: numbers, *, */N
    Note: day_of_week 0=Monday (Python convention), matching standard cron 1=Mon.
    """
    fields = cron_expression.strip().split()
    if len(fields) != 5:
        raise ValueError(f"Cron expression must have 5 fields: {cron_expression}")

    def matches(field: str, value: int) -> bool:
        if field == "*":
            return True
        if field.startswith("*/"):
            step = int(field[2:])
            return value % step == 0
        return int(field) == value

    now = datetime.now(timezone.utc)
    candidate = now.replace(second=0, microsecond=0) + timedelta(minutes=1)
    for _ in range(48 * 60):
        if (matches(fields[0], candidate.minute) and
            matches(fields[1], candidate.hour) and
            matches(fields[2], candidate.day) and
            matches(fields[3], candidate.month) and
            matches(fields[4], candidate.weekday())):
            return candidate.isoformat()
        candidate += timedelta(minutes=1)

    raise ValueError(f"No matching time found in next 48h for: {cron_expression}")


def add_job(
    name: str,
    job_type: str,
    tool_name: str,
    arguments: dict,
    agent: str,
    run_at: Optional[str] = None,
    cron_expression: Optional[str] = None,
    timezone_str: str = "",
    db_path: str = "",
) -> dict:
    """Add a new scheduled job."""
    if ALLOWED_TRIGGER_TOOLS and tool_name not in ALLOWED_TRIGGER_TOOLS:
        raise ValueError(f"Tool '{tool_name}' not in allowed trigger tools")

    db = get_db(db_path)

    count = db.execute(
        "SELECT COUNT(*) FROM scheduled_jobs WHERE status = 'active'"
    ).fetchone()[0]
    if count >= MAX_ACTIVE_JOBS:
        db.close()
        raise ValueError(f"Max active jobs reached ({MAX_ACTIVE_JOBS})")

    job_id = generate_id()
    now = now_iso()
    tz = timezone_str or DEFAULT_TIMEZONE

    if job_type == "once" and run_at:
        next_run = parse_run_at(run_at)
    elif job_type == "recurring" and cron_expression:
        validate_cron(cron_expression)
        next_run = calculate_next_cron_run(cron_expression)
    else:
        db.close()
        raise ValueError("once needs run_at, recurring needs cron_expression")

    db.execute(
        """INSERT INTO scheduled_jobs
           (id, name, job_type, tool_name, arguments, agent,
            run_at, cron_expression, timezone, status, next_run,
            created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?, ?)""",
        (job_id, name, job_type, tool_name, json.dumps(arguments),
         agent, run_at, cron_expression, tz, next_run, now, now)
    )
    db.commit()
    db.close()

    return {
        "job_id": job_id,
        "name": name,
        "job_type": job_type,
        "tool_name": tool_name,
        "next_run": next_run,
        "status": "active",
    }


def list_jobs(status: str = "active", limit: int = 20, db_path: str = "") -> list:
    """List scheduled jobs."""
    db = get_db(db_path)
    if status == "all":
        rows = db.execute(
            "SELECT * FROM scheduled_jobs ORDER BY next_run ASC LIMIT ?",
            (limit,)
        ).fetchall()
    else:
        rows = db.execute(
            "SELECT * FROM scheduled_jobs WHERE status = ? ORDER BY next_run ASC LIMIT ?",
            (status, limit)
        ).fetchall()
    db.close()
    return [dict(row) for row in rows]


def cancel_job(job_id: str = "", name: str = "", db_path: str = "") -> dict:
    """Cancel a job by ID or name."""
    db = get_db(db_path)
    now = now_iso()

    if job_id:
        row = db.execute(
            "SELECT * FROM scheduled_jobs WHERE id = ?", (job_id,)
        ).fetchone()
    elif name:
        row = db.execute(
            "SELECT * FROM scheduled_jobs WHERE name = ? AND status = 'active' LIMIT 1",
            (name,)
        ).fetchone()
    else:
        db.close()
        raise ValueError("Either job_id or name required")

    if not row:
        db.close()
        raise ValueError(f"Job not found: {job_id or name}")

    db.execute(
        "UPDATE scheduled_jobs SET status = 'cancelled', updated_at = ? WHERE id = ?",
        (now, row["id"])
    )
    db.commit()
    db.close()

    return {"job_id": row["id"], "name": row["name"], "status": "cancelled"}


def get_due_jobs(db_path: str = "") -> list:
    """Get all active jobs that are due (next_run <= now)."""
    db = get_db(db_path)
    now = now_iso()
    rows = db.execute(
        "SELECT * FROM scheduled_jobs WHERE status = 'active' AND next_run <= ?",
        (now,)
    ).fetchall()
    db.close()
    return [dict(row) for row in rows]


def mark_job_completed(
    job_id: str, success: bool, error: str = "", db_path: str = ""
) -> None:
    """Mark a job as completed or update for next run."""
    db = get_db(db_path)
    now = now_iso()
    row = db.execute(
        "SELECT * FROM scheduled_jobs WHERE id = ?", (job_id,)
    ).fetchone()

    if not row:
        db.close()
        return

    if row["job_type"] == "once":
        new_status = "completed" if success else "failed"
        db.execute(
            """UPDATE scheduled_jobs
               SET status = ?, last_run = ?, run_count = run_count + 1,
                   fail_count = fail_count + ?, last_error = ?, updated_at = ?
               WHERE id = ?""",
            (new_status, now, 0 if success else 1, error, now, job_id)
        )
    else:
        try:
            next_run = calculate_next_cron_run(row["cron_expression"])
        except ValueError:
            next_run = now

        fail_count = row["fail_count"] + (0 if success else 1)
        if success:
            fail_count = 0
        new_status = "active" if fail_count < MAX_RETRIES else "failed"

        db.execute(
            """UPDATE scheduled_jobs
               SET status = ?, last_run = ?, next_run = ?,
                   run_count = run_count + 1, fail_count = ?,
                   last_error = ?, updated_at = ?
               WHERE id = ?""",
            (new_status, now, next_run, fail_count, error, now, job_id)
        )

    db.commit()
    db.close()
