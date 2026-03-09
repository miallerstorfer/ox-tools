#!/usr/bin/env python3
"""search_files — Searches files with ripgrep, with path sandbox validation."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from path_validator import validate_path


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    pattern = input_data.get("pattern", "")
    search_path = input_data.get("path", ".").strip()
    glob_filter = input_data.get("glob", "")
    context = input_data.get("context_lines", 0)
    max_results = input_data.get("max_results", 50)
    case_sensitive = input_data.get("case_sensitive", True)

    if not pattern:
        json.dump({"error": "No search pattern provided"}, sys.stdout)
        sys.exit(1)

    # Validate path
    allowed, canonical, error = validate_path(search_path)
    if not allowed:
        print(error, file=sys.stderr)
        sys.exit(1)

    # Check ripgrep is available
    rg_path = shutil.which("rg")
    if not rg_path:
        json.dump({"error": "ripgrep (rg) not installed"}, sys.stdout)
        sys.exit(1)

    # Build rg command
    args = [rg_path, "--json", "-C", str(context), "-m", str(max_results)]
    if not case_sensitive:
        args.append("-i")
    if glob_filter:
        args.extend(["--glob", glob_filter])
    args.extend(["--", pattern, canonical])

    # Run ripgrep
    try:
        result = subprocess.run(
            args, capture_output=True, text=True, timeout=55,
        )
    except subprocess.TimeoutExpired:
        json.dump({"matches": [], "total_matches": 0, "error": "Search timed out"}, sys.stdout)
        sys.exit(0)

    # Parse JSON output
    matches = []
    if result.stdout:
        for line in result.stdout.strip().split("\n"):
            if not line:
                continue
            try:
                entry = json.loads(line)
                if entry.get("type") == "match":
                    data = entry["data"]
                    matches.append({
                        "file": data["path"]["text"],
                        "line_number": data["line_number"],
                        "content": data["lines"]["text"],
                        "submatches": [
                            {"start": sm["start"], "end": sm["end"], "text": sm["match"]["text"]}
                            for sm in data.get("submatches", [])
                        ],
                    })
            except (json.JSONDecodeError, KeyError):
                continue

    matches = matches[:max_results]

    json.dump({
        "matches": matches,
        "total_matches": len(matches),
    }, sys.stdout)


if __name__ == "__main__":
    main()
