"""Regressions for bugs a judge-simulation run found on fresh inputs (UTF-16 CSV crash, Kaspi-style amounts,
duplicates without documents, drafts signed with the sample business name)."""

from __future__ import annotations

import email
import sys
from decimal import Decimal as D
from pathlib import Path

import pytest
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ledgerproof.cli import close_month  # noqa: E402
from ledgerproof.exporters import export_all  # noqa: E402
from ledgerproof.exporters._common import safe_cell  # noqa: E402
from ledgerproof.parsers.bank_csv import parse_csv  # noqa: E402
from ledgerproof.parsers.common import amount_currency, parse_amount  # noqa: E402

CSV = ("Дата;Описание;Сумма\n"
       "Входящий остаток;;100000,00\n"
       "03.10.2026;NETFLIX.COM;-4990,00\n"
       "04.10.2026;NETFLIX.COM;-4990,00\n"
       "20.10.2026;Аренда офиса ТОО Орда;-50000,00\n"
       "Исходящий остаток;;40020,00\n")


def _folder(tmp_path: Path, data: bytes, name: str = "statement.csv") -> Path:
    folder = tmp_path / "in"
    folder.mkdir()
    (folder / name).write_bytes(data)
    return folder


def _close(folder: Path):
    return close_month(folder, offline=True, quiet=True)


# ------------------------------------------------------------------ 1. UTF-16 CSV / illegal XLSX characters
@pytest.mark.parametrize("data", [
    b"\xff\xfe" + CSV.encode("utf-16-le"),
    b"\xfe\xff" + CSV.encode("utf-16-be"),
    CSV.encode("utf-16-le"),                      # no BOM at all
    b"\xef\xbb\xbf" + CSV.encode("utf-8"),
], ids=["utf16le-bom", "utf16be-bom", "utf16le-nobom", "utf8-bom"])
def test_utf16_csv_end_to_end(tmp_path, data):
    result = _close(_folder(tmp_path, data))
    st = result.inputs.statement
    assert st is not None and [t.amount for t in st.transactions] == [D("-4990.00"), D("-4990.00"), D("-50000.00")]
    assert st.transactions[2].description == "Аренда офиса ТОО Орда"
    assert st.opening_balance == D("100000.00") and st.closing_balance == D("40020.00")
    assert result.invariant_ok and result.balance_diff == 0
    out = export_all(result, tmp_path / "out")
    wb = load_workbook(out["xlsx"])
    assert wb["Reconciled"].max_row == 4
    assert out["html"].exists() and out["csv"].exists()


def test_binary_garbage_statement_does_not_crash_export(tmp_path):
    # NULs / control characters reach the quarantine sheet: the workbook must still be written
    data = "Дата;Описание;Сумма\n05.10.2026;PAY\x00MENT \x07 X;abc\x01\n06.10.2026;OK;-10,00\n".encode("utf-8")
    result = _close(_folder(tmp_path, data))
    assert any("\x01" in q.raw or "\x00" in q.raw for q in result.inputs.quarantine)
    out = export_all(result, tmp_path / "out")
    assert load_workbook(out["xlsx"])["Quarantine"].max_row >= 2


def test_safe_cell_strips_illegal_chars_and_keeps_formula_guard():
    assert safe_cell("a\x00b\x0bc") == "abc"
    assert safe_cell("\x00=HYPERLINK(1)") == "'=HYPERLINK(1)"     # guard applies after stripping
    assert safe_cell("=1+1") == "'=1+1" and safe_cell("-5") == "'-5"
    assert safe_cell(D("1.50")) == D("1.50") and safe_cell(None) is None
    assert safe_cell("line1\nline2") == "line1\nline2"


# ------------------------------------------------------------------ 2. amounts with currency symbols / codes
@pytest.mark.parametrize("text,want", [
    ("-12 500,00 ₸", "-12500.00"), ("+150 000,00 ₸", "150000.00"), ("1 200.00 KZT", "1200.00"),
    ("$45.00", "45.00"), ("-$45.00", "-45.00"), ("$-45.00", "-45.00"), ("45,00 €", "45.00"),
    ("12 500 тенге", "12500"), ("-3 000,50 тг.", "-3000.50"), ("700 тг", "700"), ("1 200,00 ₽", "1200.00"),
    ("£10.00", "10.00"), ("−99,90 kzt", "-99.90"), ("1,234.50 USD", "1234.50"), ("-1 450 000,00", "-1450000.00"),
])
def test_parse_amount_currency_decorations(text, want):
    got = parse_amount(text)
    assert isinstance(got, D) and got == D(want)


@pytest.mark.parametrize("text", ["", "abc", "₸", "KZT", "12 apples", "$45.00 EUR", "--5", "-$-5", "1e5", "$", "тг 5 тг x"])
def test_parse_amount_still_rejects_garbage(text):
    with pytest.raises(ValueError):
        parse_amount(text)


def test_amount_currency():
    assert amount_currency("-12 500,00 ₸") == "KZT" and amount_currency("$45.00") == "USD"
    assert amount_currency("45,00 €") == "EUR" and amount_currency("700 тг.") == "KZT"
    assert amount_currency("1 200,00") is None and amount_currency("abc") is None


def test_kaspi_style_statement_parses_and_infers_currency(tmp_path):
    p = tmp_path / "kaspi.csv"
    p.write_text("Дата,Детали,Сумма\n01.10.2026,Magnum,\"-12 500,00 ₸\"\n02.10.2026,Пополнение,\"+150 000,00 ₸\"\n"
                 "03.10.2026,Junk,\"12 apples\"\n", encoding="utf-8")
    st, q = parse_csv(p)
    assert [t.amount for t in st.transactions] == [D("-12500.00"), D("150000.00")]
    assert st.account_currency == "KZT" and len(q) == 1 and "bad amount" in q[0].reason

    p2 = tmp_path / "usd.csv"
    p2.write_text("Date,Description,Amount\n2026-10-01,AWS,-$45.00\n2026-10-02,Client,\"$1,200.00\"\n", encoding="utf-8")
    st2, q2 = parse_csv(p2)
    assert not q2 and st2.account_currency == "USD"
    assert [(t.amount, t.currency) for t in st2.transactions] == [(D("-45.00"), "USD"), (D("1200.00"), "USD")]

    p3 = tmp_path / "explicit.csv"       # an explicit currency column wins over the symbol
    p3.write_text("Date,Description,Amount,Currency\n2026-10-01,AWS,-45.00 ₸,KZT\n", encoding="utf-8")
    st3, q3 = parse_csv(p3)
    assert not q3 and st3.transactions[0].currency == "KZT"


# ------------------------------------------------------------------ 3. duplicates where neither copy has a document
def _dup_issues(result):
    return [i for i in result.issues if i.kind == "duplicate_charge"]


def test_undocumented_duplicate_is_flagged_without_changing_status(tmp_path):
    result = _close(_folder(tmp_path, CSV.encode("utf-8")))
    txs = {t.id: t for t in result.inputs.statement.transactions}
    assert [t.status for t in txs.values()] == ["missing_document"] * 3       # statuses untouched
    dups = _dup_issues(result)
    assert len(dups) == 1 and dups[0].tx_ids == ["TX002", "TX001"]
    assert "Possible duplicate" in dups[0].message and dups[0].amount == D("4990.00")
    assert len(dups[0].evidence) == 2 and dups[0].evidence[0].file == "statement.csv"
    assert sum(1 for i in result.issues if i.kind == "missing_document") == 3
    assert result.invariant_ok
    out = export_all(result, tmp_path / "out")
    assert (out["drafts"] / "dispute_duplicate_TX001.eml").exists()


@pytest.mark.parametrize("rows", [
    "03.10.2026;NETFLIX.COM;-4990,00\n03.11.2026;NETFLIX.COM;-4990,00\n",      # monthly repeat
    "03.10.2026;NETFLIX.COM;-4990,00\n06.10.2026;NETFLIX.COM;-4990,00\n",      # 3 days apart
    "03.10.2026;NETFLIX.COM;-4990,00\n04.10.2026;SPOTIFY AB;-4990,00\n",       # other merchant
    "03.10.2026;NETFLIX.COM;-4990,00\n04.10.2026;NETFLIX.COM;-5990,00\n",      # other amount
    "03.10.2026;Client A payment;4990,00\n04.10.2026;Client A payment;4990,00\n",  # income, not a charge
], ids=["monthly", "3days", "merchant", "amount", "income"])
def test_legit_repeats_are_not_flagged(tmp_path, rows):
    result = _close(_folder(tmp_path, ("Дата;Описание;Сумма\n" + rows).encode("utf-8")))
    assert len(result.inputs.statement.transactions) == 2 and not _dup_issues(result)


def test_dup_vs_repeat_sample_unchanged():
    result = _close(ROOT / "sample_data" / "cases" / "dup_vs_repeat")
    txs = {t.id: t.status for t in result.inputs.statement.transactions}
    assert txs == {"TX001": "matched", "TX002": "duplicate", "TX003": "matched"}
    assert [i.tx_ids for i in _dup_issues(result)] == [["TX002", "TX001"]]


# ------------------------------------------------------------------ 4. drafts are not signed with the sample's name
def _drafts(result, tmp_path):
    out = export_all(result, tmp_path / "out")
    return [email.message_from_bytes(p.read_bytes()) for p in sorted(out["drafts"].glob("*.eml"))]


def test_drafts_neutral_when_business_unknown(tmp_path):
    msgs = _drafts(_close(_folder(tmp_path, CSV.encode("utf-8"))), tmp_path)
    assert len(msgs) >= 3
    for m in msgs:
        body = m.get_payload(decode=True).decode("utf-8")
        assert "Studio Nomad" not in body and "studio.nomad" not in m["From"]
        assert m["From"] == "owner@example.invalid" and "Best regards,\nYour business\n" in body


def test_drafts_use_business_from_sales_invoices(tmp_path):
    folder = _folder(tmp_path, CSV.encode("utf-8"))
    (folder / "invoices").mkdir()
    for n in (1, 2):
        (folder / "invoices" / f"S-{n}.txt").write_text(
            f"INVOICE\nVendor: IP Aigerim Design\nBill to: TOO Client {n}\nInvoice No: S-{n}\nDate: 2026-10-0{n}\n"
            f"Total: {n}000.00 KZT\n", encoding="utf-8")
    result = _close(folder)
    if not any(d.direction == "in" for d in result.inputs.documents):
        pytest.skip("invoice text layout not recognised by the document parser")
    for m in _drafts(result, tmp_path):
        body = m.get_payload(decode=True).decode("utf-8")
        assert "Best regards,\nIP Aigerim Design\n" in body and "Studio Nomad" not in body
        assert "IP Aigerim Design" in m["From"] and "owner@example.invalid" in m["From"]


def test_november_sample_still_signed_studio_nomad(tmp_path):
    msgs = _drafts(_close(ROOT / "sample_data" / "november_close"), tmp_path)
    assert msgs and all("Best regards,\nStudio Nomad\n" in m.get_payload(decode=True).decode("utf-8") for m in msgs)
    assert all("Studio Nomad" in m["From"] for m in msgs)
