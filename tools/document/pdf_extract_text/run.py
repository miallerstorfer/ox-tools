#!/usr/bin/env python3
"""pdf_extract_text — Extract text from PDF files."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from pdf_helper import validate_pdf_path, parse_page_range


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    path = input_data.get("path", "").strip()
    pages_str = input_data.get("pages", "all")
    join = input_data.get("join", True)

    if not path:
        json.dump({"error": "No path provided"}, sys.stdout)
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

            warnings = []
            page_texts = []

            for idx in page_indices:
                page = pdf.pages[idx]
                text = page.extract_text() or ""
                if not text.strip():
                    warnings.append(f"Page {idx + 1}: no extractable text (scanned/image?)")
                page_texts.append({"page": idx + 1, "text": text})

            if join:
                full_text = "\n\n--- Page Break ---\n\n".join(
                    p["text"] for p in page_texts
                )
                word_count = len(full_text.split())
                char_count = len(full_text)

                result = {
                    "path": canonical,
                    "page_count": total_pages,
                    "pages_extracted": len(page_texts),
                    "text": full_text,
                    "word_count": word_count,
                    "char_count": char_count,
                }
            else:
                total_text = " ".join(p["text"] for p in page_texts)
                word_count = len(total_text.split())
                char_count = len(total_text)

                result = {
                    "path": canonical,
                    "page_count": total_pages,
                    "pages_extracted": len(page_texts),
                    "pages": page_texts,
                    "word_count": word_count,
                    "char_count": char_count,
                }

            if warnings:
                result["warnings"] = warnings

            json.dump(result, sys.stdout, ensure_ascii=False)

    except Exception as e:
        json.dump({"error": f"PDF processing failed: {e}"}, sys.stdout)
        sys.exit(1)


if __name__ == "__main__":
    main()
