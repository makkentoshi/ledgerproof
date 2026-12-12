"""Judge feedback: money received without an invoice must not trigger a document-request draft."""
from pathlib import Path

import pytest

from ledgerproof.cli import close_month
from ledgerproof.exporters import export_all

ROOT = Path(__file__).resolve().parents[1]
MONTHS = sorted(p.parent for p in (ROOT / "sample_data").glob("**/ground_truth.json"))


@pytest.mark.parametrize("month", MONTHS, ids=lambda p: p.name)
def test_no_document_request_for_incoming_money(month, tmp_path):
    result = close_month(month, offline=True, quiet=True)
    out = export_all(result, tmp_path / "out")
    incoming = {t.id for st in result.inputs.statements for t in st.transactions if t.amount > 0}
    requested = {p.stem.removeprefix("request_document_") for p in out["drafts"].glob("request_document_*.eml")}
    assert not requested & incoming
    assert not any(i.kind == "missing_document" and incoming & set(i.tx_ids) for i in result.issues)


def test_income_is_listed_for_the_accountant(tmp_path):
    result = close_month(ROOT / "sample_data" / "december_close", offline=True, quiet=True)
    out = export_all(result, tmp_path / "out")
    income = [i.tx_ids[0] for i in result.issues if i.kind == "unmatched_income"]
    assert income == ["TX013"]      # TX001 / TX006 are short / partial payments of real invoices
    summary = (out["drafts"] / "summary_for_accountant.eml").read_text(encoding="utf-8")
    assert "without an invoice" in summary and "TX013" in summary
