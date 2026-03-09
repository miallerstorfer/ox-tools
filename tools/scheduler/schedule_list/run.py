#!/usr/bin/env python3
"""schedule_list — Lists scheduled jobs."""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from scheduler_db import list_jobs


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    status = input_data.get("status", "active")
    limit = min(input_data.get("limit", 20), 100)

    db_path = os.environ.get("SCHEDULER_DB_PATH", "")
    jobs = list_jobs(status=status, limit=limit, db_path=db_path)

    json.dump({
        "jobs": jobs,
        "total": len(jobs),
    }, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
