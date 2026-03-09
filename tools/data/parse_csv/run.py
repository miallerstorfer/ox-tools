#!/usr/bin/env python3
"""parse_csv — Parse CSV/TSV files or strings with auto-detection."""

import csv
import io
import json
import os
import sys
from pathlib import Path


def _try_file_read(source: str, encoding: str):
    """Try reading source as a file. Returns (content, canonical, detected_encoding) or Nones."""
    # If source contains newlines, it's inline CSV
    if "\n" in source or "\r" in source:
        return None, None, None

    expanded = os.path.expanduser(source)
    if not os.path.isfile(expanded):
        return None, None, None

    sys.path.insert(0, str(Path(__file__).parent.parent.parent / "filesystem" / "_shared"))
    from path_validator import validate_read
    allowed, canonical, error = validate_read(expanded)
    if not allowed:
        return "ERROR:" + error, None, None

    # Try encodings
    encodings = [encoding] if encoding else ["utf-8", "latin-1", "cp1252"]
    for enc in encodings:
        try:
            with open(canonical, "r", encoding=enc) as f:
                content = f.read()
            return content, canonical, enc
        except (UnicodeDecodeError, LookupError):
            continue

    return "ERROR:Could not decode file with any supported encoding", None, None


def _detect_delimiter(sample: str) -> str:
    """Auto-detect CSV delimiter."""
    try:
        dialect = csv.Sniffer().sniff(sample[:5000], delimiters=",;\t|")
        return dialect.delimiter
    except csv.Error:
        # Fallback: count common delimiters in first line
        first_line = sample.split("\n")[0]
        counts = {d: first_line.count(d) for d in [",", ";", "\t", "|"]}
        best = max(counts, key=counts.get)
        return best if counts[best] > 0 else ","


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    source = input_data.get("source", "").strip()
    delimiter = input_data.get("delimiter", "")
    has_header = input_data.get("has_header", True)
    encoding = input_data.get("encoding", "")
    max_rows = input_data.get("max_rows", 1000)

    if not source:
        json.dump({"error": "No source provided"}, sys.stdout)
        sys.exit(1)

    # Handle tab escape
    if delimiter == "\\t":
        delimiter = "\t"

    # Try as file
    file_content, canonical, detected_enc = _try_file_read(source, encoding)

    if file_content and isinstance(file_content, str) and file_content.startswith("ERROR:"):
        json.dump({"error": file_content[6:]}, sys.stdout)
        sys.exit(1)

    if file_content is not None:
        source_type = "file"
        raw = file_content
        encoding_used = detected_enc
    else:
        source_type = "string"
        raw = source
        encoding_used = "utf-8"

    if not raw.strip():
        json.dump({"error": "Empty CSV data"}, sys.stdout)
        sys.exit(1)

    # Auto-detect delimiter
    if not delimiter:
        delimiter = _detect_delimiter(raw)

    # Parse CSV
    reader = csv.reader(io.StringIO(raw), delimiter=delimiter)
    all_rows = []
    for row in reader:
        # Skip empty rows
        if not row or all(cell.strip() == "" for cell in row):
            continue
        all_rows.append(row)

    if not all_rows:
        json.dump({"error": "No data rows found"}, sys.stdout)
        sys.exit(1)

    # Header handling
    if has_header:
        columns = [col.strip() for col in all_rows[0]]
        data_rows = all_rows[1:]
    else:
        num_cols = len(all_rows[0])
        columns = [f"col_{i}" for i in range(num_cols)]
        data_rows = all_rows

    # Limit rows
    if max_rows > 0:
        data_rows = data_rows[:max_rows]

    # Convert to dicts
    rows = []
    for row in data_rows:
        row_dict = {}
        for i, col in enumerate(columns):
            row_dict[col] = row[i].strip() if i < len(row) else ""
        rows.append(row_dict)

    json.dump({
        "columns": columns,
        "rows": rows,
        "row_count": len(rows),
        "column_count": len(columns),
        "delimiter_detected": delimiter,
        "encoding_detected": encoding_used,
        "source_type": source_type,
    }, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
