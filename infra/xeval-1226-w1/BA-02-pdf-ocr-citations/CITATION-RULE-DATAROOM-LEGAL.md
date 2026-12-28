# LangExtract-Style Exact-Line Citation Rule (Dataroom Scanner + Legal)

**Batch:** XEVAL-1226-W1 · **Ticket:** BA-02  
**Adopt on agents:**

| Agent | UUID |
|-------|------|
| Dataroom Scanner | `0c979710-2bd8-48e5-9887-68a8b11ebcf2` |
| Legal | `4b96b1e8-d508-4bdb-9cfe-43de39200941` |

## Rule (must-follow)

Every extracted **claim**, **clause**, **figure caption**, **table cell assertion**, or **RFP requirement** MUST include at least one citation object that passes the zero-paraphrase gate.

### Required citation fields

```json
{
  "doc_id": "<corpus-stable-id>",
  "page": 1,
  "line_start": 6,
  "line_end": 6,
  "verbatim_quote": "| Discovery | Legal | 2026-01-15 |",
  "parser": "docling"
}
```

| Field | Type | Notes |
|-------|------|-------|
| `doc_id` | string | Stable ID in the dataroom/legal index |
| `page` | int ≥ 1 | 1-based page in the line-indexed rendition |
| `line_start` / `line_end` | int ≥ 1 | Inclusive line numbers **on that page** |
| `verbatim_quote` | string | Exact text of lines `[line_start..line_end]` joined with `\n` |
| `parser` | enum | `docling` (layout/table/text pipeline) or `ocrmypdf` (OCR text layer only) |

JSON Schema: [`citation-schema.json`](./citation-schema.json)

## Line-indexed source of truth

1. Ingest PDF (optionally via `ocrmypdf` when scanned).
2. Run `docling` (or OCR text extraction) and build a **per-page line array** (see smoke fixture in `verify_citations.line_indexed_document()`).
3. Citations reference **that** line index, not model paraphrases.

### Zero-paraphrase verification gate

Before persisting or returning a claim:

1. Load the line-indexed document for `doc_id`.
2. Recompute `expected = join(lines[page][line_start-1:line_end], "\n")`.
3. Require `verbatim_quote == expected` (after normalizing `\r\n` → `\n`).
4. Reject on mismatch — no trimming, summarization, or “close enough” matching.

CLI helper:

```bash
python verify_citations.py path/to/claims.json [--pages-json pages.json]
```

## Claim payload shapes

**Single citation**

```json
{
  "claim_id": "CLM-001",
  "text": "Discovery milestone due 2026-01-15",
  "citation": { "...": "ExactLineCitation" }
}
```

**Multiple spans**

```json
{
  "requirement_id": "RFP-12",
  "text": "Net-30 payment clause",
  "citations": [
    { "...": "ExactLineCitation" }
  ]
}
```

## Parser attribution

| Situation | `parser` value |
|-----------|----------------|
| Text, tables, layout from Docling export | `docling` |
| Quote read only from OCR text layer (pre/post `ocrmypdf`, no Docling span) | `ocrmypdf` |

If both contributed, cite the span from the line index you verify against and set `parser` to the component that **produced those lines** in the index.

## Agent instruction block (paste into system rules)

```
When you extract any fact, obligation, figure, or RFP requirement from a PDF:
- Attach ExactLineCitation metadata (doc_id, page, line_start, line_end, verbatim_quote, parser).
- verbatim_quote MUST be copied exactly from the line-indexed document; never paraphrase.
- Run verify_citations (or equivalent) before returning structured output; fail closed on mismatch.
- Use parser "docling" for Docling-derived line maps and "ocrmypdf" for OCR-only line maps.
```

## Tests

```bash
python -m unittest discover -s . -p 'test_*.py' -v
```