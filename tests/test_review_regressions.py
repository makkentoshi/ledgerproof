"""Regressions from the final pre-freeze review."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ledgerproof.cli import close_month  # noqa: E402

HEAD = "Дата;Описание;Сумма;Валюта\n"


def _write(p: Path, rows: str, opening="100000,00", closing=None):
    p.write_text(HEAD + f"Входящий остаток;;{opening};KZT\n" + rows
                 + (f"Исходящий остаток;;{closing};KZT\n" if closing else ""), encoding="utf-8")


def test_supplier_payment_is_not_an_own_transfer(tmp_path):
    _write(tmp_path / "a_kaspi.csv", "01.12.2026;Перевод ТОО Альфа Сервис за услуги по договору 15;-50 000,00;KZT\n",
           closing="50000,00")
    _write(tmp_path / "b_halyk.csv", "02.12.2026;ИП Иванов оплата за дизайн;50 000,00;KZT\n", closing="150000,00")
    res = close_month(tmp_path, offline=True, quiet=True)
    statuses = {t.status for t in res.inputs.statement.transactions}
    assert "internal" not in statuses
    assert {"missing_document", "unmatched_income"} <= statuses


def test_own_transfer_is_still_matched(tmp_path):
    _write(tmp_path / "a_kaspi.csv", "01.12.2026;Перевод на свою карту Halyk Bank;-50 000,00;KZT\n", closing="50000,00")
    _write(tmp_path / "b_halyk.csv", "01.12.2026;Пополнение с карты Kaspi;50 000,00;KZT\n", closing="150000,00")
    res = close_month(tmp_path, offline=True, quiet=True)
    assert all(t.status == "internal" for t in res.inputs.statement.transactions)


def test_empty_trace_file_does_not_crash(tmp_path):
    _write(tmp_path / "s.csv", "01.12.2026;YANDEX.GO;-4 500,00;KZT\n", closing="95500,00")
    (tmp_path / "cached_trace.json").write_text("{not json", encoding="utf-8")
    res = close_month(tmp_path, offline=True, quiet=True)
    assert res.inputs.statement.transactions[0].status == "missing_document"


def test_common_invoice_layout_matches(tmp_path):
    """Judge probe: 'INVOICE INV-77 / Supplier: ACME LLC / Total: 12500.00 KZT' must match the bank line."""
    from fpdf import FPDF
    (tmp_path / "bank.csv").write_text("Date,Description,Amount,Currency\n"
                                       "2026-11-03,ACME LLC invoice INV-77,-12500.00,KZT\n"
                                       "2026-11-05,Coffee,-900.00,KZT\n", encoding="utf-8")
    (tmp_path / "invoices").mkdir()
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    for line in ("INVOICE INV-77", "Supplier: ACME LLC", "Date: 2026-11-01", "Total: 12500.00 KZT"):
        pdf.cell(0, 10, line, new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(tmp_path / "invoices" / "inv77.pdf"))
    res = close_month(tmp_path, offline=True, quiet=True)
    tx = {t.id: t for t in res.inputs.statement.transactions}
    assert tx["TX001"].status == "matched"
    assert res.inputs.documents[0].vendor == "ACME LLC" and res.inputs.documents[0].number == "INV-77"


def test_russian_invoice_layout_and_tenge_symbol(tmp_path):
    from ledgerproof.parsers import invoices
    t = "Счет на оплату № 45\nПоставщик: ТОО Альфа\nПокупатель: ИП Иванов\nДата: 01.11.2026\nИтого к оплате: 12 500,00 ₸"
    assert invoices.TOTAL_ALT_RE.search(t).group(1).strip() == "12 500,00"
    assert invoices.NUM_ALT_RE.search(t).group(2) == "45"
    assert invoices.VENDOR_RE.search(t).group(1) == "ТОО Альфа"
