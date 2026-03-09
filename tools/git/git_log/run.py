#!/usr/bin/env python3
"""git_log — Shows commit history with path sandbox validation and entry limit."""

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from git_validator import validate_repo_path, MAX_LOG_ENTRIES


def main():
    input_data = json.load(sys.stdin)
    repo_path = input_data.get("repo_path", ".").strip()
    limit = input_data.get("limit", 10)
    author = input_data.get("author", "")
    since = input_data.get("since", "")

    # Cap limit
    limit = min(limit, MAX_LOG_ENTRIES)

    allowed, canonical, error = validate_repo_path(repo_path)
    if not allowed:
        print(error, file=sys.stderr)
        sys.exit(1)

    args = ["git", "-C", canonical, "log", f"--format=%H|%an|%aI|%s", f"-n{limit}"]
    if author:
        args.append(f"--author={author}")
    if since:
        args.append(f"--since={since}")

    result = subprocess.run(args, capture_output=True, text=True, timeout=10)
    commits = []

    if result.stdout.strip():
        for line in result.stdout.strip().split("\n"):
            parts = line.split("|", 3)
            if len(parts) == 4:
                commits.append({
                    "hash": parts[0],
                    "author": parts[1],
                    "date": parts[2],
                    "subject": parts[3],
                })

    json.dump({
        "commits": commits,
        "total": len(commits),
    }, sys.stdout)


if __name__ == "__main__":
    main()
