"""LedgerProof as an MCP server: lets Claude Code / Claude Desktop close a month as a tool.

Run:  python -m ledgerproof.mcp_server        (stdio transport)
Add to Claude Code:  claude mcp add ledgerproof -- <path-to-python> -m ledgerproof.mcp_server

All money math stays in the engine; the tools return facts with evidence, so the assistant explains
results instead of recomputing them.

LEDGERPROOF_LOCAL=1 (set by the Claude plugin, see plugin/) removes every path to the network: no API key is
read, no .env is loaded, and close_month has no options that could call Claude.
"""

from __future__ import annotations

import contextlib
import os
import sys
from datetime import datetime
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from . import __version__
from .cli import DEFAULT_SAMPLE, load_dotenv
from .cli import close_month as _close_month_engine
from .exporters import export_all
from .models import CloseResult
from .paths import OUT

LOCAL_ONLY = os.environ.get("LEDGERPROOF_LOCAL", "") == "1"

mcp = FastMCP("ledgerproof")
mcp._mcp_server.version = __version__   # otherwise clients see the version of the mcp library
_last: dict = {}   # last run: {"result": CloseResult, "out": Path, "folder": Path}


def _ev(e) -> str:
    return f"{e.file} {e.locator}: {e.quote}"


def _require() -> CloseResult:
    if "result" not in _last:
        raise ValueError("Call close_month(folder) first.")
    return _last["result"]


def _folder(folder: str) -> Path:
    """A relative path means the user's project, not the folder the server was started in."""
    if not folder:
        return DEFAULT_SAMPLE
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or ".") / Path(folder).expanduser()


def close_month(folder: str = "", offline: bool = False, send_scans: bool = False) -> dict:
    """Close a month: reconcile the bank statement in `folder` (a *.csv/*.xlsx statement or a 1C exchange *.txt, invoices/, emails/,
    optional fx_rates.csv) against invoices, receipts and supplier emails. Empty folder = bundled November sample.
    ESF / AVR (XML or an Excel register, in esf/ or next to the statement) are compared with every payment.
    Returns the balance state, counts, issues and paths to the generated XLSX/CSV/drafts/HTML.
    Set offline=True to never call Claude (replays the cached verified trace if one exists).
    send_scans=True lets unmasked pictures of scans go to Claude vision: only when the user explicitly asks."""
    src = _folder(folder)
    if not src.is_dir():
        return {"error": f"Folder not found: {src}"}
    if LOCAL_ONLY:
        offline, send_scans = True, False
    else:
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


def close_month_local(folder: str = "") -> dict:
    """Close a month on this computer: reconcile the bank statement in `folder` (*.csv, *.xlsx or a 1C exchange *.txt)
    with invoices and receipts (invoices/), supplier emails (emails/*.eml), optional fx_rates.csv and, for Kazakhstan,
    ESF / AVR documents (esf/). Empty folder = bundled sample month. Input files are never changed; the report, Excel,
    CSV and unsent drafts are written to a new folder under ~/LedgerProof/out. Makes no network requests.
    Returns the balance state, counts, issues and paths to the files."""
    return close_month(folder)


_READ = dict(readOnlyHint=True, openWorldHint=False)
_WRITE = dict(readOnlyHint=False, destructiveHint=False, idempotentHint=False)   # only adds a new results folder
mcp.add_tool(close_month_local if LOCAL_ONLY else close_month, name="close_month", title="Close a month",
             annotations=ToolAnnotations(title="Close a month", openWorldHint=not LOCAL_ONLY, **_WRITE))


@mcp.tool(title="Explain a bank transaction", annotations=ToolAnnotations(title="Explain a bank transaction", **_READ))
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


@mcp.tool(title="List issues of the month", annotations=ToolAnnotations(title="List issues of the month", **_READ))
def list_issues(kind: str = "") -> list[dict]:
    """List problems found in the last close (duplicate_charge, missing_document, unmatched_income,
    unpaid_document, quarantine, amount_mismatch, no_closing_document). Filter by `kind` or leave empty for all."""
    r = _require()
    return [{"kind": i.kind, "tx": i.tx_ids, "docs": i.doc_ids, "amount": str(i.amount), "message": i.message,
             "evidence": [_ev(e) for e in i.evidence]}
            for i in r.issues if not kind or i.kind == kind]


@mcp.tool(title="List prepared drafts", annotations=ToolAnnotations(title="List prepared drafts", **_READ))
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
