#!/usr/bin/env python3
"""Generate a test PDF with text and a table for testing PDF tools.

Uses pypdfium2 (installed with pdfplumber) is not suitable for creation,
so we build a minimal valid PDF manually.
"""

import struct
from pathlib import Path


def create_test_pdf(output_path: str):
    """Create a minimal 2-page PDF with text and a simple table."""

    # We'll build the PDF manually using raw PDF syntax.
    # Page 1: Title + paragraph
    # Page 2: A simple text-based table

    objects = []
    obj_offsets = []

    def add_obj(content: str) -> int:
        idx = len(objects) + 1
        objects.append(f"{idx} 0 obj\n{content}\nendobj\n")
        return idx

    # 1: Catalog
    catalog_id = add_obj("<< /Type /Catalog /Pages 2 0 R /Info 7 0 R >>")

    # 2: Pages
    pages_id = add_obj("<< /Type /Pages /Kids [3 0 R 5 0 R] /Count 2 >>")

    # Page 1 content stream
    page1_text = (
        "BT\n"
        "/F1 20 Tf\n"
        "50 750 Td\n"
        "(Test Document) Tj\n"
        "/F1 12 Tf\n"
        "0 -30 Td\n"
        "(This is a sample PDF for testing the ox-tools PDF extraction.) Tj\n"
        "0 -20 Td\n"
        "(It contains text on page one and a table on page two.) Tj\n"
        "0 -20 Td\n"
        "(Finance keyword: ETF portfolio review Q1 2026.) Tj\n"
        "ET\n"
    )
    page1_stream_id = add_obj(
        f"<< /Length {len(page1_text)} >>\nstream\n{page1_text}endstream"
    )

    # 3: Page 1
    page1_id = add_obj(
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        f"/Contents {page1_stream_id} 0 R /Resources << /Font << /F1 6 0 R >> >> >>"
    )

    # Page 2 content stream — a text table
    # Draw lines for a table and fill cells with text
    table_text = (
        # Table grid lines
        "0.5 w\n"
        # Horizontal lines
        "50 700 m 400 700 l S\n"   # top
        "50 680 m 400 680 l S\n"   # after header
        "50 660 m 400 660 l S\n"   # row 1
        "50 640 m 400 640 l S\n"   # row 2
        "50 620 m 400 620 l S\n"   # bottom
        # Vertical lines
        "50 700 m 50 620 l S\n"    # left
        "170 700 m 170 620 l S\n"  # col 1
        "280 700 m 280 620 l S\n"  # col 2
        "400 700 m 400 620 l S\n"  # right
        # Header text — use Tm (text matrix) for absolute positioning
        "BT /F1 10 Tf\n"
        "1 0 0 1 55 685 Tm (Name) Tj\n"
        "1 0 0 1 175 685 Tm (Value) Tj\n"
        "1 0 0 1 285 685 Tm (Category) Tj\n"
        # Row 1
        "1 0 0 1 55 665 Tm (MSCI World) Tj\n"
        "1 0 0 1 175 665 Tm (45000) Tj\n"
        "1 0 0 1 285 665 Tm (ETF) Tj\n"
        # Row 2
        "1 0 0 1 55 645 Tm (S&P 500) Tj\n"
        "1 0 0 1 175 645 Tm (32000) Tj\n"
        "1 0 0 1 285 645 Tm (ETF) Tj\n"
        # Row 3
        "1 0 0 1 55 625 Tm (Bond Fund) Tj\n"
        "1 0 0 1 175 625 Tm (18000) Tj\n"
        "1 0 0 1 285 625 Tm (Fixed Income) Tj\n"
        "ET\n"
    )
    page2_stream_id = add_obj(
        f"<< /Length {len(table_text)} >>\nstream\n{table_text}endstream"
    )

    # 5: Page 2
    page2_id = add_obj(
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        f"/Contents {page2_stream_id} 0 R /Resources << /Font << /F1 6 0 R >> >> >>"
    )

    # 6: Font
    font_id = add_obj(
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
    )

    # 7: Info dict (metadata)
    info_id = add_obj(
        "<< /Title (Test PDF) /Author (ox-tools) /Creator (generate_test_pdf.py) "
        "/Producer (ox-tools test suite) /CreationDate (D:20260101120000+00'00') >>"
    )

    # Build the PDF
    pdf = b"%PDF-1.4\n"

    for obj_str in objects:
        obj_offsets.append(len(pdf))
        pdf += obj_str.encode("latin-1")

    # Cross-reference table
    xref_offset = len(pdf)
    pdf += b"xref\n"
    pdf += f"0 {len(objects) + 1}\n".encode()
    pdf += b"0000000000 65535 f \n"
    for offset in obj_offsets:
        pdf += f"{offset:010d} 00000 n \n".encode()

    # Trailer
    pdf += b"trailer\n"
    pdf += f"<< /Size {len(objects) + 1} /Root {catalog_id} 0 R /Info {info_id} 0 R >>\n".encode()
    pdf += b"startxref\n"
    pdf += f"{xref_offset}\n".encode()
    pdf += b"%%EOF\n"

    Path(output_path).write_bytes(pdf)
    print(f"Created test PDF: {output_path} ({len(pdf)} bytes)")


if __name__ == "__main__":
    output = str(Path(__file__).parent / "test_data" / "sample.pdf")
    create_test_pdf(output)
