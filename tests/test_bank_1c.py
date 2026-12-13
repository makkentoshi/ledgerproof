"""1C exchange statements (1CClientBankExchange): Kazakhstani 2.00 dialect, the original 1.0x standard, dirty files."""
import shutil
from decimal import Decimal as D
from pathlib import Path

import pytest

import app
from ledgerproof.cli import close_month
from ledgerproof.parsers.bank_1c import parse_1c
from ledgerproof.parsers.bank_csv import parse_statement
from ledgerproof.parsers.loader import load_inputs

ROOT = Path(__file__).resolve().parents[1]
OWN = "KZ00000A0000000001"
OTHER = "KZ00000B0000000002"


def doc(number="1", day="08.12.2026", credit="", debit="", payer="ТОО Альфа", payee="ИП Наш", purpose="Оплата по счету INV-1",
        knp="710", payer_acc=None, payee_acc=None, **extra) -> str:
    out = bool(debit)
    lines = ["СекцияДокумент=Выписка", f"ДатаОперации={day}", f"НомерДокумента={number}",
             f"ПлательщикНаименование={payer}", "ПлательщикБИН_ИИН=000000000001",
             f"ПлательщикИИК={payer_acc or (OWN if out else OTHER)}", f"ПолучательНаименование={payee}",
             f"ПолучательИИК={payee_acc or (OTHER if out else OWN)}"]
    lines += [f"СуммаПриход={credit}"] * bool(credit) + [f"СуммаРасход={debit}"] * bool(debit)
    lines += [f"{k}={v}" for k, v in extra.items()]
    return "\n".join(lines + [f"НазначениеПлатежа={purpose}", f"КодНазначенияПлатежа={knp}", "КонецДокумента"])


def balance(opening, came, gone, closing, day="01.12.2026", account=OWN) -> str:
    return "\n".join(["СекцияРасчСчет", f"ДатаНачала={day}", f"РасчСчет={account}", f"НачальныйОстаток={opening}",
                      f"ВсегоПоступило={came}", f"ВсегоСписано={gone}", f"КонечныйОстаток={closing}", "КонецРасчСчет"])


def book(*parts, head=f"РасчСчет={OWN}", end="КонецФайла") -> str:
    return "\n".join(["1CClientBankExchange", "ВерсияФормата=2.00", "Кодировка=Windows", head, *parts, end]) + "\n"


def read(tmp_path, text, enc="cp1251", name="kl_to_1c.txt"):
    p = tmp_path / name
    p.write_bytes(text.replace("\n", "\r\n").encode(enc))
    return parse_statement(p)


# ------------------------------------------------------------------ same month, other format, same close
def _as_1c(st) -> str:
    came = sum((t.amount for t in st.transactions if t.amount > 0), D("0"))
    gone = -sum((t.amount for t in st.transactions if t.amount < 0), D("0"))
    docs = []
    for n, t in enumerate(st.transactions, 1):
        side = {"debit": str(-t.amount)} if t.amount < 0 else {"credit": str(t.amount)}
        docs.append(doc(str(n), f"{t.date:%d.%m.%Y}", payer="", payee="", purpose=t.description, knp="", **side))
    return book(balance(st.opening_balance, came, gone, st.closing_balance), *docs)


@pytest.mark.parametrize("month", ["adversarial_close", "scanned_close", "cases/dup_vs_repeat", "cases/partial_and_group",
                                   "cases/decoy_and_injection"])
def test_the_same_month_in_1c_format_closes_identically(month, tmp_path):
    src, dst = ROOT / "sample_data" / month, tmp_path / "m"
    shutil.copytree(src, dst)
    want = close_month(src, offline=True, quiet=True)
    for p in dst.glob("*.csv"):
        if p.name != "fx_rates.csv":
            p.unlink()
    (dst / "kl_to_1c.txt").write_text(_as_1c(want.inputs.statement), encoding="cp1251")
    got = close_month(dst, offline=True, quiet=True)

    def view(r):
        return ([(t.id, t.date, t.amount, t.status) for t in r.inputs.statement.transactions],
                sorted((m.tx_ids, m.doc_ids, m.kind, m.status) for m in r.matches),
                sorted((i.kind, i.tx_ids, i.doc_ids) for i in r.issues), r.balance_state, r.balance_diff)
    assert view(got) == view(want)


# ------------------------------------------------------------------ dialects
def test_colvir_file_with_a_nested_section(tmp_path):
    """Structure of a real export of a Colvir bank: the payment order sits inside the statement section."""
    nested = "\n".join(["СекцияДокумент=Выписка", "ВидДокумента=ПлатежноеПоручение", "ДатаОперации=08.09.2016",
                        "СуммаПриход=100000.00", "СуммаРасход=0.00", "СекцияДокумент=ПлатежноеПоручение",
                        "НомерДокумента=00001462", "ДатаДокумента=07.09.2016", 'ПлательщикНаименование=ТОО "Магазин"',
                        "ПлательщикБИН_ИИН=999999999999", f"ПлательщикИИК={OTHER}", "ПолучательНаименование=ТОО Наше",
                        f"ПолучательИИК={OWN}", "НазначениеПлатежа=За продукты", "Сумма=100000", "КодНазначениеПлатежа=710",
                        "КонецДокумента"])
    st, q = read(tmp_path, book(balance("4500", "100000.00", "0", "104500.00"), nested), "utf-8-sig")
    assert q == []
    (t,) = st.transactions
    assert (t.amount, str(t.date), t.description) == (D("100000.00"), "2016-09-08", 'ТОО "Магазин" — За продукты (КНП 710)')
    assert (st.opening_balance, st.closing_balance) == (D("4500"), D("104500.00"))
    assert "00001462" in t.evidence.locator and "999999999999" in t.evidence.quote


def test_original_standard_takes_direction_from_our_account(tmp_path):
    ru = lambda n, frm, to: "\n".join(["СекцияДокумент=Платежное поручение", f"Номер={n}", "Дата=05.12.2026", "Сумма=150.50",      # noqa: E731
                                       f"ПлательщикСчет={frm}", "Плательщик1=ООО Ромашка", f"ПолучательСчет={to}", "Получатель1=ООО Лютик",
                                       "НазначениеПлатежа1=Оплата", "НазначениеПлатежа2=по договору 7", "КонецДокумента"])
    own, other = "40702840000000000001", "40702840000000000002"
    st, q = read(tmp_path, book(balance("0", "150.50", "150.50", "0", account=own), ru(1, other, own), ru(2, own, other), head=""))
    assert q == []
    assert [(t.amount, t.description, t.currency) for t in st.transactions] == [
        (D("150.50"), "ООО Ромашка — Оплата по договору 7", "USD"), (D("-150.50"), "ООО Лютик — Оплата по договору 7", "USD")]


@pytest.mark.parametrize("enc", ["cp1251", "utf-8", "utf-8-sig", "utf-16", "cp866"])
def test_encodings_and_upper_case_keys(tmp_path, enc):
    text = book(balance("0", "10", "0", "10"), doc(credit="10", payer="ТОО Альфа"))
    st, q = read(tmp_path, text, enc)
    assert q == [] and st.transactions[0].description.startswith("ТОО Альфа")
    upper = "\n".join(k.upper() + s + v for k, s, v in (ln.partition("=") for ln in text.split("\n")))
    st, q = read(tmp_path, upper, enc)
    assert q == [] and [t.amount for t in st.transactions] == [D("10")]


def test_daily_balance_sections_make_one_statement(tmp_path):
    days = [balance("110", "0", "30", "80", day="02.12.2026"), balance("100", "10", "0", "110", day="01.12.2026")]
    st, q = read(tmp_path, book(*days, doc("1", credit="10"), doc("2", debit="30")))
    assert q == [] and (st.opening_balance, st.closing_balance) == (D("100"), D("80"))
    days[0] = balance("115", "0", "30", "85", day="02.12.2026")
    _, q = read(tmp_path, book(*days, doc("1", credit="10"), doc("2", debit="30")))
    assert any("do not connect" in i.reason for i in q)


def test_reversal_keeps_its_sign_and_currency_comes_from_the_account(tmp_path):
    usd = "KZ00123USD0000000001"
    st, q = read(tmp_path, book(balance("100", "0", "-20", "120", account=usd),
                                doc(debit="-20", payer_acc=usd, payee="ТОО Вернули"), head=f"РасчСчет={usd}"))
    assert q == []
    assert [(t.amount, t.currency) for t in st.transactions] == [(D("20"), "USD")]
    assert st.transactions[0].description.startswith("ТОО Вернули")


# ------------------------------------------------------------------ dirty files: quarantine, never a guess or a crash
@pytest.mark.parametrize("bad, reason", [
    (doc("7", payer_acc=OTHER, payee_acc=OTHER, Сумма="50"), "direction unknown"),
    (doc("7", credit="5", debit="5"), "both СуммаПриход and СуммаРасход"),
    (doc("7", credit="пять"), "bad amount"),
    (doc("7", day="31.02.2026", credit="50"), "invalid date"),
    (doc("7"), "no amount"),
    (doc("7", credit="50") .replace("КонецДокумента", "СуммаПриход=5000000\nКонецДокумента"), "two different values"),
])
def test_unclear_document_goes_to_quarantine(tmp_path, bad, reason):
    st, q = read(tmp_path, book(balance("0", "60", "0", "60"), doc("1", credit="10"), bad))
    assert [t.amount for t in st.transactions] == [D("10")]
    assert any(reason in i.reason and "document 7" in i.locator for i in q)


def test_quarantined_document_explains_the_balance_gap(tmp_path):
    (tmp_path / "kl_to_1c.txt").write_text(book(balance("0", "60", "0", "60"), doc("1", credit="10"),
                                                doc("7", day="31.02.2026", credit="50")), encoding="cp1251")
    r = close_month(tmp_path, offline=True, quiet=True)
    assert (r.balance_state, r.balance_diff) == ("explained", D("-50.00"))


def test_purpose_cannot_forge_fields(tmp_path):
    """The counterparty writes the purpose: line breaks in it must not change the sum."""
    evil = doc("7", credit="50", purpose="оплата\nСуммаПриход=999\nещё текст")
    st, q = read(tmp_path, book(balance("0", "50", "0", "50"), evil))
    assert st.transactions == [] and any("two different values" in i.reason for i in q)
    st, q = read(tmp_path, book(balance("0", "50", "0", "50"), doc("7", credit="50", purpose="оплата за\nуслуги связи")))
    assert q == [] and "оплата за услуги связи" in st.transactions[0].description


def test_missing_documents_and_cut_files_are_reported(tmp_path):
    full = book(balance("0", "60", "0", "60"), doc("1", credit="10"), doc("2", credit="50"))
    _, q = read(tmp_path, full.replace(doc("2", credit="50") + "\n", ""))
    assert any("ВсегоПоступило is 60" in i.reason for i in q)
    _, q = read(tmp_path, full[: full.index("КодНазначенияПлатежа", full.index("НомерДокумента=2"))])
    assert any("cut off" in i.reason for i in q)


def test_two_accounts_in_one_file_are_refused(tmp_path):
    st, q = read(tmp_path, book(balance("0", "0", "0", "0"), balance("0", "0", "0", "0", account=OTHER)))
    assert st is None and "different accounts" in q[0].reason


@pytest.mark.parametrize("data", [b"", b"1CClientBankExchange", b"1CClientBankExchange\n" + b"\xff\x00=\x01\n" * 50,
                                  "1CClientBankExchange\nСекцияДокумент=\nКонецДокумента\n=\n==\n".encode("cp1251")])
def test_garbage_never_crashes(tmp_path, data):
    p = tmp_path / "x.txt"
    p.write_bytes(data)
    st, q = parse_1c(p)
    assert q and (st is None or st.transactions == [])


# ------------------------------------------------------------------ loading
def test_only_1c_text_files_count_as_statements(tmp_path):
    (tmp_path / "notes.txt").write_text("купить кофе", encoding="utf-8")
    (tmp_path / "private_names.txt").write_text("Альфа", encoding="utf-8")
    assert load_inputs(tmp_path).statement is None and app.validate_folder(tmp_path) == "err_no_csv"
    (tmp_path / "kl_to_1c.txt").write_text(book(balance("0", "10", "0", "10"), doc(credit="10")), encoding="cp1251")
    assert app.validate_folder(tmp_path) is None
    assert [s.file for s in load_inputs(tmp_path).statements] == ["kl_to_1c.txt"]


def test_same_statement_in_two_formats_is_counted_once(tmp_path):
    src = ROOT / "sample_data" / "adversarial_close"
    shutil.copytree(src, tmp_path / "m")
    st = load_inputs(src).statement
    (tmp_path / "m" / "kl_to_1c.txt").write_text(_as_1c(st), encoding="cp1251")
    inp = load_inputs(tmp_path / "m")
    assert len(inp.statements) == 1 and len(inp.statement.transactions) == len(st.transactions)
    assert any("same statement as" in i.reason for i in inp.quarantine)


def test_upload_routes_1c_to_statements_and_text_invoices_to_documents():
    class Up:
        def __init__(self, name, text):
            self.name, self._t = name, text

        def getvalue(self):
            return self._t.encode("cp1251")
    folder, seen = app.build_folder_from_uploads([
        Up("kl_to_1c.txt", book(balance("0", "10", "0", "10"), doc(credit="10"))), Up("invoice.txt", "Invoice INV-1")])
    assert seen["statements"] == ["kl_to_1c.txt"]
    assert (folder / "kl_to_1c.txt").is_file() and (folder / "invoices" / "invoice.txt").is_file()
