#!/usr/bin/env python3
"""git_branch — Lists, creates, or deletes branches with sandbox validation."""

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from git_validator import validate_repo_path, is_protected_branch


def main():
    input_data = json.load(sys.stdin)
    repo_path = input_data.get("repo_path", ".").strip()
    action = input_data.get("action", "list")
    name = input_data.get("name", "").strip()
    show_all = input_data.get("all", False)

    allowed, canonical, error = validate_repo_path(repo_path)
    if not allowed:
        print(error, file=sys.stderr)
        sys.exit(1)

    def git(*args):
        return subprocess.run(
            ["git", "-C", canonical] + list(args),
            capture_output=True, text=True, timeout=15,
        )

    current = git("branch", "--show-current").stdout.strip()

    if action == "list":
        args = ["-a"] if show_all else []
        result = git("branch", *args)
        branches = []
        for line in result.stdout.strip().split("\n"):
            line = line.strip()
            if line:
                is_current = line.startswith("* ")
                branch_name = line.lstrip("* ").strip()
                branches.append({
                    "name": branch_name,
                    "current": is_current,
                })
        json.dump({
            "branches": branches,
            "current": current,
        }, sys.stdout)

    elif action == "create":
        if not name:
            json.dump({"error": "Branch name required for create"}, sys.stdout)
            sys.exit(1)
        result = git("branch", name)
        if result.returncode != 0:
            print(f"Branch create failed: {result.stderr.strip()}", file=sys.stderr)
            sys.exit(1)
        json.dump({
            "created": name,
            "current": current,
        }, sys.stdout)

    elif action == "delete":
        if not name:
            json.dump({"error": "Branch name required for delete"}, sys.stdout)
            sys.exit(1)
        if is_protected_branch(name):
            print(f"Cannot delete protected branch: {name}", file=sys.stderr)
            sys.exit(1)
        result = git("branch", "-d", name)
        if result.returncode != 0:
            print(f"Branch delete failed: {result.stderr.strip()}", file=sys.stderr)
            sys.exit(1)
        json.dump({
            "deleted": name,
            "current": current,
        }, sys.stdout)

    else:
        json.dump({"error": f"Unknown action: {action}"}, sys.stdout)
        sys.exit(1)


if __name__ == "__main__":
    main()
