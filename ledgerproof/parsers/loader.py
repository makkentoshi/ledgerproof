"""Load a whole input folder into an Inputs object. Never raises on bad input."""

from __future__ import annotations

from pathlib import Path

from ..models import Inputs, QuarantineItem
from .bank_csv import parse_statement
from .emails import parse_emails
from .fx import load_fx_rates
from .invoices import parse_documents


def load_inputs(folder: Path, business_name: str = "Studio Nomad") -> Inputs:
    folder = Path(folder)
    quarantine: list[QuarantineItem] = []
    statement = None
    documents, emails, adjustments, fx_rates = [], [], [], {}

    try:
        csvs = sorted(p for p in folder.glob("*.csv") if p.name.lower() != "fx_rates.csv")
        if csvs:
            statement, q = parse_statement(csvs[0])
            quarantine += q
        else:
            quarantine.append(QuarantineItem(str(folder.name), "folder", "no bank statement CSV found"))
    except Exception as exc:  # noqa: BLE001
        quarantine.append(QuarantineItem("statement", "file", f"statement load failed: {exc}"))
    try:
        documents, q = parse_documents(folder / "invoices", business_name)
        quarantine += q
    except Exception as exc:  # noqa: BLE001
        quarantine.append(QuarantineItem("invoices", "folder", f"documents load failed: {exc}"))
    try:
        emails, adjustments, q = parse_emails(folder / "emails")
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
