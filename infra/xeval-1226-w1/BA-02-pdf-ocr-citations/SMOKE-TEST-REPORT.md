# BA-02 Live Smoke Test Report

**Environment:** Cursor managed VM (Ubuntu, Python 3.12.3) — **not** `opencode-vps`  
**Date (UTC):** 2026-12-26  
**Command:** `./run_smoke_test.sh`

## Package versions

| Component | Version |
|-----------|---------|
| Python | 3.12.3 |
| docling | 2.159.2 |
| ocrmypdf | 17.16.0 |
| torch (CPU) | 2.16.0+cpu |
| torchvision (CPU) | 0.29.2+cpu |
| tesseract | 5.3.4 |
| pymupdf | 2.3 |
| reportlab | 5.2.0 |

## Timings & footprint

| Metric | Value |
|--------|------:|
| Synthetic PDF generation | 1.02 s |
| OCRmyPDF (`eng+spa`, page 2 scan) | 4.17 s |
| Docling convert (2-page PDF) | 33.38 s |
| **Total pipeline** | **38.59 s** |
| Shell RSS before / after | 3 MB / 4 MB |
| Docling child peak RSS | **1398 MB** |
| Disk free on workspace FS | 246933 MB |
| Input PDF size | 1,456,214 bytes |
| OCR output size | 117,466 bytes |

## Fixture

- **Page 1:** born-digital text + 3×3 milestone table (`CTH-XEVAL-1226-BA02`).
- **Page 2:** rasterized “scanned annex” with clause text for OCR.

PDF artifacts are gitignored; regenerate with `python generate_synthetic_fixture.py`.

## Table extraction accuracy (Docling → Markdown)

Expected header row: `Milestone | Owner | Due`  
Expected data rows:

- `Discovery | Legal | 2026-01-15`
- `OCR smoke | Platform | 2026-01-20`

**Result:** 3/3 body cells and headers matched exactly in Docling markdown export.

## Line-indexed output sample

Canonical line map used for citation verification (page 1 excerpt):

```text
p1 L01: BA-02 Synthetic Fixture — Text Page
p1 L02: Contract reference: CTH-XEVAL-1226-BA02
p1 L05: | Milestone | Owner | Due |
p1 L06: | Discovery | Legal | 2026-01-15 |
p1 L07: | OCR smoke | Platform | 2026-01-20 |
```

Page 2 (OCR/layout; Docling merged some lines — cite using the verified line index, not markdown paraphrase):

```text
p2 L01: Scanned annex (OCR page)
p2 L02: Party: Example Corp
p2 L03: Clause 4.2: Payment net thirty (30) days.
p2 L04: Signature: ____________________
```

Example valid citation (passes `verify_citations.py`):

```json
{
  "doc_id": "ba02-synthetic-fixture",
  "page": 1,
  "line_start": 6,
  "line_end": 6,
  "verbatim_quote": "| Discovery | Legal | 2026-01-15 |",
  "parser": "docling"
}
```

## Validator tests

```
Ran 7 tests in 0.001s
OK
```

## Notes

- CPU-only PyTorch wheels keep GPU/CUDA deps off the host; pair `torch` + `torchvision` from `https://download.pytorch.org/whl/cpu`.
- First Docling run downloads HF layout weights (~seconds, cached under `~/.cache/huggingface`).