#!/usr/bin/env python3
"""Docling extraction step for smoke test."""

import json
import os
from pathlib import Path

from docling.document_converter import DocumentConverter


def main() -> None:
    root = Path(os.environ["SMOKE_ROOT"])
    inp = root / "fixtures" / "ba02-synthetic-2page.ocr.pdf"
    out = root / "fixtures" / "docling-out"
    out.mkdir(parents=True, exist_ok=True)
    conv = DocumentConverter()
    result = conv.convert(str(inp))
    md_path = out / "document.md"
    md_path.write_text(result.document.export_to_markdown(), encoding="utf-8")
    json_path = out / "document.json"
    json_path.write_text(
        json.dumps(result.document.export_to_dict(), indent=2),
        encoding="utf-8",
    )
    print(md_path)


if __name__ == "__main__":
    main()