"""Load a whole input folder into an Inputs object. Never raises on bad input."""

from __future__ import annotations

from pathlib import Path

import re
from decimal import Decimal

from ..models import Inputs, QuarantineItem, Statement
from .bank_1c import is_1c_file
from .bank_csv import parse_statement
from .closing_docs import is_register_bytes, load_closing_docs
from .emails import parse_emails
from .fx import load_fx_rates
from .invoices import parse_documents


_BANKS = ["Kaspi", "Halyk", "Freedom", "Jusan", "Forte", "BCC", "CenterCredit", "Bereke", "Eurasian", "Home Credit",
          "RBK", "Altyn", "Shinhan", "Payoneer", "Wise", "Revolut", "Stripe"]


def _is_table(p: Path) -> bool:
    return (p.is_file() and not p.name.startswith("~$") and p.name.lower() != "fx_rates.csv"
            and p.suffix.lower() in (".csv", ".xlsx", ".xlsm"))


def is_register_file(p: Path) -> bool:
    """An Excel / CSV register of ESF or AVR lying next to the statement."""
    try:
        return _is_table(p) and p.stat().st_size <= 50 * 1024 * 1024 and is_register_bytes(p.read_bytes(), p.name)
    except OSError:
        return False


def is_statement_file(p: Path) -> bool:
    """A bank statement in the month folder: .csv / .xlsx, or a .txt that starts with the 1C exchange marker."""
    if p.is_file() and p.suffix.lower() == ".txt" and not p.name.startswith("~$"):
        return is_1c_file(p)
    return _is_table(p) and not is_register_file(p)


def _drop_repeated(statements: list[Statement]) -> tuple[list[Statement], list[QuarantineItem]]:
    """The same account exported twice (say, Excel and 1C) must not be counted as two accounts."""
    kept: dict[tuple, Statement] = {}
    out, q = [], []
    for st in statements:
        key = (st.account_currency, st.opening_balance, st.closing_balance, tuple(sorted((t.date, t.amount) for t in st.transactions)))
        if len(st.transactions) >= 3 and key in kept:
            q.append(QuarantineItem(st.file, "file", f"same statement as {kept[key].file} (equal dates, amounts and balances) "
                                                     "— counted once"))
            continue
        kept[key] = st
        out.append(st)
    return out, q


def _bank_of(st: Statement) -> str:
    head = st.file.lower().replace("_", " ")
    return next((b for b in _BANKS if b.lower() in head), "")


def combine_statements(statements: list[Statement]) -> Statement | None:
    """Several statements in one folder -> each keeps its own account; transaction ids stay unique.

    The first file (sorted by name) keeps its ids (TX001...), so single-statement runs are unchanged;
    statement N>=2 gets the prefix "S{N}-" (S2-TX001). Returns the value for Inputs.statement: the statement
    itself for one file, else a merged view of all transactions (balances summed only for one shared currency).
    """
    for i, st in enumerate(statements):
        st.bank = st.bank or _bank_of(st)
        for t in st.transactions:
            t.account = st.file
            if i and not re.match(r"^S\d+-", t.id):
                t.id = f"S{i + 1}-{t.id}"
    if not statements:
        return None
    if len(statements) == 1:
        return statements[0]
    curs = {st.account_currency for st in statements}
    same = len(curs) == 1
    have = all(st.opening_balance is not None and st.closing_balance is not None for st in statements)
    total = (lambda attr: sum((getattr(st, attr) for st in statements), Decimal("0"))) if same and have else None
    return Statement(
        file=" + ".join(st.file for st in statements),
        account_currency=statements[0].account_currency,
        opening_balance=total("opening_balance") if total else None,
        closing_balance=total("closing_balance") if total else None,
        transactions=[t for st in statements for t in st.transactions],
        bank=", ".join(st.bank for st in statements if st.bank),
    )


def load_inputs(folder: Path, business_name: str | None = None) -> Inputs:
    """business_name=None -> inferred from the documents (the name present on every invoice/receipt)."""
    folder = Path(folder)
    quarantine: list[QuarantineItem] = []
    statement = None
    documents, emails, adjustments, fx_rates = [], [], [], {}

    statements: list[Statement] = []
    try:
        cands = sorted(p for p in folder.iterdir() if is_statement_file(p))
        if not cands:
            quarantine.append(QuarantineItem(str(folder.name), "folder", "no bank statement (.csv/.xlsx/1C .txt) found"))
        for p in cands:
            try:
                st, q = parse_statement(p)
            except Exception as exc:  # noqa: BLE001
                st, q = None, [QuarantineItem(p.name, "file", f"statement load failed: {exc}")]
            quarantine += q
            if st is not None:
                statements.append(st)
    except Exception as exc:  # noqa: BLE001
        quarantine.append(QuarantineItem("statement", "file", f"statement load failed: {exc}"))
    if len(statements) > 1 and any(st.transactions for st in statements):
        for st in [st for st in statements if not st.transactions]:
            quarantine.append(QuarantineItem(st.file, "file", "no transactions found — not used as a bank statement"))
        statements = [st for st in statements if st.transactions]
    statements, repeated = _drop_repeated(statements)
    quarantine += repeated
    statement = combine_statements(statements)
    try:
        documents, q = parse_documents(folder / "invoices", business_name)
        quarantine += q
    except Exception as exc:  # noqa: BLE001
        quarantine.append(QuarantineItem("invoices", "folder", f"documents load failed: {exc}"))
    try:
        emails, adjustments, q = parse_emails(folder / "emails", {d.number for d in documents})
        quarantine += q
    except Exception as exc:  # noqa: BLE001
        quarantine.append(QuarantineItem("emails", "folder", f"emails load failed: {exc}"))
    try:
        fx_path = folder / "fx_rates.csv"
        if fx_path.exists():
            fx_rates = load_fx_rates(fx_path)
    except Exception as exc:  # noqa: BLE001
        quarantine.append(QuarantineItem("fx_rates.csv", "file", f"fx load failed: {exc}"))
    closing_docs: list = []
    try:
        closing_docs, q = load_closing_docs(folder, [p for p in sorted(folder.iterdir()) if is_register_file(p)])
        quarantine += q
    except Exception as exc:  # noqa: BLE001
        quarantine.append(QuarantineItem("esf", "folder", f"closing documents load failed: {exc}"))
    return Inputs(statement, documents, emails, adjustments, fx_rates, quarantine, statements, closing_docs)
