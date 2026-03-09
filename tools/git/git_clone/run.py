#!/usr/bin/env python3
"""git_clone — Clones a repo with remote URL and clone target validation."""

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from git_validator import validate_clone_target, validate_remote_url


def main():
    input_data = json.load(sys.stdin)
    url = input_data.get("url", "").strip()
    target = input_data.get("target", "").strip()
    branch = input_data.get("branch", "")
    depth = input_data.get("depth", 0)

    if not url:
        json.dump({"error": "No URL provided"}, sys.stdout)
        sys.exit(1)

    if not target:
        json.dump({"error": "No target directory provided"}, sys.stdout)
        sys.exit(1)

    # Validate remote URL
    url_ok, url_err = validate_remote_url(url)
    if not url_ok:
        print(url_err, file=sys.stderr)
        sys.exit(1)

    # Validate clone target
    target_ok, canonical_target, target_err = validate_clone_target(target)
    if not target_ok:
        print(target_err, file=sys.stderr)
        sys.exit(1)

    # Build clone command
    args = ["git", "clone"]
    if branch:
        args.extend(["-b", branch])
    if depth and depth > 0:
        args.extend(["--depth", str(depth)])
    args.extend([url, canonical_target])

    result = subprocess.run(args, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        print(f"Clone failed: {result.stderr.strip()}", file=sys.stderr)
        sys.exit(1)

    # Get info from cloned repo
    def git(*cmd_args):
        return subprocess.run(
            ["git", "-C", canonical_target] + list(cmd_args),
            capture_output=True, text=True, timeout=10,
        )

    cloned_branch = git("branch", "--show-current").stdout.strip()
    commit = git("rev-parse", "HEAD").stdout.strip()

    json.dump({
        "path": canonical_target,
        "branch": cloned_branch,
        "commit": commit,
    }, sys.stdout)


if __name__ == "__main__":
    main()
