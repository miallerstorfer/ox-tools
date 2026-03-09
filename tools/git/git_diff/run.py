#!/usr/bin/env python3
"""git_diff — Shows diffs with path sandbox validation and line limit."""

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from git_validator import validate_repo_path, MAX_DIFF_LINES


def main():
    input_data = json.load(sys.stdin)
    repo_path = input_data.get("repo_path", ".").strip()
    staged = input_data.get("staged", False)
    commit = input_data.get("commit", "")
    stat = input_data.get("stat", False)
    file_path = input_data.get("path", "")

    allowed, canonical, error = validate_repo_path(repo_path)
    if not allowed:
        print(error, file=sys.stderr)
        sys.exit(1)

    # Build diff command
    args = ["git", "-C", canonical, "diff"]
    if staged:
        args.append("--cached")
    if commit:
        args.append(commit)
    if stat:
        args.append("--stat")
    if file_path:
        args.extend(["--", file_path])

    result = subprocess.run(args, capture_output=True, text=True, timeout=25)
    diff_output = result.stdout

    # Count files changed
    name_args = ["git", "-C", canonical, "diff", "--name-only"]
    if staged:
        name_args.append("--cached")
    if commit:
        name_args.append(commit)
    if file_path:
        name_args.extend(["--", file_path])
    name_result = subprocess.run(name_args, capture_output=True, text=True, timeout=10)
    files_changed = len([f for f in name_result.stdout.strip().split("\n") if f])

    # Truncate if too long
    truncated = False
    lines = diff_output.split("\n")
    if len(lines) > MAX_DIFF_LINES:
        lines = lines[:MAX_DIFF_LINES]
        lines.append(f"\n... truncated ({len(lines)} of {len(diff_output.split(chr(10)))} lines, max {MAX_DIFF_LINES})")
        diff_output = "\n".join(lines)
        truncated = True

    result = {
        "diff": diff_output,
        "files_changed": files_changed,
    }
    if truncated:
        result["truncated"] = True

    json.dump(result, sys.stdout)


if __name__ == "__main__":
    main()
