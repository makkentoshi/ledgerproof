"""Kazakhstan bank export formats: .xlsx with metadata rows, Приход/Расход, header-area balances."""
import json
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from openpyxl import Workbook

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import generate_samples  # noqa: E402
from ledgerproof.parsers.bank_csv import parse_statement  # noqa: E402
from ledgerproof.parsers.loader import load_inputs  # noqa: E402


@pytest.fixture(scope="module")
def samples(tmp_path_factory):
    root = tmp_path_factory.mktemp("kz")
    generate_samples.main(root)
    return root


def _book(path, rows, title="Statement"):
    wb = Workbook()
    ws = wb.active
    ws.title = title
    for r in rows:
        ws.append(r)
    wb.save(str(path))
    return path


def test_xlsx_metadata_rows_credit_debit_and_balances(tmp_path):
    rows = [["Выписка"], ["Валюта счета: USD"], [], ["Остаток на начало периода", None, 1000.50],
            ["Остаток на конец периода: 1 200,25"], [],
            ["Дата операции", "Контрагент", "КНП", "Назначение платежа", "Приход", "Расход"],
            [datetime(2026, 12, 3, 10, 0), "ТОО Ромашка", 710, "Оплата по счету INV-1", 500.25, None],
            ["04.12.2026 14:32:10", "ИП Иванов", None, "Аренда", None, 300.0],
            ["05.12.2026", "КГД", 911, "ИПН", "-", "1 000,00"],
            ["Итого оборотов", None, None, None, 500.25, 1300.0]]
    st, q = parse_statement(_book(tmp_path / "s.xlsx", rows))
    assert not q and st is not None
    assert st.account_currency == "USD"
    assert st.opening_balance == Decimal("1000.50") and st.closing_balance == Decimal("1200.25")
    a, b, c = st.transactions
    assert (a.amount, a.date) == (Decimal("500.25"), date(2026, 12, 3))
    assert (b.amount, b.date) == (Decimal("-300.0"), date(2026, 12, 4))
    assert c.amount == Decimal("-1000.00") and "КНП 911" in c.description
    assert "ТОО Ромашка" in a.description and "INV-1" in a.description
    assert "row" in a.evidence.locator and a.currency == "USD"


def test_header_found_late_but_not_after_25_rows(tmp_path):
    ok = [[f"meta {i}"] for i in range(20)] + [["Дата", "Описание", "Сумма"], ["01.12.2026", "x", "5,00"]]
    st, q = parse_statement(_book(tmp_path / "ok.xlsx", ok))
    assert st and len(st.transactions) == 1
    late = [[f"meta {i}"] for i in range(30)] + [["Дата", "Описание", "Сумма"], ["01.12.2026", "x", "5,00"]]
    st, q = parse_statement(_book(tmp_path / "late.xlsx", late))
    assert st is None and "header" in q[0].reason


def test_bad_row_is_quarantined_with_signed_raw(tmp_path):
    rows = [["Дата", "Приход", "Расход", "Назначение платежа"],
            ["01.12.2026", 10, None, "ok"], ["99.99.2026", None, 6500, "bad date"],
            ["02.12.2026", 5, 5, "both"], ["03.12.2026", None, None, "nothing"]]
    st, q = parse_statement(_book(tmp_path / "b.xlsx", rows))
    assert len(st.transactions) == 1 and len(q) == 3
    assert "date" in q[0].reason and q[0].raw.split("\t")[1] == "-6500"
    assert "both" in q[1].reason


def test_unreadable_and_unknown_layout_never_crash(tmp_path):
    (tmp_path / "junk.xlsx").write_bytes(b"not a zip at all")
    st, q = parse_statement(tmp_path / "junk.xlsx")
    assert st is None and "unreadable" in q[0].reason
    st, q = parse_statement(_book(tmp_path / "u.xlsx", [["foo", "bar"], [1, 2]]))
    assert st is None and "header" in q[0].reason
    (tmp_path / "e.xlsx").write_bytes(b"")
    assert parse_statement(tmp_path / "e.xlsx")[0] is None


def test_loader_picks_xlsx_and_ignores_lock_files(tmp_path):
    _book(tmp_path / "stmt.xlsx", [["Дата", "Описание", "Сумма"], ["01.12.2026", "x", "5,00"]])
    (tmp_path / "~$stmt.xlsx").write_bytes(b"lock")
    inp = load_inputs(tmp_path)
    assert inp.statement and inp.statement.file == "stmt.xlsx"
    assert not any(q.file.startswith("~$") for q in inp.quarantine)


def test_december_loads(samples):
    d = samples / "december_close"
    inp = load_inputs(d)
    gt = json.loads((d / "ground_truth.json").read_text(encoding="utf-8"))
    st = inp.statement
    assert st and len(st.transactions) == 17 and st.account_currency == "KZT"
    assert st.opening_balance == Decimal(gt["opening"]) and st.closing_balance == Decimal(gt["closing"])
    assert len(inp.quarantine) == 1 and inp.quarantine[0].raw.split("\t")[1] == "-6500"
    t1 = st.transactions[0]
    assert t1.original_amount == Decimal("1185") and t1.original_currency == "USD" and t1.amount > 0
    assert st.transactions[1].amount < 0 and "КНП 710" in st.transactions[1].description
    docs = {x.id: x for x in inp.documents}
    assert docs["INV-301"].direction == "in" and docs["SC-2026-118"].direction == "out"   # business inferred
    assert [(a.doc_number, a.new_amount) for a in inp.adjustments] == [("ZH-2026-09", Decimal("90000"))]
    assert sum(t.amount for t in st.transactions) + st.opening_balance - st.closing_balance == Decimal("6500.00")


def test_november_unchanged_by_new_parsers(samples):
    st = load_inputs(samples / "november_close").statement
    assert len(st.transactions) == 15 and st.opening_balance == Decimal("2450000.00")
