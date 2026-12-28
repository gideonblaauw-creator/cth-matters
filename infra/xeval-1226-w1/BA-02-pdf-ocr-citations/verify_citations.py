"""Validate LangExtract-style exact-line citations for Dataroom / Legal parsers."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

PARSER_ALLOWED = frozenset({"docling", "ocrmypdf"})
REQUIRED_FIELDS = (
    "doc_id",
    "page",
    "line_start",
    "line_end",
    "verbatim_quote",
    "parser",
)

PAGE_1_LINES = [
    "BA-02 Synthetic Fixture — Text Page",
    "Contract reference: CTH-XEVAL-1226-BA02",
    "",
    "Table 1 — Milestone summary",
    "| Milestone | Owner | Due |",
    "| Discovery | Legal | 2026-01-15 |",
    "| OCR smoke | Platform | 2026-01-20 |",
    "",
    "All figures in this row must match the embedded table exactly.",
]

PAGE_2_LINES = [
    "Scanned annex (OCR page)",
    "Party: Example Corp",
    "Clause 4.2: Payment net thirty (30) days.",
    "Signature: ____________________",
]


def line_indexed_document() -> dict[str, list[str]]:
    """Canonical line-indexed text used by smoke tests and fixture citations."""
    return {
        "1": PAGE_1_LINES,
        "2": PAGE_2_LINES,
    }


def flatten_pages(pages: Mapping[str, Sequence[str]]) -> list[tuple[int, int, str]]:
    """Return (page, line_num, text) for every line (1-based line numbers per page)."""
    out: list[tuple[int, int, str]] = []
    for page_key in sorted(pages.keys(), key=lambda k: int(k)):
        page = int(page_key)
        for i, line in enumerate(pages[page_key], start=1):
            out.append((page, i, line))
    return out


@dataclass(frozen=True)
class CitationError:
    path: str
    message: str


def _normalize_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def verify_citation_shape(citation: Any, path: str = "citation") -> list[CitationError]:
    errors: list[CitationError] = []
    if not isinstance(citation, dict):
        return [CitationError(path, "citation must be a JSON object")]
    for field in REQUIRED_FIELDS:
        if field not in citation:
            errors.append(CitationError(path, f"missing required field: {field}"))
    if errors:
        return errors

    parser = citation["parser"]
    if parser not in PARSER_ALLOWED:
        errors.append(
            CitationError(path, f"parser must be one of {sorted(PARSER_ALLOWED)}")
        )

    for int_field in ("page", "line_start", "line_end"):
        val = citation[int_field]
        if not isinstance(val, int) or isinstance(val, bool):
            errors.append(CitationError(path, f"{int_field} must be a positive integer"))
        elif val < 1:
            errors.append(CitationError(path, f"{int_field} must be >= 1"))

    if isinstance(citation.get("line_start"), int) and isinstance(
        citation.get("line_end"), int
    ):
        if citation["line_start"] > citation["line_end"]:
            errors.append(
                CitationError(path, "line_start must be <= line_end")
            )

    quote = citation.get("verbatim_quote")
    if not isinstance(quote, str) or not quote.strip():
        errors.append(CitationError(path, "verbatim_quote must be a non-empty string"))
    elif quote != quote.strip():
        errors.append(
            CitationError(path, "verbatim_quote must not have leading/trailing whitespace")
        )

    doc_id = citation.get("doc_id")
    if not isinstance(doc_id, str) or not doc_id.strip():
        errors.append(CitationError(path, "doc_id must be a non-empty string"))

    return errors


def extract_verbatim_span(
    pages: Mapping[str, Sequence[str]],
    page: int,
    line_start: int,
    line_end: int,
) -> str:
    key = str(page)
    if key not in pages:
        raise KeyError(f"unknown page {page}")
    lines = list(pages[key])
    if line_start < 1 or line_end > len(lines) or line_start > line_end:
        raise ValueError("line range out of bounds for page")
    return "\n".join(lines[line_start - 1 : line_end])


def verify_citation_against_document(
    citation: Mapping[str, Any],
    pages: Mapping[str, Sequence[str]],
    path: str = "citation",
) -> list[CitationError]:
    errors = verify_citation_shape(citation, path)
    if errors:
        return errors

    page = citation["page"]
    line_start = citation["line_start"]
    line_end = citation["line_end"]
    quote = citation["verbatim_quote"]

    try:
        expected = extract_verbatim_span(pages, page, line_start, line_end)
    except (KeyError, ValueError) as exc:
        return [CitationError(path, str(exc))]

    norm_quote = _normalize_newlines(quote)
    norm_expected = _normalize_newlines(expected)
    if norm_quote != norm_expected:
        errors.append(
            CitationError(
                path,
                "verbatim_quote does not match document lines (zero-paraphrase gate failed)",
            )
        )
    return errors


def verify_claim_payload(
    payload: Mapping[str, Any],
    pages: Mapping[str, Sequence[str]],
) -> list[CitationError]:
    """Validate a claim/extraction record with a single citation or citation list."""
    errors: list[CitationError] = []
    if "citations" in payload:
        raw = payload["citations"]
        if not isinstance(raw, list) or not raw:
            errors.append(CitationError("citations", "must be a non-empty array"))
            return errors
        for i, cit in enumerate(raw):
            errors.extend(
                verify_citation_against_document(cit, pages, path=f"citations[{i}]")
            )
    elif "citation" in payload:
        errors.extend(
            verify_citation_against_document(
                payload["citation"], pages, path="citation"
            )
        )
    else:
        errors.append(
            CitationError("root", "payload must include 'citation' or 'citations'")
        )
    return errors


def verify_json_file(path: str, pages: Mapping[str, Sequence[str]]) -> list[CitationError]:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):
        errors: list[CitationError] = []
        for i, item in enumerate(data):
            if not isinstance(item, dict):
                errors.append(CitationError(f"[{i}]", "each item must be an object"))
                continue
            errors.extend(verify_claim_payload(item, pages))
        return errors
    if isinstance(data, dict):
        return verify_claim_payload(data, pages)
    return [CitationError("root", "JSON must be an object or array of objects")]


def main() -> int:
    import argparse
    import sys

    parser = argparse.ArgumentParser(description="Verify exact-line citations")
    parser.add_argument("json_path", help="Claim JSON file to validate")
    parser.add_argument(
        "--pages-json",
        help="Optional JSON map page->lines; defaults to built-in smoke fixture",
    )
    args = parser.parse_args()

    if args.pages_json:
        with open(args.pages_json, encoding="utf-8") as f:
            pages = json.load(f)
    else:
        pages = line_indexed_document()

    errors = verify_json_file(args.json_path, pages)
    if errors:
        for err in errors:
            print(f"{err.path}: {err.message}", file=sys.stderr)
        return 1
    print("OK: all citations passed zero-paraphrase verification")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())