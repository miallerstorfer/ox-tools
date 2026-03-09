#!/usr/bin/env python3
"""git_push — Pushes to remote with validation. No --force, protected branches blocked."""

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from git_validator import validate_repo_path, validate_remote_url, is_protected_branch


def main():
    input_data = json.load(sys.stdin)
    repo_path = input_data.get("repo_path", ".").strip()
    remote = input_data.get("remote", "origin").strip()
    branch = input_data.get("branch", "").strip()
    set_upstream = input_data.get("set_upstream", False)

    allowed, canonical, error = validate_repo_path(repo_path)
    if not allowed:
        print(error, file=sys.stderr)
        sys.exit(1)

    def git(*args):
        return subprocess.run(
            ["git", "-C", canonical] + list(args),
            capture_output=True, text=True, timeout=60,
        )

    # Resolve branch
    if not branch:
        branch = git("branch", "--show-current").stdout.strip()
    if not branch:
        print("Cannot determine current branch", file=sys.stderr)
        sys.exit(1)

    # Block push to protected branches
    if is_protected_branch(branch):
        print(f"Push to protected branch blocked: {branch}", file=sys.stderr)
        sys.exit(1)

    # Validate remote URL
    remote_url = git("remote", "get-url", remote).stdout.strip()
    if not remote_url:
        print(f"Remote '{remote}' not found", file=sys.stderr)
        sys.exit(1)
    url_ok, url_err = validate_remote_url(remote_url)
    if not url_ok:
        print(url_err, file=sys.stderr)
        sys.exit(1)

    # Push (NEVER --force)
    args = ["push"]
    if set_upstream:
        args.append("-u")
    args.extend([remote, branch])

    result = git(*args)
    if result.returncode != 0:
        print(f"Push failed: {result.stderr.strip()}", file=sys.stderr)
        sys.exit(1)

    json.dump({
        "remote": remote,
        "branch": branch,
        "success": True,
    }, sys.stdout)


if __name__ == "__main__":
    main()
