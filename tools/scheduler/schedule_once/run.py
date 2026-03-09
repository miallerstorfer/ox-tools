#!/usr/bin/env python3
"""schedule_once — Schedules a one-time tool execution."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from scheduler_db import add_job


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    name = input_data.get("name", "").strip()
    tool_name = input_data.get("tool_name", "").strip()
    arguments = input_data.get("arguments", {})
    agent = input_data.get("agent", "reader")
    run_at = input_data.get("run_at", "").strip()
    tz = input_data.get("timezone", "")

    if not name:
        json.dump({"error": "No job name provided"}, sys.stdout)
        sys.exit(1)
    if not tool_name:
        json.dump({"error": "No tool_name provided"}, sys.stdout)
        sys.exit(1)
    if not run_at:
        json.dump({"error": "No run_at provided"}, sys.stdout)
        sys.exit(1)

    try:
        import os
        db_path = os.environ.get("SCHEDULER_DB_PATH", "")
        result = add_job(
            name=name,
            job_type="once",
            tool_name=tool_name,
            arguments=arguments,
            agent=agent,
            run_at=run_at,
            timezone_str=tz,
            db_path=db_path,
        )
        json.dump(result, sys.stdout, ensure_ascii=False)
    except ValueError as e:
        json.dump({"error": str(e)}, sys.stdout)
        sys.exit(1)


if __name__ == "__main__":
    main()
