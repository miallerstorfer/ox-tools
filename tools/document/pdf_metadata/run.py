#!/usr/bin/env python3
"""pdf_metadata — Extract metadata from PDF files."""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from pdf_helper import validate_pdf_path


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    path = input_data.get("path", "").strip()
    if not path:
        json.dump({"error": "No path provided"}, sys.stdout)
        sys.exit(1)

    allowed, canonical, error = validate_pdf_path(path)
    if not allowed:
        json.dump({"error": error}, sys.stdout)
        sys.exit(1)

    try:
        import pdfplumber

        file_size = os.path.getsize(canonical)

        with pdfplumber.open(canonical) as pdf:
            meta = pdf.metadata or {}
            page_count = len(pdf.pages)

            # Check if any page has extractable text
            has_text = False
            for page in pdf.pages:
                text = page.extract_text() or ""
                if text.strip():
                    has_text = True
                    break

            # Check encryption
            is_encrypted = False
            try:
                # pdfplumber wraps pdfminer — if we got here, it's readable
                # but we can check the pdf object
                is_encrypted = getattr(pdf, 'is_encrypted', False)
            except Exception:
                pass

            json.dump({
                "path": canonical,
                "page_count": page_count,
                "title": meta.get("Title", ""),
                "author": meta.get("Author", ""),
                "creator": meta.get("Creator", ""),
                "producer": meta.get("Producer", ""),
                "creation_date": meta.get("CreationDate", ""),
                "modification_date": meta.get("ModDate", ""),
                "file_size_bytes": file_size,
                "has_text": has_text,
                "is_encrypted": is_encrypted,
            }, sys.stdout, ensure_ascii=False)

    except Exception as e:
        json.dump({"error": f"PDF processing failed: {e}"}, sys.stdout)
        sys.exit(1)


if __name__ == "__main__":
    main()
