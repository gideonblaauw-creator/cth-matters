#!/usr/bin/env python3
"""Build PROPUESTA.docx from CTH letterhead template and PROPUESTA.pdf via headless Chrome."""
from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from docx import Document
from docx.enum.text import WD_BREAK
from docx.shared import Pt

ROOT = Path(__file__).resolve().parent
TEMPLATE = ROOT / "assets" / "CTH_Letterhead_Official_template.docx"
SRC_MD = ROOT / "PROPUESTA.md"
OUT_DOCX = ROOT / "PROPUESTA.docx"
OUT_PDF = ROOT / "PROPUESTA.pdf"
HEADER_REF = Path(
    "/home/ubuntu/.cursor/projects/agent-repos-cth-matters/uploads/CTH_header_7109.png"
)
FOOTER_REF = Path(
    "/home/ubuntu/.cursor/projects/agent-repos-cth-matters/uploads/CTH_footer_9ffe.png"
)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_letterhead_images(docx_path: Path) -> None:
    import zipfile

    with zipfile.ZipFile(docx_path) as zf:
        media = {
            info.filename.split("/")[-1]: zf.read(info.filename)
            for info in zf.infolist()
            if info.filename.startswith("word/media/")
        }
    assert len(media) >= 2, "expected header/footer images in docx"
    header_hash = sha256_bytes(HEADER_REF.read_bytes())
    footer_hash = sha256_bytes(FOOTER_REF.read_bytes())
    hashes = {sha256_bytes(b) for b in media.values()}
    if header_hash not in hashes or footer_hash not in hashes:
        raise SystemExit(
            "BLOCKED: docx media hashes do not match uploaded CTH header/footer PNGs"
        )


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def add_markdown_body(doc: Document, text: str) -> None:
    # Clear default empty paragraph(s) in template body (keep sectPr)
    for par in list(doc.paragraphs):
        p_el = par._element
        p_el.getparent().remove(p_el)

    in_code = False
    for raw in text.splitlines():
        line = raw.rstrip()
        if line.startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            p = doc.add_paragraph(line)
            p.style = "No Spacing"
            for run in p.runs:
                run.font.name = "Courier New"
                run.font.size = Pt(9)
            continue
        if not line.strip():
            continue
        if line.startswith("# "):
            doc.add_heading(line[2:].strip(), level=1)
        elif line.startswith("## "):
            doc.add_heading(line[3:].strip(), level=2)
        elif line.startswith("### "):
            doc.add_heading(line[4:].strip(), level=3)
        elif line.startswith("#### "):
            doc.add_heading(line[5:].strip(), level=4)
        elif line.startswith("|") and "|" in line[1:]:
            # tables: render as monospace paragraph (simplified)
            p = doc.add_paragraph(line)
            for run in p.runs:
                run.font.size = Pt(9)
        elif line.startswith("- "):
            doc.add_paragraph("• " + line[2:].strip())
        else:
            clean = re.sub(r"\*\*([^*]+)\*\*", r"\1", line)
            clean = re.sub(r"\*([^*]+)\*", r"\1", clean)
            doc.add_paragraph(clean)

    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def markdown_to_simple_html(md: str) -> str:
    """Minimal HTML for print; header/footer via Chrome margins + fixed images."""
    lines = []
    in_code = False
    for raw in md.splitlines():
        line = raw.rstrip()
        if line.startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            lines.append(f"<pre>{line}</pre>")
            continue
        if not line.strip():
            lines.append("<br/>")
            continue
        esc = (
            line.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )
        if line.startswith("# "):
            lines.append(f"<h1>{esc[2:]}</h1>")
        elif line.startswith("## "):
            lines.append(f"<h2>{esc[3:]}</h2>")
        elif line.startswith("### "):
            lines.append(f"<h3>{esc[4:]}</h3>")
        elif line.startswith("#### "):
            lines.append(f"<h4>{esc[5:]}</h4>")
        elif line.startswith("- "):
            lines.append(f"<li>{esc[2:]}</li>")
        else:
            lines.append(f"<p>{esc}</p>")

    header_uri = HEADER_REF.resolve().as_uri()
    footer_uri = FOOTER_REF.resolve().as_uri()
    body = "\n".join(lines)
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8"/>
<style>
@page {{ margin: 28mm 18mm 22mm 18mm; }}
body {{ font-family: Calibri, Arial, sans-serif; font-size: 11pt; line-height: 1.35; color: #222; }}
h1 {{ font-size: 16pt; margin-top: 12pt; }}
h2 {{ font-size: 13pt; margin-top: 10pt; }}
h3 {{ font-size: 12pt; }}
pre {{ font-size: 9pt; white-space: pre-wrap; }}
.fixed-header, .fixed-footer {{ position: fixed; left: 0; right: 0; text-align: center; z-index: -1; }}
.fixed-header {{ top: 0; }}
.fixed-footer {{ bottom: 0; }}
.fixed-header img {{ max-width: 100%; height: auto; }}
.fixed-footer img {{ max-width: 80%; height: auto; }}
.content {{ padding-top: 8mm; padding-bottom: 12mm; }}
</style>
</head>
<body>
<div class="fixed-header"><img src="{header_uri}" alt="CTH header"/></div>
<div class="fixed-footer"><img src="{footer_uri}" alt="CTH footer"/></div>
<div class="content">{body}</div>
</body>
</html>"""


def build_pdf(md_text: str) -> None:
    html = markdown_to_simple_html(md_text)
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tmp:
        tmp.write(html)
        html_path = Path(tmp.name)
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        raise SystemExit("BLOCKED: no Chrome for PDF export")
    cmd = [
        chrome,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        f"--print-to-pdf={OUT_PDF}",
        html_path.as_uri(),
    ]
    subprocess.run(cmd, check=True, capture_output=True, timeout=90)


def main() -> None:
    md_text = SRC_MD.read_text(encoding="utf-8")
    # Skip YAML front matter
    if md_text.startswith("---"):
        parts = md_text.split("---", 2)
        if len(parts) >= 3:
            md_text = parts[2].lstrip("\n")

    shutil.copy2(TEMPLATE, OUT_DOCX)
    doc = Document(OUT_DOCX)
    add_markdown_body(doc, md_text)
    doc.save(OUT_DOCX)
    verify_letterhead_images(OUT_DOCX)
    build_pdf(md_text)
    print("DOCX", OUT_DOCX, sha256(OUT_DOCX))
    print("PDF", OUT_PDF, sha256(OUT_PDF))


if __name__ == "__main__":
    main()