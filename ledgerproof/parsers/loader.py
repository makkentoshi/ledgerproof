"""Load a whole input folder into an Inputs object. Never raises on bad input."""

from __future__ import annotations

from pathlib import Path

from ..models import Inputs, QuarantineItem
from .bank_csv import parse_statement
from .emails import parse_emails
from .fx import load_fx_rates
from .invoices import parse_documents


def load_inputs(folder: Path, business_name: str | None = None) -> Inputs:
    """business_name=None -> inferred from the documents (the name present on every invoice/receipt)."""
    folder = Path(folder)
    quarantine: list[QuarantineItem] = []
    statement = None
    documents, emails, adjustments, fx_rates = [], [], [], {}

    try:
        cands = sorted(p for p in folder.iterdir() if p.is_file() and not p.name.startswith("~$")
                       and ((p.suffix.lower() == ".csv" and p.name.lower() != "fx_rates.csv")
                            or p.suffix.lower() in (".xlsx", ".xlsm")))
        if not cands:
            quarantine.append(QuarantineItem(str(folder.name), "folder", "no bank statement (.csv/.xlsx) found"))
        for p in cands:
            if statement is not None:
                quarantine.append(QuarantineItem(p.name, "file", f"extra statement file ignored (using {statement.file})"))
                continue
            statement, q = parse_statement(p)
            quarantine += q
    except Exception as exc:  # noqa: BLE001
        quarantine.append(QuarantineItem("statement", "file", f"statement load failed: {exc}"))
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
    return Inputs(statement, documents, emails, adjustments, fx_rates, quarantine)
