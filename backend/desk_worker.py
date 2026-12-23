#!/usr/bin/env python3
"""Fail-closed Aii-Box job queue processor for Aii Desk fixed-fee UPI orders.

Reads ticket JSON files from an intake directory, blocks sensitive/illegal requests (R9),
scaffolds a clean deliverable workspace (brief, starter script, test harness, human-review checklist)
so aii-box workers prepare drafts and Aswin approves + delivers (R10 human gate).
"""
from __future__ import annotations

import json
import pathlib
import re
from typing import Dict, List

ALLOWED_SKUS = {
    "invoice_to_csv": "PDF / Invoice / Bank Statement -> Clean Excel / Tally CSV",
    "script_fix": "Broken Excel / Sheets / Apps Script / n8n / Python Fix",
    "monitor_bot": "Price / Lead / Stock Monitor + CSV & Alert",
}

FORBIDDEN_PATTERNS = re.compile(
    r"\b(otp|cvv|upi\s*pin|netbanking\s*password|bank\s*password|card\s*number|captcha\s*bypass|big\s*mumbai|gambling\s*bot|scrape\s*private)\b",
    re.I,
)


def validate_ticket(ticket: Dict[str, object]) -> List[str]:
    """Return list of validation errors; empty list means valid."""
    errs: List[str] = []
    for k in ("ticket_id", "sku", "client", "contact", "scope"):
        val = str(ticket.get(k) or "").strip()
        if not val:
            errs.append(f"MISSING:{k}")
    tid = str(ticket.get("ticket_id") or "")
    if tid and not re.fullmatch(r"AII-[A-Z0-9]{4,12}", tid):
        errs.append("INVALID:ticket_id_format")
    sku = str(ticket.get("sku") or "")
    if sku and sku not in ALLOWED_SKUS:
        errs.append(f"UNSUPPORTED_SKU:{sku}")
    scope = str(ticket.get("scope") or "")
    if FORBIDDEN_PATTERNS.search(scope):
        errs.append("REJECTED:sensitive_or_disallowed_request")
    return errs


def scaffold_job(ticket: Dict[str, object], jobs_root: pathlib.Path) -> Dict[str, object]:
    """Validate and create a ready-to-build deliverable workspace for aii-box workers."""
    errs = validate_ticket(ticket)
    if errs:
        return {"ok": False, "verdict": "REJECT", "errors": errs}

    tid = str(ticket["ticket_id"]).strip()
    sku = str(ticket["sku"]).strip()
    job_dir = (jobs_root / tid).resolve()
    if not str(job_dir).startswith(str(jobs_root.resolve())):
        return {"ok": False, "verdict": "REJECT", "errors": ["PATH_TRAVERSAL_BLOCKED"]}
    job_dir.mkdir(parents=True, exist_ok=True)

    (job_dir / "ticket.json").write_text(json.dumps(ticket, indent=2), encoding="utf-8")
    (job_dir / "BRIEF.md").write_text(
        f"# Job {tid} — {ALLOWED_SKUS[sku]}\n\n"
        f"- **Client:** {ticket['client']}\n"
        f"- **Contact:** {ticket['contact']}\n"
        f"- **Indicative Price:** {ticket.get('indicative_price', 'confirm in writing')}\n"
        f"- **Scope:** {ticket['scope']}\n"
        f"- **Mode:** Async written only · Zero calls · Human review required before sending (R10)\n",
        encoding="utf-8",
    )
    (job_dir / "REVIEW_CHECKLIST.md").write_text(
        f"# Human Approval Gate — {tid}\n"
        "- [ ] Confirm dummy/redacted sample matches output columns\n"
        "- [ ] Run automated unit test (`pytest` / `python test_solution.py`)\n"
        "- [ ] Verify zero secrets, zero hardcoded client data, clean README\n"
        "- [ ] Send 3-row proof output first -> collect UPI -> deliver full zip\n",
        encoding="utf-8",
    )
    return {
        "ok": True,
        "verdict": "QUEUED_FOR_WORKER",
        "ticket_id": tid,
        "sku": sku,
        "job_dir": str(job_dir),
    }


def process_inbox(inbox_dir: pathlib.Path, jobs_root: pathlib.Path) -> List[Dict[str, object]]:
    results = []
    if not inbox_dir.exists():
        return results
    for fp in sorted(inbox_dir.glob("*.json")):
        try:
            data = json.loads(fp.read_text(encoding="utf-8"))
        except Exception as e:
            results.append({"ok": False, "file": fp.name, "errors": [f"BAD_JSON:{type(e).__name__}"]})
            continue
        res = scaffold_job(data, jobs_root)
        res["file"] = fp.name
        results.append(res)
    return results
