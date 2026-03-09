#!/usr/bin/env python3
"""template_render — Render templates with variable substitution."""

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "filesystem" / "_shared"))
from path_validator import validate_read


class _SafeDict(dict):
    """Dict that returns the placeholder for missing keys."""

    def __missing__(self, key):
        return "{" + key + "}"


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    template = input_data.get("template", "")
    variables = input_data.get("variables", {})
    strict = input_data.get("strict", False)

    if not template:
        json.dump({"rendered": "", "variables_used": [], "variables_missing": []}, sys.stdout)
        return

    # Check if template is a file path
    template_text = template
    expanded = os.path.expanduser(template)
    if os.path.isfile(expanded) and "\n" not in template:
        ok, canonical, err = validate_read(expanded)
        if not ok:
            json.dump({"error": f"Template file: {err}"}, sys.stdout)
            sys.exit(1)
        with open(canonical) as f:
            template_text = f.read()

    # Find all placeholders
    placeholders = set(re.findall(r"\{(\w+)\}", template_text))

    # Determine used and missing
    variables_used = sorted(p for p in placeholders if p in variables)
    variables_missing = sorted(p for p in placeholders if p not in variables)

    # Render
    if strict and variables_missing:
        json.dump({
            "error": f"Missing variables: {', '.join(variables_missing)}",
            "variables_missing": variables_missing,
        }, sys.stdout)
        sys.exit(1)

    # Convert all variable values to strings
    str_vars = {k: str(v) for k, v in variables.items()}

    if strict:
        rendered = template_text.format(**str_vars)
    else:
        rendered = template_text.format_map(_SafeDict(str_vars))

    json.dump({
        "rendered": rendered,
        "variables_used": variables_used,
        "variables_missing": variables_missing,
    }, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
