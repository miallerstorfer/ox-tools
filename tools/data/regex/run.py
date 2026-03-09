#!/usr/bin/env python3
"""regex — Regular expression operations: match, replace, extract."""

import json
import re
import signal
import sys

MAX_PATTERN_LENGTH = 500
REGEX_TIMEOUT = 5  # seconds


def _parse_flags(flags_str: str) -> int:
    flags = 0
    for ch in flags_str.lower():
        if ch == "i":
            flags |= re.IGNORECASE
        elif ch == "m":
            flags |= re.MULTILINE
        elif ch == "s":
            flags |= re.DOTALL
    return flags


def _timeout_handler(signum, frame):
    raise TimeoutError("Regex execution timed out")


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    operation = input_data.get("operation", "").strip()
    text = input_data.get("text", "")
    pattern = input_data.get("pattern", "")
    replacement = input_data.get("replacement", "")
    flags_str = input_data.get("flags", "")

    if not operation:
        json.dump({"error": "No operation specified"}, sys.stdout)
        sys.exit(1)

    if operation not in ("match", "replace", "extract"):
        json.dump({"error": f"Unknown operation: {operation}"}, sys.stdout)
        sys.exit(1)

    if not pattern:
        json.dump({"error": "No pattern provided"}, sys.stdout)
        sys.exit(1)

    if len(pattern) > MAX_PATTERN_LENGTH:
        json.dump({"error": f"Pattern too long: {len(pattern)} chars (max {MAX_PATTERN_LENGTH})"}, sys.stdout)
        sys.exit(1)

    flags = _parse_flags(flags_str)

    # Compile with timeout protection
    try:
        compiled = re.compile(pattern, flags)
    except re.error as e:
        json.dump({"error": f"Invalid regex: {e}"}, sys.stdout)
        sys.exit(1)

    # Set alarm for regex execution timeout (Unix only)
    old_handler = None
    try:
        old_handler = signal.signal(signal.SIGALRM, _timeout_handler)
        signal.alarm(REGEX_TIMEOUT)
    except (AttributeError, ValueError):
        pass  # Windows or non-main thread

    try:
        if operation == "match":
            matches = compiled.findall(text)
            # If pattern has groups, findall returns tuples
            if matches and isinstance(matches[0], tuple):
                matches = [list(m) for m in matches]
            result = {
                "operation": "match",
                "matches": matches,
                "count": len(matches),
            }

        elif operation == "replace":
            replaced, count = compiled.subn(replacement, text)
            result = {
                "operation": "replace",
                "result": replaced,
                "replacements": count,
            }

        elif operation == "extract":
            extractions = []
            for m in compiled.finditer(text):
                gd = m.groupdict()
                if gd:
                    extractions.append(gd)
                else:
                    extractions.append({"match": m.group()})
            result = {
                "operation": "extract",
                "matches": extractions,
                "count": len(extractions),
            }

    except TimeoutError:
        json.dump({"error": "Regex execution timed out (possible catastrophic backtracking)"}, sys.stdout)
        sys.exit(1)
    finally:
        # Reset alarm
        try:
            signal.alarm(0)
            if old_handler is not None:
                signal.signal(signal.SIGALRM, old_handler)
        except (AttributeError, ValueError):
            pass

    json.dump(result, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
