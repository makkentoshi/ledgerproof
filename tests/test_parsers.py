import json
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import generate_samples  # noqa: E402
from ledgerproof.parsers.bank_csv import parse_statement  # noqa: E402
from ledgerproof.parsers.fx import rate_on  # noqa: E402
from ledgerproof.parsers.invoices import parse_documents  # noqa: E402
from ledgerproof.parsers.loader import load_inputs  # noqa: E402


@pytest.fixture(scope="module")
def samples(tmp_path_factory):
    root = tmp_path_factory.mktemp("samples")
    generate_samples.main(root)
    return root


@pytest.fixture(scope="module")
def inputs(samples):
    return load_inputs(samples / "november_close")


def test_statement(inputs, samples):
    st = inputs.statement
    assert st is not None and len(st.transactions) == 15
    assert [t.id for t in st.transactions] == [f"TX{i:03d}" for i in range(1, 16)]
    assert st.opening_balance == Decimal("2450000.00")
    assert st.opening_balance + sum(t.amount for t in st.transactions) == st.closing_balance - Decimal("-5000.00")
    gt = json.loads((samples / "november_close" / "ground_truth.json").read_text(encoding="utf-8"))
    assert Decimal(gt["closing"]) == st.closing_balance
    t2 = st.transactions[1]
    assert t2.amount == Decimal("-22950.00") and t2.original_amount == Decimal("45.00")
    assert t2.original_currency == "USD" and t2.date == date(2026, 11, 3)
    assert st.transactions[0].amount == Decimal("450000.00")
    assert "line" in st.transactions[0].evidence.locator


def test_quarantine(inputs):
    reasons = {(q.file, q.reason) for q in inputs.quarantine}
    assert any("date" in r for f, r in reasons if f.endswith(".csv"))
    assert any(f.endswith("corrupted_scan.pdf") for f, _ in reasons)
    assert len(inputs.quarantine) == 2
    bad = next(x for x in inputs.quarantine if x.file.endswith(".csv"))
    assert "-5 000,00" in bad.raw and bad.locator.startswith("line ")


def test_documents(inputs):
    docs = {d.id: d for d in inputs.documents}
    assert len(docs) == 12
    assert docs["INV-101"].amount == Decimal("900000.00") and docs["INV-101"].currency == "KZT"
    assert docs["INV-101"].direction == "out" and docs["INV-101"].counterparty == "TOO PrintHub"
    assert docs["FG-8812"].kind == "receipt" and docs["FG-8812"].currency == "USD"
    assert docs["FG-8812"].amount == Decimal("45.00")
    assert docs["KM-3391"].amount == Decimal("118500.00")
    assert docs["INV-202"].direction == "in" and docs["INV-202"].counterparty == "Arman Karimov"
    assert docs["INV-201"].counterparty == "TOO Alma Retail"
    assert docs["EUINKZ26-1187"].date == date(2026, 11, 6)
    assert docs["INV-101"].evidence.locator == "page 1" and "Total" in docs["INV-101"].evidence.quote


def test_new_rows(inputs, samples):
    st = inputs.statement
    assert st.transactions[4].description == "AWS EMEA aws.amazon.com"
    assert st.transactions[14].amount == Decimal("244925.00") and st.transactions[14].original_amount == Decimal("500.00")
    inv = {d.id: d for d in inputs.documents}["INV-204"]
    assert inv.direction == "in" and inv.currency == "USD" and inv.counterparty == "Acme Labs LLC"
    gt = json.loads((samples / "november_close" / "ground_truth.json").read_text(encoding="utf-8"))
    assert gt["expected_balance_diff"] == "-5000.00" and gt["diff_explained_by_quarantine"] is True


def test_adjustment_and_emails(inputs):
    adj = [a for a in inputs.adjustments if a.doc_number == "INV-104"]
    assert len(adj) == 1 and adj[0].new_amount == Decimal("350000") and adj[0].currency == "KZT"
    assert "INV-104" in adj[0].evidence.quote
    assert len(inputs.adjustments) == 1  # printhub / karimov must not create false adjustments
    assert len(inputs.emails) == 6


def test_fx(inputs):
    r = inputs.fx_rates
    assert rate_on(r, date(2026, 11, 3), "USD") == Decimal("500.00")
    assert rate_on(r, date(2026, 11, 7), "USD") == Decimal("502.00")
    assert rate_on(r, date(2026, 11, 30), "USD") == Decimal("505.00")
    assert rate_on(r, date(2026, 12, 5), "USD") == Decimal("505.00")  # earlier fallback


def test_edge_cases(samples):
    edge = samples / "edge_cases"
    st, q = parse_statement(edge / "empty.csv")
    assert st is None and q
    st, q = parse_statement(edge / "swapped_columns.csv")
    assert st and len(st.transactions) == 3 and not q
    t = st.transactions[0]
    assert (t.amount, t.date, t.description, t.currency) == (
        Decimal("-1500.50"), date(2026, 11, 3), "Coffee shop", "USD")
    st, q = parse_statement(edge / "duplicate_header.csv")
    assert st and len(st.transactions) == 2 and not q
    st, q = parse_statement(edge / "bad_currency.csv")
    assert len(q) == 1 and "currency" in q[0].reason and (st is None or not st.transactions)
    docs, q = parse_documents(edge)
    assert docs == [] and len(q) == 1
    inp = load_inputs(edge)
    assert inp.quarantine
    load_inputs(samples / "does_not_exist")
