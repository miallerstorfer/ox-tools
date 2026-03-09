#!/usr/bin/env python3
"""git_pull — Pulls from remote with validation and sandbox check."""

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from git_validator import validate_repo_path, validate_remote_url


def main():
    input_data = json.load(sys.stdin)
    repo_path = input_data.get("repo_path", ".").strip()
    remote = input_data.get("remote", "origin").strip()
    branch = input_data.get("branch", "").strip()
    rebase = input_data.get("rebase", False)

    allowed, canonical, error = validate_repo_path(repo_path)
    if not allowed:
        print(error, file=sys.stderr)
        sys.exit(1)

    def git(*args):
        return subprocess.run(
            ["git", "-C", canonical] + list(args),
            capture_output=True, text=True, timeout=60,
        )

    # Validate remote URL
    remote_url = git("remote", "get-url", remote).stdout.strip()
    if not remote_url:
        print(f"Remote '{remote}' not found", file=sys.stderr)
        sys.exit(1)
    url_ok, url_err = validate_remote_url(remote_url)
    if not url_ok:
        print(url_err, file=sys.stderr)
        sys.exit(1)

    # Pull
    args = ["pull"]
    if rebase:
        args.append("--rebase")
    args.append(remote)
    if branch:
        args.append(branch)

    result = git(*args)
    if result.returncode != 0:
        print(f"Pull failed: {result.stderr.strip()}", file=sys.stderr)
        sys.exit(1)

    # Count files changed
    current_branch = git("branch", "--show-current").stdout.strip()
    diff_stat = git("diff", "--stat", "HEAD@{1}..HEAD")
    files_changed = 0
    if diff_stat.stdout.strip():
        name_only = git("diff", "--name-only", "HEAD@{1}..HEAD")
        files_changed = len([f for f in name_only.stdout.strip().split("\n") if f])

    json.dump({
        "remote": remote,
        "branch": branch or current_branch,
        "files_changed": files_changed,
    }, sys.stdout)


if __name__ == "__main__":
    main()
