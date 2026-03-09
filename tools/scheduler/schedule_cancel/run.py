#!/usr/bin/env python3
"""schedule_cancel — Cancels a scheduled job."""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from scheduler_db import cancel_job


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    job_id = input_data.get("job_id", "").strip()
    name = input_data.get("name", "").strip()

    if not job_id and not name:
        json.dump({"error": "Either job_id or name required"}, sys.stdout)
        sys.exit(1)

    try:
        db_path = os.environ.get("SCHEDULER_DB_PATH", "")
        result = cancel_job(job_id=job_id, name=name, db_path=db_path)
        json.dump(result, sys.stdout, ensure_ascii=False)
    except ValueError as e:
        json.dump({"error": str(e)}, sys.stdout)
        sys.exit(1)


if __name__ == "__main__":
    main()
