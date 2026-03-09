#!/usr/bin/env python3
"""git_status — Shows repository status with path sandbox validation."""

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from git_validator import validate_repo_path


def main():
    input_data = json.load(sys.stdin)
    repo_path = input_data.get("repo_path", ".").strip()

    allowed, canonical, error = validate_repo_path(repo_path)
    if not allowed:
        print(error, file=sys.stderr)
        sys.exit(1)

    def git(*args):
        return subprocess.run(
            ["git", "-C", canonical] + list(args),
            capture_output=True, text=True, timeout=10,
        )

    branch = git("branch", "--show-current").stdout.strip() or "HEAD detached"
    staged = [f for f in git("diff", "--cached", "--name-only").stdout.strip().split("\n") if f]
    modified = [f for f in git("diff", "--name-only").stdout.strip().split("\n") if f]
    untracked = [f for f in git("ls-files", "--others", "--exclude-standard").stdout.strip().split("\n") if f]
    clean = git("status", "--porcelain").stdout.strip() == ""

    json.dump({
        "branch": branch,
        "staged": staged,
        "modified": modified,
        "untracked": untracked,
        "clean": clean,
    }, sys.stdout)


if __name__ == "__main__":
    main()
