#!/usr/bin/env python3
"""parse_json — Parse JSON files or strings with optional extraction."""

import json
import os
import re
import sys
from pathlib import Path


def _try_file_read(source: str):
    """Try to read source as a file path. Returns (content, canonical) or (None, None)."""
    # If it looks like JSON (starts with { or [ or "), don't try as file
    stripped = source.strip()
    if stripped and stripped[0] in '{["0123456789tfn-':
        return None, None

    expanded = os.path.expanduser(source)
    if os.path.isfile(expanded):
        # Validate against filesystem allowlist
        sys.path.insert(0, str(Path(__file__).parent.parent.parent / "filesystem" / "_shared"))
        from path_validator import validate_read
        allowed, canonical, error = validate_read(expanded)
        if not allowed:
            return "ERROR:" + error, None
        with open(canonical, "r", encoding="utf-8") as f:
            return f.read(), canonical
    return None, None


def _extract_path(data, path: str):
    """Extract a value using dot-notation path with array index support."""
    parts = re.split(r'\.|\[', path)
    current = data
    for part in parts:
        part = part.rstrip(']')
        if not part:
            continue
        if isinstance(current, dict):
            if part not in current:
                raise KeyError(f"Key not found: '{part}'")
            current = current[part]
        elif isinstance(current, list):
            try:
                idx = int(part)
                current = current[idx]
            except (ValueError, IndexError) as e:
                raise KeyError(f"Invalid array index: '{part}'") from e
        else:
            raise KeyError(f"Cannot navigate into {type(current).__name__} with '{part}'")
    return current


def _build_schema(data):
    """Build a schema description of the data."""
    if isinstance(data, dict):
        schema = {}
        for key, value in data.items():
            if isinstance(value, list):
                schema[key] = f"array[{len(value)}]"
            elif isinstance(value, dict):
                schema[key] = f"object({len(value)} keys)"
            else:
                schema[key] = type(value).__name__
        return schema
    elif isinstance(data, list):
        return {"_type": "array", "_length": len(data)}
    else:
        return {"_type": type(data).__name__}


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid input JSON: {e}"}, sys.stdout)
        sys.exit(1)

    source = input_data.get("source", "").strip()
    extract = input_data.get("extract", "").strip()
    pretty = input_data.get("pretty", False)

    if not source:
        json.dump({"error": "No source provided"}, sys.stdout)
        sys.exit(1)

    # Try as file first, then as JSON string
    file_content, canonical = _try_file_read(source)

    if file_content and file_content.startswith("ERROR:"):
        json.dump({"error": file_content[6:]}, sys.stdout)
        sys.exit(1)

    if file_content is not None:
        source_type = "file"
        raw = file_content
    else:
        source_type = "string"
        raw = source

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    # Extract subset if requested
    if extract:
        try:
            data = _extract_path(data, extract)
        except KeyError as e:
            json.dump({"error": f"Extraction failed: {e}"}, sys.stdout)
            sys.exit(1)

    schema = _build_schema(data)

    result = {
        "data": data,
        "schema": schema,
        "source_type": source_type,
        "size_bytes": len(raw.encode("utf-8")),
    }

    indent = 2 if pretty else None
    json.dump(result, sys.stdout, ensure_ascii=False, indent=indent)


if __name__ == "__main__":
    main()
