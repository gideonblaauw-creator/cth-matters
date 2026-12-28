# BA-02 — Docling + OCRmyPDF + Exact-Line Citations

Lane B pack for **XEVAL-1226-W1** (Tier 0).

| Artifact | Purpose |
|----------|---------|
| [`run_smoke_test.sh`](./run_smoke_test.sh) | Managed-VM live smoke (venv + synthetic PDF + OCR + Docling) |
| [`install-docling-ocrmypdf-vps.sh`](./install-docling-ocrmypdf-vps.sh) | Idempotent VPS installer (load/disk preflight) |
| [`CITATION-RULE-DATAROOM-LEGAL.md`](./CITATION-RULE-DATAROOM-LEGAL.md) | Agent rule for Dataroom Scanner + Legal |
| [`verify_citations.py`](./verify_citations.py) | Zero-paraphrase citation validator |
| [`SMOKE-TEST-REPORT.md`](./SMOKE-TEST-REPORT.md) | Recorded smoke metrics from this VM |

**Do not** run the VPS installer on `opencode-vps` while load ≥ 12 or disk is critically low; the script exits cleanly instead.