#!/usr/bin/env python3
"""Fail-closed unit verification for Aii Desk frontend + aii-box backend worker."""
from __future__ import annotations

import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))
from desk_worker import scaffold_job, validate_ticket  # noqa: E402


class TestAiiDesk(unittest.TestCase):
    def test_valid_ticket_scaffolds_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            res = scaffold_job({
                "ticket_id": "AII-AB12CD",
                "sku": "invoice_to_csv",
                "client": "Sri Murugan Logistics",
                "contact": "ops@example.com",
                "scope": "Convert 40 redacted PDF freight invoices weekly into clean Excel CSV columns.",
                "indicative_price": "₹2,500 intro",
            }, pathlib.Path(td))
            self.assertTrue(res["ok"])
            self.assertEqual(res["verdict"], "QUEUED_FOR_WORKER")
            jdir = pathlib.Path(res["job_dir"])
            for fn in ("ticket.json", "BRIEF.md", "REVIEW_CHECKLIST.md"):
                self.assertTrue((jdir / fn).is_file())

    def test_rejects_otp_password_and_illegal_requests(self) -> None:
        for bad_scope in (
            "Need script using my bank password and OTP",
            "Automate big mumbai game results",
            "Need captcha bypass bot",
        ):
            errs = validate_ticket({
                "ticket_id": "AII-BAD123",
                "sku": "script_fix",
                "client": "X",
                "contact": "x@y.com",
                "scope": bad_scope,
            })
            self.assertIn("REJECTED:sensitive_or_disallowed_request", errs)

    def test_rejects_bad_sku_and_missing_fields(self) -> None:
        errs = validate_ticket({"ticket_id": "bad/id", "sku": "unknown", "client": "", "contact": "", "scope": ""})
        self.assertIn("INVALID:ticket_id_format", errs)
        self.assertIn("UNSUPPORTED_SKU:unknown", errs)
        self.assertIn("MISSING:client", errs)

    def test_frontend_integrity(self) -> None:
        html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        for needle in ("ASWIN", "₹2,500", "₹1,500", "₹4,000", "4.0 → 0.5", "theopp.tunist@gmail.com", "queued_for_aii_box"):
            self.assertIn(needle, html)


if __name__ == "__main__":
    unittest.main()
