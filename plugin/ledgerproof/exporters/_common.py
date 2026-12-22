"""Shared helpers for exporters."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

from ..models import CloseResult, Document, Evidence, Match, Transaction

STATUS_ORDER = ["matched", "duplicate", "missing_document", "unmatched_income", "internal"]
STATUS_LABELS = {
    "matched": "Reconciled",
    "duplicate": "Duplicate",
    "missing_document": "Missing document",
    "unmatched_income": "Unmatched income",
    "internal": "Internal",
}
STATUS_RU = STATUS_LABELS  # backwards-compatible alias (older imports); labels are English
VERDICT_LABELS = {"verified": "verified", "rejected": "rejected", "proposed": "proposed"}
VERDICT_RU = VERDICT_LABELS

AGENT_ACCEPTED = "AI-proposed · verifier accepted — needs your sign-off"
AGENT_REJECTED = "AI-proposed · verifier rejected"

# Issue kinds that a human must act on, in the order they are shown.
HUMAN_KINDS = ["verifier_rejected", "amount_mismatch", "no_closing_document", "missing_document", "unmatched_income", "unpaid_document",
               "quarantine",
               "duplicate_charge", "duplicate_document", "partial_payment"]
HUMAN_KIND_LABELS = {
    "verifier_rejected": "Verifier rejected",
    "amount_mismatch": "Amount mismatch",
    "missing_document": "Missing document",
    "unmatched_income": "Income without invoice",
    "no_closing_document": "No ESF / act",
    "unpaid_document": "Unpaid document",
    "quarantine": "Quarantined row",
    "duplicate_charge": "Duplicate charge",
    "duplicate_document": "Duplicate document",
    "partial_payment": "Partial payment",
}

# Payments against ESF / AVR, the ones that need action first
COVERAGE_LABELS = {
    "missing": "no document",
    "partial": "partly covered",
    "unsigned": "not signed yet",
    "covered": "covered in total",
    "closed": "closed",
    "receipt": "fiscal receipt",
    "foreign": "foreign, not checked",
    "unpaid": "no payment here",
}

CENT = Decimal("0.01")


def transactions(result: CloseResult) -> list[Transaction]:
    st = result.inputs.statement
    return list(st.transactions) if st else []


def doc_map(result: CloseResult) -> dict[str, Document]:
    return {d.id: d for d in [*result.inputs.closing_docs, *result.inputs.documents]}


def fmt_ev(ev: Evidence) -> str:
    return f'{ev.file} ({ev.locator}): "{ev.quote}"'


def matches_for(result: CloseResult, tx_id: str) -> list[Match]:
    """Matches touching a transaction, verified first, then proposed, then rejected."""
    rank = {"verified": 0, "proposed": 1, "rejected": 2}
    ms = [m for m in result.matches if tx_id in m.tx_ids]
    return sorted(ms, key=lambda m: rank.get(m.status, 3))


def best_match(result: CloseResult, tx_id: str) -> Match | None:
    ms = matches_for(result, tx_id)
    return ms[0] if ms else None


def verdict_label(m: Match | None) -> str:
    """Human-facing verdict; AI-proposed links are never shown as plain 'verified'."""
    if m is None:
        return ""
    if m.kind == "agent":
        return AGENT_ACCEPTED if m.status == "verified" else AGENT_REJECTED if m.status == "rejected" \
            else "AI-proposed · not verified"
    return f"{m.status} (rule: {m.kind})"


def counts(result: CloseResult) -> dict[str, int]:
    c = {s: 0 for s in STATUS_ORDER}
    for t in transactions(result):
        if t.status in c:
            c[t.status] += 1
    return c


def dec2(v: Decimal | None) -> Decimal | None:
    """Money as Decimal quantized to cents (never float)."""
    if v is None:
        return None
    return Decimal(v).quantize(CENT, rounding=ROUND_HALF_UP)


def money(v: Decimal | None) -> str:
    if v is None:
        return ""
    return f"{v:,.2f}".replace(",", " ")


_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(v):
    """Neutralise spreadsheet formula injection (CSV/XLSX): untrusted text such as a bank description
    '=HYPERLINK(...)' must stay text. Control characters that openpyxl refuses (NUL etc. from a mis-decoded
    file -> IllegalCharacterError) are dropped first. Numbers, dates and Decimals pass through unchanged."""
    if isinstance(v, str):
        v = ILLEGAL_CHARACTERS_RE.sub("", v)
        if v[:1] in _FORMULA_START:
            return "'" + v
    return v


def append_safe(ws, row) -> None:
    ws.append([safe_cell(v) for v in row])
