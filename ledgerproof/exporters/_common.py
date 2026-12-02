"""Shared helpers for exporters."""

from __future__ import annotations

from decimal import Decimal

from ..models import CloseResult, Document, Evidence, Match, Transaction

STATUS_ORDER = ["matched", "duplicate", "missing_document", "unmatched_income", "internal"]
STATUS_RU = {
    "matched": "Сверено (Reconciled)",
    "duplicate": "Дубликат (Duplicate)",
    "missing_document": "Нет документа (Missing doc)",
    "unmatched_income": "Доход без счёта (Unmatched income)",
    "internal": "Внутренний (Internal)",
}
VERDICT_RU = {"verified": "verified", "rejected": "rejected", "proposed": "proposed"}


def transactions(result: CloseResult) -> list[Transaction]:
    st = result.inputs.statement
    return list(st.transactions) if st else []


def doc_map(result: CloseResult) -> dict[str, Document]:
    return {d.id: d for d in result.inputs.documents}


def fmt_ev(ev: Evidence) -> str:
    return f"{ev.file} ({ev.locator}): «{ev.quote}»"


def matches_for(result: CloseResult, tx_id: str) -> list[Match]:
    """Matches touching a transaction, verified first, then proposed, then rejected."""
    rank = {"verified": 0, "proposed": 1, "rejected": 2}
    ms = [m for m in result.matches if tx_id in m.tx_ids]
    return sorted(ms, key=lambda m: rank.get(m.status, 3))


def best_match(result: CloseResult, tx_id: str) -> Match | None:
    ms = matches_for(result, tx_id)
    return ms[0] if ms else None


def counts(result: CloseResult) -> dict[str, int]:
    c = {s: 0 for s in STATUS_ORDER}
    for t in transactions(result):
        if t.status in c:
            c[t.status] += 1
    return c


def money(v: Decimal | None) -> str:
    if v is None:
        return ""
    return f"{v:,.2f}".replace(",", " ")
