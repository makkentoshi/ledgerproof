"""Accounting import CSV (UTF-8 BOM, ';').

Convention (bank-account perspective): money OUT (amount < 0) -> `credit`,
money IN (amount > 0) -> `debit`. Amounts are plain decimals with a dot.
"""

from __future__ import annotations

import csv
from pathlib import Path

from ._common import best_match, doc_map, safe_cell, transactions

COLUMNS = ["date", "tx_id", "document", "counterparty", "description", "debit", "credit", "currency", "status"]


def export_accounting_csv(result, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    docs = doc_map(result)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(COLUMNS)
        for t in transactions(result):
            if t.status not in ("matched", "internal"):
                continue
            m = best_match(result, t.id)
            doc_ids = [d for d in (m.doc_ids if m and m.status != "rejected" else [])]
            # the other side of the deal: supplier for purchases, customer ("Bill to") for our sales invoices
            vendors = sorted({(docs[d].counterparty if docs[d].direction == "in" else docs[d].vendor)
                              for d in doc_ids if d in docs} - {""})
            debit = f"{t.amount:.2f}" if t.amount > 0 else ""
            credit = f"{-t.amount:.2f}" if t.amount < 0 else ""
            w.writerow(map(safe_cell, [t.date.isoformat(), t.id, ",".join(doc_ids), ", ".join(vendors) or t.description,
                        t.description, debit, credit, t.currency, t.status]))
    return path
