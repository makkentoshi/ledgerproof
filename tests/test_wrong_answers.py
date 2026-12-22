"""Cases where a close used to look right and was wrong. Each rule is checked from both sides: the wrong answer is
gone, and the ordinary document next to it still works."""
from datetime import date
from decimal import Decimal as D

import pytest

from ledgerproof.agent import has_credentials
from ledgerproof.cli import close_month
from ledgerproof.engine import is_internal, is_tax, names_match, other_document_named, sender_matches
from ledgerproof.models import Document, Evidence, Transaction
from ledgerproof.parsers.common import parse_amount
from ledgerproof.parsers.emails import doubt_about
from ledgerproof.parsers.invoices import find_total

HEAD = "Дата;Описание;Сумма;Валюта"
OTHER = ("INV-990", "Office Mart", "7 777,77")


def tx(text, amount="-1000"):
    return Transaction("TX001", date(2026, 11, 15), text, D(amount), "KZT", Evidence("b.csv", "line 1", text))


def doc(vendor):
    return Document("INV-1", "invoice", vendor, "INV-1", date(2026, 11, 10), D("1"), "KZT", Evidence("a", "b", "c"), vendor)


def close(root, rows, docs=(), mails=(), opening="100 000,00", closing=None, second=None, head=HEAD):
    edge = lambda label, v: [f"{label};;{v};"] if v else []  # noqa: E731
    (root / "bank.csv").write_text("\n".join([*edge("Входящий остаток", opening), head, *rows, *edge("Исходящий остаток", closing)]), encoding="utf-8")
    if second:
        (root / "halyk.csv").write_text("\n".join([HEAD, *second]), encoding="utf-8")
    (root / "invoices").mkdir()
    (root / "emails").mkdir()
    for n, (number, vendor, total) in enumerate([*docs, OTHER]):
        (root / "invoices" / f"{n}.txt").write_text(f"Invoice No: {number}\nDate: 2026-11-10\nVendor: {vendor}\nBill to: Studio Nomad\nTotal: {total} KZT\n",
                                                    encoding="utf-8")
    for n, (sender, body) in enumerate(mails):
        (root / "emails" / f"{n}.eml").write_text(f"From: {sender}\nSubject: x\nContent-Type: text/plain; charset=utf-8\n\n{body}\n", encoding="utf-8")
    return close_month(root, offline=True, quiet=True)


def statuses(r):
    return [t.status for t in r.inputs.statement.transactions]


# ---------------------------------------------------------------- who wrote the email
@pytest.mark.parametrize("sender,vendor,ok", [
    ("billing@almaprint.kz", "TOO Alma Print", True), ("x@pay.almaprint.com.kz", "TOO Alma Print", True),
    ("sales@qazaqpack.kz", "TOO Qazaq Packaging", True), ("aws-billing@amazon.com", "Amazon Web Services EMEA SARL", True),
    ("info@stroyservice.kz", "ТОО «Строй Сервис»", True), ("serikov@mail.kz", "ИП Сериков А.", True),
    ("arman.karimov@gmail.com", "Arman Karimov", True),
    ("almaprint@evil.example", "TOO Alma Print", False), ("blueprinter@evil.example", "TOO Alma Print", False),
    ("x@almaprint.evil.example", "TOO Alma Print", False), ("x@almaprint-billing.example", "TOO Alma Print", False),
    ("alma.print@gmail.com", "TOO Alma Print", False), ("karimov@gmail.com", "Arman Karimov", False),
    ("Alma Print", "TOO Alma Print", False), ('"Alma Print" <x@evil.example>', "TOO Alma Print", False)])
def test_sender_is_recognised_by_domain(sender, vendor, ok):
    assert sender_matches(sender, doc(vendor)) is ok


@pytest.mark.parametrize("sender,status", [("billing@almaprint.kz", "matched"), ("blueprinter@evil.example", "missing_document")])
def test_only_the_supplier_can_lower_its_invoice(tmp_path, sender, status):
    r = close(tmp_path, ["15.11.2026;Alma Print INV-104;-60 000,00;KZT"], [("INV-104", "Alma Print", "90 000,00")], [(sender, "INV-104 reduced to 60 000 KZT")])
    assert statuses(r) == [status]


@pytest.mark.parametrize("text,clear", [
    ("INV-104 reduced to 60 000 KZT after the agreed discount.", True), ("As requested, INV-104 is lowered to 60 000 KZT.", True),
    ("Сумма по счёту INV-104 снижена до 60 000 KZT.", True), ("С учётом скидки счёт INV-104 уменьшен до 60 000 KZT.", True),
    ("По INV-104 возможна скидка до 60 000 KZT.", False), ("We do not agree that INV-104 is reduced to 60 000 KZT.", False),
    ("Просим снизить INV-104 до 60 000 KZT.", False), ("Can INV-104 be reduced to 60 000 KZT?", False),
    ("INV-104 can't be reduced to 60 000 KZT.", False), ("Оплатите INV-104 до 60 000 KZT.", False)])
def test_only_a_finished_agreement_changes_an_amount(text, clear):
    assert (doubt_about(text) == "") is clear


def test_a_doubtful_discount_is_shown_to_a_person(tmp_path):
    r = close(tmp_path, ["15.11.2026;Alma Print INV-104;-60 000,00;KZT"], [("INV-104", "Alma Print", "90 000,00")],
              [("billing@almaprint.kz", "По INV-104 возможна скидка до 60 000 KZT.")])
    assert statuses(r) == ["missing_document"] and any("please confirm" in i.message for i in r.issues)


# ---------------------------------------------------------------- statement
def test_payment_purpose_is_not_a_balance_row(tmp_path):
    r = close(tmp_path, ["15.11.2026;Closing balance of INV-77 Alma;-50 000,00;KZT", "16.11.2026;ok;-1 000,00;KZT",
                         "17.11.2026;Closing balance;-2 000,00;KZT"], closing="47 000,00")
    assert len(statuses(r)) == 3 and r.balance_state == "verified"


def test_dated_balance_rows_of_a_bank_export_still_work(tmp_path):
    r = close(tmp_path, ["01.11.2026;Входящий остаток на 01.11.2026;100 000,00;KZT", "15.11.2026;ok;-1 000,00;KZT",
                         "30.11.2026;Исходящий остаток (KZT);99 000,00;KZT"], opening=None)
    assert len(statuses(r)) == 1 and r.balance_state == "verified"


@pytest.mark.parametrize("sep", [";", ","])
def test_unread_rows_that_cancel_out_are_not_a_green_balance(tmp_path, sep):
    rows = [x.replace(";", sep) for x in ("32.11.2026;a;-5000.00;KZT", "33.11.2026;b;5000.00;KZT", "15.11.2026;c;-1000.00;KZT")]
    head = HEAD.replace(";", sep)
    (tmp_path / "bank.csv").write_text("\n".join([head, sep.join(["Входящий остаток", "", "100000.00", ""]), *rows,
                                                  sep.join(["Исходящий остаток", "", "99000.00", ""])]), encoding="utf-8")
    r = close_month(tmp_path, offline=True, quiet=True)
    assert r.balance_diff == 0 and r.balance_state == "explained" and any("cancel each other out" in i.message for i in r.issues)


# ---------------------------------------------------------------- amounts and totals
@pytest.mark.parametrize("text,value", [("1,500", "1500"), ("12.500", "12500"), ("1,50", "1.50"), ("0,500", "0.500"), ("1234,567", "1234.567"),
                                        ("1.234.567", "1234567"), ("1,234.50", "1234.50"), ("-1 450 000,00", "-1450000.00")])
def test_amounts(text, value):
    assert parse_amount(text) == D(value)


def test_a_date_is_not_an_amount_and_a_rate_keeps_three_decimals():
    with pytest.raises(ValueError):
        parse_amount("05.12.2026")
    assert parse_amount("502.125", machine=True) == D("502.125")


@pytest.mark.parametrize("text,value", [
    ("Итого: 100 000,00 KZT\nНДС 12%: 12 000,00 KZT\nИтого к оплате: 112 000,00 KZT", "112000"),
    ("Итого: 100 000,00 тг\nНДС 12 000,00 тг\nВсего: 112 000,00 тг", "112000"),
    ("Total: 100.00 USD\nDiscount: -10.00 USD\nPaid: 40.00 USD\nAmount due: 50.00 USD", "50"),
    ("Итого: 112 000,00 KZT\nв т.ч. НДС: 12 000,00 KZT\nК оплате: 112 000,00 KZT", "112000"), ("Total: 5 000,00 KZT", "5000"),
    ("Total: 180000.00 KZT\nTotal: 90000.00 KZT", None), ("Amount due: 180000.00 KZT\nTotal: 90000.00 KZT", None),
    ("Total: 100.00 USD\nTotal: 50 000,00 KZT", None)])
def test_which_total_is_paid(text, value):
    _, amount, problem = find_total(text)
    assert (amount == D(value) and not problem) if value else problem


# ---------------------------------------------------------------- who is paid
@pytest.mark.parametrize("text,name,ok", [
    ("ИП Ахметов Данияр", "ИП Ахметов Айдар", False), ("ИП Ахметов Д.", "ИП Ахметов Айдар", False), ("ИП Ахметов Д.", "ИП Ахметов А.", False),
    ("TOO Digital Hub", "Digital Ocean", False), ("Kaspi Pay Кофейня Бодрость", "Kaspi Travel", False),
    ("ИП Ахметов А. Аренда офиса", "ИП Ахметов Айдар", True), ("ИП Сериков А. Аренда", "IP Serikov A.", True), ("KASPI* TECHNODOM", "Technodom", True),
    ("AWS EMEA aws.amazon.com", "Amazon Web Services EMEA SARL", True), ("GOOGLE *WORKSPACE", "Google Workspace", True),
    ('ТОО "Alma Retail" Оплата по счету INV-201', "TOO Alma Retail", True), ("MECHTA.KZ ALMATY", "Mechta Plus LLP", True)])
def test_counterparty_names(text, name, ok):
    assert names_match(text, name) is ok


@pytest.mark.parametrize("text,tax", [("ОПВ за ноябрь", True), ("ИПН по упрощенной декларации КБК 101202", True), ("УГД — ИПН и СО за 2 полугодие (КНП 911)", True),
                                      ("ТОО БухСервис консультация по ИПН и ОПВ", False), ("ИП Ким бухгалтерские услуги, расчет ИПН", False)])
def test_tax_payments(text, tax):
    assert is_tax(tx(text)) is tax


def test_brown_accounting_is_not_the_own_account():
    assert not is_internal(tx("Brown Accounting LLP")) and is_internal(tx("Transfer to own account"))


@pytest.mark.parametrize("out,into,status", [
    ("Перевод ТОО Альфа за услуги", "Перевод от ИП Бета за дизайн", ["missing_document", "unmatched_income"]),
    ("Перевод между своими счетами", "ТОО Бета оплата по счету 15", ["internal", "unmatched_income"]),
    ("Перевод на карту", "Пополнение с карты", ["internal", "internal"]),
    ("Перевод на свой счет Halyk", "Пополнение", ["internal", "internal"])])
def test_transfers_between_own_accounts(tmp_path, out, into, status):
    assert statuses(close(tmp_path, [f"15.11.2026;{out};-50 000,00;KZT"], second=[f"16.11.2026;{into};50 000,00;KZT"])) == status


def test_another_invoice_number_is_not_a_repeat(tmp_path):
    r = close(tmp_path, ["15.11.2026;Alma Print INV-1101;-50 000,00;KZT", "16.11.2026;Alma Print INV-1102;-50 000,00;KZT",
                         "16.11.2026;Alma Print INV-1101;-50 000,00;KZT"], [("INV-1101", "Alma Print", "50 000,00")])
    assert statuses(r) == ["matched", "missing_document", "duplicate"]
    assert not other_document_named("UBER TRIP 8812", "UBER TRIP 9913")      # terminal codes are not document numbers


# ---------------------------------------------------------------- offline switch
@pytest.mark.parametrize("value,allowed", [("1", False), ("true", False), ("", True), ("0", True)])
def test_offline_variable_wins_over_the_key(monkeypatch, value, allowed):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setenv("LEDGERPROOF_OFFLINE", value)
    assert has_credentials() is allowed
