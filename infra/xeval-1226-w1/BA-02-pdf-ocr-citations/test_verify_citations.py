"""Unit tests for verify_citations.py"""

import json
import tempfile
import unittest
from pathlib import Path

from verify_citations import (
    extract_verbatim_span,
    line_indexed_document,
    verify_citation_against_document,
    verify_citation_shape,
    verify_claim_payload,
    verify_json_file,
)


class TestCitationShape(unittest.TestCase):
    def test_valid_citation(self):
        cit = {
            "doc_id": "doc-1",
            "page": 1,
            "line_start": 2,
            "line_end": 2,
            "verbatim_quote": "Contract reference: CTH-XEVAL-1226-BA02",
            "parser": "docling",
        }
        self.assertEqual(verify_citation_shape(cit), [])

    def test_rejects_bad_parser(self):
        cit = {
            "doc_id": "d",
            "page": 1,
            "line_start": 1,
            "line_end": 1,
            "verbatim_quote": "x",
            "parser": "tesseract",
        }
        errs = verify_citation_shape(cit)
        self.assertTrue(any("parser" in e.message for e in errs))


class TestZeroParaphraseGate(unittest.TestCase):
    def setUp(self):
        self.pages = line_indexed_document()

    def test_matching_quote_passes(self):
        cit = {
            "doc_id": "ba02-fixture",
            "page": 2,
            "line_start": 3,
            "line_end": 3,
            "verbatim_quote": "Clause 4.2: Payment net thirty (30) days.",
            "parser": "ocrmypdf",
        }
        self.assertEqual(verify_citation_against_document(cit, self.pages), [])

    def test_paraphrase_fails(self):
        cit = {
            "doc_id": "ba02-fixture",
            "page": 2,
            "line_start": 3,
            "line_end": 3,
            "verbatim_quote": "Payment due in 30 days.",
            "parser": "ocrmypdf",
        }
        errs = verify_citation_against_document(cit, self.pages)
        self.assertEqual(len(errs), 1)
        self.assertIn("zero-paraphrase", errs[0].message)

    def test_multiline_span(self):
        quote = extract_verbatim_span(self.pages, 1, 5, 7)
        cit = {
            "doc_id": "ba02-fixture",
            "page": 1,
            "line_start": 5,
            "line_end": 7,
            "verbatim_quote": quote,
            "parser": "docling",
        }
        self.assertEqual(verify_citation_against_document(cit, self.pages), [])


class TestPayloadAndFile(unittest.TestCase):
    def test_claim_with_citations_array(self):
        pages = line_indexed_document()
        payload = {
            "claim": "Net-30 payment",
            "citations": [
                {
                    "doc_id": "x",
                    "page": 2,
                    "line_start": 3,
                    "line_end": 3,
                    "verbatim_quote": "Clause 4.2: Payment net thirty (30) days.",
                    "parser": "ocrmypdf",
                }
            ],
        }
        self.assertEqual(verify_claim_payload(payload, pages), [])

    def test_json_file_roundtrip(self):
        pages = line_indexed_document()
        data = [
            {
                "requirement_id": "RFP-12",
                "citation": {
                    "doc_id": "ba02-fixture",
                    "page": 1,
                    "line_start": 6,
                    "line_end": 6,
                    "verbatim_quote": "| Discovery | Legal | 2026-01-15 |",
                    "parser": "docling",
                },
            }
        ]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "claims.json"
            p.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(verify_json_file(str(p), pages), [])


if __name__ == "__main__":
    unittest.main()