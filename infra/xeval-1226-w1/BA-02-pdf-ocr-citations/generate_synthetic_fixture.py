#!/usr/bin/env python3
"""Build a 2-page synthetic PDF: page1 text+table, page2 rasterized scan."""

from __future__ import annotations

import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet


def build_text_page_pdf(path: Path) -> None:
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(str(path), pagesize=letter)
    story = [
        Paragraph("BA-02 Synthetic Fixture — Text Page", styles["Title"]),
        Spacer(1, 12),
        Paragraph("Contract reference: CTH-XEVAL-1226-BA02", styles["Normal"]),
        Spacer(1, 18),
        Paragraph("Table 1 — Milestone summary", styles["Heading2"]),
        Spacer(1, 6),
    ]
    data = [
        ["Milestone", "Owner", "Due"],
        ["Discovery", "Legal", "2026-01-15"],
        ["OCR smoke", "Platform", "2026-01-20"],
    ]
    table = Table(data, hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 12))
    story.append(
        Paragraph(
            "All figures in this row must match the embedded table exactly.",
            styles["Normal"],
        )
    )
    doc.build(story)


def rasterize_page_to_image(pdf_path: Path, png_path: Path) -> None:
    import fitz  # pymupdf

    doc = fitz.open(pdf_path)
    page = doc[0]
    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
    pix.save(str(png_path))
    doc.close()


def build_scan_page_pdf(png_path: Path, out_pdf: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont

    img = Image.open(png_path).convert("RGB")
    w, h = letter[0], letter[1]
    canvas = Image.new("RGB", (int(w), int(h)), "white")
    # Slight noise background
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
        font_lg = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
    except OSError:
        font = ImageFont.load_default()
        font_lg = font

    y = 72
    draw.text((72, y), "Scanned annex (OCR page)", fill="black", font=font_lg)
    y += 36
    draw.text((72, y), "Party: Example Corp", fill="black", font=font)
    y += 28
    draw.text(
        (72, y),
        "Clause 4.2: Payment net thirty (30) days.",
        fill="black",
        font=font,
    )
    y += 28
    draw.text((72, y), "Signature: ____________________", fill="black", font=font)

    scan_path = png_path.with_name("scan_page.png")
    canvas.save(scan_path, format="PNG")

    import fitz

    doc = fitz.open()
    page = doc.new_page(width=w, height=h)
    rect = fitz.Rect(0, 0, w, h)
    page.insert_image(rect, filename=str(scan_path))
    doc.save(str(out_pdf))
    doc.close()


def merge_pdfs(parts: list[Path], out: Path) -> None:
    import fitz

    merged = fitz.open()
    for part in parts:
        src = fitz.open(part)
        merged.insert_pdf(src)
        src.close()
    merged.save(str(out))
    merged.close()


def main() -> int:
    out_dir = Path(__file__).resolve().parent / "fixtures"
    out_dir.mkdir(parents=True, exist_ok=True)
    text_pdf = out_dir / "page1_text.pdf"
    scan_pdf = out_dir / "page2_scan.pdf"
    fixture = out_dir / "ba02-synthetic-2page.pdf"

    build_text_page_pdf(text_pdf)
    thumb = out_dir / "page1_thumb.png"
    rasterize_page_to_image(text_pdf, thumb)
    build_scan_page_pdf(thumb, scan_pdf)
    merge_pdfs([text_pdf, scan_pdf], fixture)
    print(f"Wrote {fixture}")
    return 0


if __name__ == "__main__":
    sys.exit(main())