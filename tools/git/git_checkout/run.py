#!/usr/bin/env python3
"""git_checkout — Switches branches with dirty-state warning and sandbox validation."""

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from git_validator import validate_repo_path


def main():
    input_data = json.load(sys.stdin)
    repo_path = input_data.get("repo_path", ".").strip()
    branch = input_data.get("branch", "").strip()
    create = input_data.get("create", False)

    if not branch:
        json.dump({"error": "No branch specified"}, sys.stdout)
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

    previous_branch = git("branch", "--show-current").stdout.strip()

    # Check for dirty state
    warning = ""
    porcelain = git("status", "--porcelain").stdout.strip()
    if porcelain:
        warning = "Working tree has uncommitted changes"

    # Checkout
    if create:
        result = git("checkout", "-b", branch)
    else:
        result = git("checkout", branch)

    if result.returncode != 0:
        print(f"Checkout failed: {result.stderr.strip()}", file=sys.stderr)
        sys.exit(1)

    output = {
        "branch": branch,
        "previous_branch": previous_branch,
    }
    if warning:
        output["warning"] = warning

    json.dump(output, sys.stdout)


if __name__ == "__main__":
    main()
