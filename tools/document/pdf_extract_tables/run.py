#!/usr/bin/env python3
"""pdf_extract_tables — Extract tables from PDF files."""

import csv
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from pdf_helper import validate_pdf_path, parse_page_range


def clean_table(table):
    """Replace None values with empty strings and filter empty tables."""
    cleaned = []
    for row in table:
        cleaned.append([cell if cell is not None else "" for cell in row])
    # Filter tables that are all empty
    if all(all(cell == "" for cell in row) for row in cleaned):
        return None
    return cleaned


def table_to_dicts(table):
    """Convert table to list of dicts using first row as header."""
    if len(table) < 2:
        return []
    header = table[0]
    return [dict(zip(header, row)) for row in table[1:]]


def table_to_csv(table):
    """Convert table to CSV string."""
    output = io.StringIO()
    writer = csv.writer(output)
    for row in table:
        writer.writerow(row)
    return output.getvalue()


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    path = input_data.get("path", "").strip()
    pages_str = input_data.get("pages", "all")
    fmt = input_data.get("format", "rows")

    if not path:
        json.dump({"error": "No path provided"}, sys.stdout)
        sys.exit(1)

    if fmt not in ("rows", "dicts", "csv"):
        json.dump({"error": f"Invalid format: {fmt}. Use: rows, dicts, csv"}, sys.stdout)
        sys.exit(1)

    allowed, canonical, error = validate_pdf_path(path)
    if not allowed:
        json.dump({"error": error}, sys.stdout)
        sys.exit(1)

    try:
        import pdfplumber

        with pdfplumber.open(canonical) as pdf:
            total_pages = len(pdf.pages)
            page_indices = parse_page_range(pages_str, total_pages)

            all_tables = []

            for idx in page_indices:
                page = pdf.pages[idx]
                tables = page.extract_tables()

                for table_idx, table in enumerate(tables):
                    cleaned = clean_table(table)
                    if cleaned is None:
                        continue

                    if fmt == "dicts":
                        data = table_to_dicts(cleaned)
                        header = cleaned[0] if cleaned else []
                    elif fmt == "csv":
                        data = table_to_csv(cleaned)
                        header = cleaned[0] if cleaned else []
                    else:  # rows
                        data = cleaned
                        header = cleaned[0] if cleaned else []

                    all_tables.append({
                        "page": idx + 1,
                        "table_index": table_idx,
                        "rows": len(cleaned),
                        "columns": len(cleaned[0]) if cleaned else 0,
                        "header": header,
                        "data": data,
                    })

            json.dump({
                "path": canonical,
                "table_count": len(all_tables),
                "tables": all_tables,
            }, sys.stdout, ensure_ascii=False)

    except Exception as e:
        json.dump({"error": f"PDF processing failed: {e}"}, sys.stdout)
        sys.exit(1)


if __name__ == "__main__":
    main()
