#!/usr/bin/env python3
"""git_commit — Creates a commit with path sandbox validation."""

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from git_validator import validate_repo_path, is_protected_branch


def main():
    input_data = json.load(sys.stdin)
    repo_path = input_data.get("repo_path", ".").strip()
    message = input_data.get("message", "").strip()
    add_all = input_data.get("add_all", False)
    files = input_data.get("files", [])

    if not message:
        json.dump({"error": "No commit message provided"}, sys.stdout)
        sys.exit(1)

    allowed, canonical, error = validate_repo_path(repo_path)
    if not allowed:
        print(error, file=sys.stderr)
        sys.exit(1)

    def git(*args):
        return subprocess.run(
            ["git", "-C", canonical] + list(args),
            capture_output=True, text=True, timeout=15,
        )

    # Stage files
    if add_all:
        git("add", "-A")
    elif files:
        for f in files:
            git("add", f)

    # Check current branch for protected branch warning
    branch = git("branch", "--show-current").stdout.strip()
    warning = ""
    if is_protected_branch(branch):
        warning = f"Warning: committing on protected branch '{branch}'"

    # Commit
    result = git("commit", "-m", message)
    if result.returncode != 0:
        print(f"Commit failed: {result.stderr.strip()}", file=sys.stderr)
        sys.exit(1)

    commit_hash = git("rev-parse", "HEAD").stdout.strip()
    files_committed = len([f for f in git("diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD").stdout.strip().split("\n") if f])

    output = {
        "commit_hash": commit_hash,
        "message": message,
        "files_committed": files_committed,
    }
    if warning:
        output["warning"] = warning

    json.dump(output, sys.stdout)


if __name__ == "__main__":
    main()
