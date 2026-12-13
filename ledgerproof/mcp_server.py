"""LedgerProof as an MCP server: lets Claude Code / Claude Desktop close a month as a tool.

Run:  python -m ledgerproof.mcp_server        (stdio transport)
Add to Claude Code:  claude mcp add ledgerproof -- <path-to-python> -m ledgerproof.mcp_server

All money math stays in the engine; the tools return facts with evidence, so the assistant explains
results instead of recomputing them.
"""

from __future__ import annotations

import contextlib
import sys
from datetime import datetime
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from .cli import DEFAULT_SAMPLE, load_dotenv
from .cli import close_month as _close_month_engine
from .exporters import export_all
from .models import CloseResult
from .paths import OUT

mcp = FastMCP("ledgerproof")
_last: dict = {}   # last run: {"result": CloseResult, "out": Path, "folder": Path}


def _ev(e) -> str:
    return f"{e.file} {e.locator}: {e.quote}"


def _require() -> CloseResult:
    if "result" not in _last:
        raise ValueError("Call close_month(folder) first.")
    return _last["result"]


@mcp.tool()
def close_month(folder: str = "", offline: bool = False, send_scans: bool = False) -> dict:
    """Close a month: reconcile the bank statement in `folder` (a *.csv/*.xlsx statement or a 1C exchange *.txt, invoices/, emails/,
    optional fx_rates.csv) against invoices, receipts and supplier emails. Empty folder = bundled November sample.
    ESF / AVR (XML or an Excel register, in esf/ or next to the statement) are compared with every payment.
    Returns the balance state, counts, issues and paths to the generated XLSX/CSV/drafts/HTML.
    Set offline=True to never call Claude (replays the cached verified trace if one exists).
    send_scans=True lets unmasked pictures of scans go to Claude vision: only when the user explicitly asks."""
    src = Path(folder).expanduser() if folder else DEFAULT_SAMPLE
    if not src.is_dir():
        return {"error": f"Folder not found: {src}"}
    load_dotenv()
    with contextlib.redirect_stdout(sys.stderr):   # stdout is the MCP channel
        result = _run(src, offline, send_scans)
        out = OUT / f"mcp_{datetime.now():%Y%m%d_%H%M%S}"
        paths = export_all(result, out)
    _last.update(result=result, out=out, folder=src)
    txs = result.inputs.statement.transactions if result.inputs.statement else []
    count = lambda s: sum(t.status == s for t in txs)  # noqa: E731
    return {
        "mode": result.mode,
        "balance_state": result.balance_state,
        "balance_diff": str(result.balance_diff),
        "transactions": len(txs),
        "accounts": [{"file": x.file, "bank": x.bank, "currency": x.account_currency,
                      "opening": str(x.opening_balance), "closing": str(x.closing_balance),
                      "balance_diff": str(x.balance_diff), "balance_state": x.balance_state,
                      "transactions": len(x.transactions)} for x in (result.inputs.statements or [])],
        "matched": count("matched"), "duplicates": count("duplicate"),
        "missing_documents": count("missing_document"), "internal": count("internal"),
        "closing_documents": [{"counterparty": r.counterparty, "direction": r.direction, "state": r.state, "paid": str(r.paid),
                               "documented": str(r.documented), "currency": r.currency, "tx": r.tx_ids, "docs": r.doc_ids, "note": r.note}
                              for r in result.coverage],
        "issues": [{"kind": i.kind, "tx": i.tx_ids, "docs": i.doc_ids, "message": i.message} for i in result.issues],
        "claude_links": [{"tx": m.tx_ids, "docs": m.doc_ids, "status": m.status, "verifier": m.verifier_reason}
                         for m in result.matches if m.kind == "agent"],
        "files": {k: str(v) for k, v in paths.items()},
    }


def _run(src: Path, offline: bool, send_scans: bool = False) -> CloseResult:
    return _close_month_engine(src, offline=offline, quiet=True, send_scans=send_scans)


@mcp.tool()
def explain_transaction(tx_id: str) -> dict:
    """Explain one bank transaction from the last close: status, linked documents, match kind,
    the verifier's reason and the evidence lines (file + line + quote)."""
    r = _require()
    tx = next((t for t in r.inputs.statement.transactions if t.id.upper() == tx_id.upper()), None)
    if tx is None:
        return {"error": f"Transaction {tx_id} not found"}
    ms = [m for m in r.matches if tx.id in m.tx_ids]
    issues = [i for i in r.issues if tx.id in i.tx_ids]
    return {
        "id": tx.id, "date": tx.date.isoformat(), "description": tx.description,
        "amount": str(tx.amount), "currency": tx.currency, "status": tx.status, "note": tx.note,
        "evidence": _ev(tx.evidence),
        "matches": [{"docs": m.doc_ids, "kind": m.kind, "status": m.status, "explanation": m.explanation,
                     "verifier": m.verifier_reason, "evidence": [_ev(e) for e in m.evidence]} for m in ms],
        "issues": [i.message for i in issues],
    }


@mcp.tool()
def list_issues(kind: str = "") -> list[dict]:
    """List problems found in the last close (duplicate_charge, missing_document, unmatched_income,
    unpaid_document,
    quarantine, amount_mismatch). Filter by `kind` or leave empty for all."""
    r = _require()
    return [{"kind": i.kind, "tx": i.tx_ids, "docs": i.doc_ids, "amount": str(i.amount), "message": i.message,
             "evidence": [_ev(e) for e in i.evidence]}
            for i in r.issues if not kind or i.kind == kind]


@mcp.tool()
def list_drafts() -> list[dict]:
    """Prepared but unsent email drafts from the last close (bank dispute, document requests, accountant summary).
    Returns file paths and subjects; the user opens and sends them — nothing is sent automatically."""
    _require()
    import email
    from email import policy
    out = []
    for p in sorted((_last["out"] / "drafts").glob("*.eml")):
        msg = email.message_from_bytes(p.read_bytes(), policy=policy.default)
        out.append({"file": str(p), "to": msg.get("To", ""), "subject": msg.get("Subject", "")})
    return out


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
