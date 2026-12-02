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
