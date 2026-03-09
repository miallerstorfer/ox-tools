"""
Shared helper for PDF tools.

Handles: config loading, path validation, page range parsing.
"""

import os
import sys
from pathlib import Path
from typing import List, Tuple

# Import filesystem path validator
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "filesystem" / "_shared"))
from path_validator import validate_read


def validate_pdf_path(path: str) -> Tuple[bool, str, str]:
    """Validate PDF path against filesystem allowlist."""
    allowed, canonical, error = validate_read(path)
    if not allowed:
        return False, canonical, error

    if not canonical.lower().endswith('.pdf'):
        return False, canonical, f"Not a PDF file: {canonical}"

    if not os.path.exists(canonical):
        return False, canonical, f"File not found: {path}"

    return True, canonical, ""


def parse_page_range(pages_str: str, total_pages: int) -> List[int]:
    """Parse page range string to list of page numbers (0-based).

    Formats:
    - "all" → [0, 1, 2, ..., N-1]
    - "3" → [2]  (1-based input → 0-based output)
    - "1-5" → [0, 1, 2, 3, 4]
    - "1,3,7" → [0, 2, 6]
    """
    pages_str = pages_str.strip().lower()

    if pages_str == "all" or pages_str == "":
        return list(range(total_pages))

    pages = []

    for part in pages_str.split(","):
        part = part.strip()
        if "-" in part:
            start, end = part.split("-", 1)
            start = max(1, int(start.strip()))
            end = min(total_pages, int(end.strip()))
            pages.extend(range(start - 1, end))
        else:
            page = int(part) - 1  # 1-based → 0-based
            if 0 <= page < total_pages:
                pages.append(page)

    return sorted(set(pages))
