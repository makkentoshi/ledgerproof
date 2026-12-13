"""ESF (electronic invoices) and AVR (acts) against payments. XML follows the published v2.esf / v1.awp structure."""
from decimal import Decimal as D
from html import escape

import pytest
from openpyxl import Workbook, load_workbook
from test_bank_1c import balance, book

import app
from ledgerproof.cli import close_month
from ledgerproof.exporters import export_all
from ledgerproof.parsers.closing_docs import is_register_bytes, parse_register, parse_xml, state_of
from ledgerproof.parsers.loader import is_statement_file

ME, ALFA, BETA, GAMMA = "000000000101", "000000000202", "000000000303", "000000000404"
OWN, OTHER = "KZ00000A0000000001", "KZ00000B0000000002"


def esf(reg, total, seller=("ТОО Альфа", ALFA), buyer=("ИП Наш", ME), day="05.12.2026", typ="ORDINARY_INVOICE", related="", num="1",
        cur="KZT", ns="v2.esf"):
    rel = f"<relatedInvoice><registrationNumber>{related}</registrationNumber></relatedInvoice>" if related else ""
    return (f'<v2:invoice xmlns:a="abstractInvoice.esf" xmlns:v2="{ns}"><date>{day}</date><invoiceType>{typ}</invoiceType><num>{num}</num>'
            f"<registrationNumber>{reg}</registrationNumber>{rel}<turnoverDate>{day}</turnoverDate>"
            f"<customers><customer><name>{escape(buyer[0])}</name><tin>{buyer[1]}</tin></customer></customers>"
            f"<productSet><currencyCode>{cur}</currencyCode><totalNdsAmount>1.00</totalNdsAmount><totalPriceWithTax>{total}</totalPriceWithTax>"
            f"</productSet><sellers><seller><name>{escape(seller[0])}</name><tin>{seller[1]}</tin></seller></sellers></v2:invoice>")


def avr(reg, total, seller=("ТОО Альфа", ALFA), buyer=("ИП Наш", ME), day="05.12.2026"):
    return (f'<n:awp xmlns:n="v1.awp"><date>{day}</date><number>7</number><performedDate>{day}</performedDate>'
            f"<registrationNumber>{reg}</registrationNumber><recipients><recipient><tin>{buyer[1]}</tin><name>{escape(buyer[0])}</name></recipient>"
            f"</recipients><senders><sender><tin>{seller[1]}</tin><name>{escape(seller[0])}</name></sender></senders>"
            f"<worksPerformed><currencyCode>KZT</currencyCode><totalSumWithTax>{total}</totalSumWithTax></worksPerformed></n:awp>")


def box(*docs):
    return f'<?xml version="1.0" encoding="UTF-8"?><e:invoiceContainer xmlns:e="esf"><invoiceSet>{"".join(docs)}</invoiceSet></e:invoiceContainer>'


def soap(doc, status, reg="", tag="invoice"):
    return (f"<r><{tag}Info><{'invoiceStatus' if tag == 'invoice' else 'status'}>{status}</{'invoiceStatus' if tag == 'invoice' else 'status'}>"
            f"<registrationNumber>{reg}</registrationNumber><{tag}Body>{escape(doc)}</{tag}Body></{tag}Info></r>")


def pay(n, amount, name="ТОО Альфа", bin_=ALFA, day="08.12.2026", purpose="Оплата по договору"):
    out = D(amount) < 0
    side, me = ("Получатель", "Плательщик") if out else ("Плательщик", "Получатель")
    return "\n".join(["СекцияДокумент=Выписка", f"ДатаОперации={day}", f"НомерДокумента={n}",
                      f"{side}Наименование={name}", f"{side}БИН_ИИН={bin_}", f"{side}ИИК={OTHER}",
                      f"{me}Наименование=ИП Наш", f"{me}БИН_ИИН={ME}", f"{me}ИИК={OWN}",
                      f"{'СуммаРасход' if out else 'СуммаПриход'}={abs(D(amount))}", f"НазначениеПлатежа={purpose}", "КонецДокумента"])


def month(tmp_path, pays, xml=None, files=()):
    tmp_path.mkdir(exist_ok=True)
    amounts = [D(p.split("СуммаРасход=")[1].split("\n")[0]) * -1 if "СуммаРасход=" in p else D(p.split("СуммаПриход=")[1].split("\n")[0])
               for p in pays]
    came, gone = sum(a for a in amounts if a > 0), -sum(a for a in amounts if a < 0)
    (tmp_path / "kl_to_1c.txt").write_text(book(balance("9000000", came, gone, D(9000000) + came - gone), *pays), encoding="cp1251")
    (tmp_path / "esf").mkdir(exist_ok=True)
    if xml:
        (tmp_path / "esf" / "docs.xml").write_text(xml, encoding="utf-8")
    for name, data in files:
        (tmp_path / "esf" / name).write_bytes(data)
    r = close_month(tmp_path, offline=True, quiet=True)
    assert r.balance_state == "verified"
    return r


def states(r):
    return {tuple(c.tx_ids): c.state for c in r.coverage}


# ------------------------------------------------------------------ reading
def test_container_with_invoices_and_an_act():
    docs, q = parse_xml(box(esf("R-1", "112000.00"), esf("R-2", "5", ns="v1.esf"), avr("A-1", "50000")).encode(), "esf/a.xml")
    assert q == [] and [(d.kind, d.reg_number, d.amount, d.state) for d in docs] == [
        ("esf", "R-1", D("112000.00"), "not_stated"), ("esf", "R-2", D("5"), "not_stated"), ("avr", "A-1", D("50000"), "not_stated")]
    assert (docs[0].seller, docs[0].seller_bins, docs[0].buyer_bins, str(docs[0].day)) == ("ТОО Альфа", (ALFA,), (ME,), "2026-12-05")


def test_document_inside_a_soap_answer_takes_its_status():
    body = '<?xml version="1.0" encoding="UTF-8"?>' + esf("", "100")
    (d,), q = parse_xml(soap(body, "REVOKED", "R-9").encode(), "x.xml")
    assert q == [] and (d.reg_number, d.state) == ("R-9", "invalid")


@pytest.mark.parametrize("kind, status, want", [
    ("esf", "DELIVERED", "valid"), ("esf", "Не просмотрен", "valid"), ("esf", "Аннулирован", "invalid"), ("esf", "CANCELED_BY_OGD", "invalid"),
    ("esf", "DRAFT", "invalid"), ("avr", "CONFIRMED", "valid"), ("avr", "Подтверждён", "valid"), ("avr", "NOT_VIEWED", "unsigned"),
    ("avr", "Доставлен", "unsigned"), ("avr", "Расторгнут", "invalid"), ("esf", "", "not_stated"), ("esf", "Что-то новое", "unsigned")])
def test_statuses(kind, status, want):
    assert state_of(kind, status) == want


@pytest.mark.parametrize("data, reason", [
    (b"<a", "unreadable XML"), (b'<!DOCTYPE a [<!ENTITY b "c">]><a>&b;</a>', "DOCTYPE"), (b"<a/>", "no ESF or AVR"),
    ('<!DOCTYPE a [<!ENTITY b "c">]><a/>'.encode("utf-16"), "DOCTYPE"),
    (box(esf("R-1", "")).encode(), "totalPriceWithTax"), (box(esf("R-1", "0")).encode(), "total is 0"), (box(esf("R-1", "abc")).encode(), "bad amount")])
def test_bad_xml_is_quarantined(data, reason):
    docs, q = parse_xml(data, "x.xml")
    assert docs == [] and reason in q[0].reason


def _register(rows, title="Журнал ЭСФ", head=("Рег. номер", "Статус", "Дата выписки", "Дата совершения оборота", "ИИН/БИН поставщика", "Поставщик",
                                              "ИИН/БИН получателя", "Получатель", "Сумма НДС", "Сумма с НДС")):
    wb = Workbook()
    wb.active.append([title])
    wb.active.append(list(head))
    for r in rows:
        wb.active.append(list(r))
    from io import BytesIO
    out = BytesIO()
    wb.save(out)
    return out.getvalue()


def test_excel_register_and_lost_leading_zeros():
    data = _register([("R-1", "Доставлен", "06.12.2026", "05.12.2026", 202000000, "ТОО Альфа", ME, "ИП Наш", 12000, 112000), ("Итого",) + ("",) * 9])
    assert is_register_bytes(data, "r.xlsx")
    docs, q = parse_register(data, "esf/r.xlsx")
    assert docs[0].seller_bins == ("000202000000",) and docs[0].amount == D("112000") and docs[0].state == "valid"
    assert len(docs) == 1


def test_register_next_to_the_statement_is_not_a_statement(tmp_path):
    (tmp_path / "reestr.xlsx").write_bytes(_register([("R-1", "Доставлен", "06.12.2026", "05.12.2026", ALFA, "ТОО Альфа", ME, "ИП Наш", 0, 100000)]))
    assert not is_statement_file(tmp_path / "reestr.xlsx")
    r = month(tmp_path, [pay(1, "-100000")])
    assert states(r) == {("TX001",): "closed"}


def test_old_xls_gets_a_clear_message():
    docs, q = parse_register(b"\xd0\xcf\x11\xe0" + b"\x00" * 50, "esf/r.xls")
    assert docs == [] and "save as .xlsx" in q[0].reason


# ------------------------------------------------------------------ matching
def test_exact_payment_becomes_matched_without_any_invoice(tmp_path):
    r = month(tmp_path, [pay(1, "-112000")], box(esf("R-1", "112000.00")))
    (t,) = r.inputs.statement.transactions
    assert t.status == "matched" and states(r) == {("TX001",): "closed"} and r.issues == []


def test_same_name_but_another_bin_is_another_company(tmp_path):
    r = month(tmp_path, [pay(1, "-112000")], box(esf("R-1", "112000", seller=("ТОО Альфа", GAMMA))))
    assert states(r)[("TX001",)] == "missing" and r.inputs.statement.transactions[0].status == "missing_document"


def test_same_bin_links_although_the_name_differs(tmp_path):
    r = month(tmp_path, [pay(1, "-112000", name="ALFA TRADE KZ")], box(esf("R-1", "112000", seller=("Товарищество Сияние", ALFA))))
    assert states(r) == {("TX001",): "closed"}


def test_act_and_esf_of_one_deal_count_once(tmp_path):
    r = month(tmp_path, [pay(1, "-100000"), pay(2, "-100000", day="20.12.2026")], box(esf("R-1", "100000"), avr("A-1", "100000")))
    assert sorted(states(r).values()) == ["closed", "missing"]


def test_monthly_rent_takes_the_nearest_document(tmp_path):
    r = month(tmp_path, [pay(1, "-100000", day="01.12.2026"), pay(2, "-100000", day="29.12.2026")],
              box(esf("R-B", "100000", day="30.12.2026"), esf("R-A", "100000", day="30.11.2026")))
    assert {c.tx_ids[0]: c.doc_ids for c in r.coverage} == {"TX001": ["ESF R-A"], "TX002": ["ESF R-B"]}


def test_one_payment_for_two_documents_and_two_payments_for_one(tmp_path):
    r = month(tmp_path / "a", [pay(1, "-300000")], box(esf("R-1", "100000"), esf("R-2", "200000")))
    assert states(r) == {("TX001",): "closed"}
    r = month(tmp_path / "b", [pay(1, "-100000"), pay(2, "-200000", day="15.12.2026")], box(esf("R-1", "300000")))
    assert states(r) == {("TX001", "TX002"): "closed"}
    assert [t.status for t in r.inputs.statement.transactions] == ["matched", "matched"]


def test_partial_cover_names_the_gap(tmp_path):
    r = month(tmp_path, [pay(1, "-300000"), pay(2, "-200000")], box(esf("R-1", "120000"), esf("R-2", "150000")))
    (c,) = r.coverage
    assert (c.state, c.paid, c.documented) == ("partial", D("500000"), D("270000"))
    assert [(i.kind, i.amount) for i in r.issues] == [("no_closing_document", D("230000"))]


def test_paying_part_of_a_document_is_a_review_not_a_missing_document(tmp_path):
    r = month(tmp_path, [pay(1, "-300000")], box(esf("R-1", "500000")))
    assert states(r) == {("TX001",): "covered"} and [i.kind for i in r.issues] == ["amount_mismatch"]


def test_revoked_document_proves_nothing_and_is_named(tmp_path):
    r = month(tmp_path, [pay(1, "-112000")], soap(esf("R-1", "112000"), "CANCELED", "R-1"))
    assert states(r) == {("TX001",): "missing"} and "ESF R-1 does not count: status CANCELED" in r.coverage[0].note


def test_unsigned_act_is_not_a_closed_deal(tmp_path):
    r = month(tmp_path, [pay(1, "-50000")], soap(avr("A-1", "50000"), "NOT_VIEWED", "A-1", tag="awp"))
    assert states(r) == {("TX001",): "unsigned"} and r.inputs.statement.transactions[0].status == "missing_document"


def test_corrected_and_additional_invoices(tmp_path):
    fixed = box(esf("R-1", "100000"), esf("R-2", "90000", typ="FIXED_INVOICE", related="R-1"))
    assert states(month(tmp_path / "a", [pay(1, "-100000")], fixed)) == {("TX001",): "partial"}
    assert states(month(tmp_path / "b", [pay(1, "-90000")], fixed)) == {("TX001",): "closed"}
    extra = box(esf("R-1", "100000"), esf("R-2", "-20000", typ="ADDITIONAL_INVOICE", related="R-1"))
    assert states(month(tmp_path / "c", [pay(1, "-80000")], extra)) == {("TX001",): "closed"}


def test_money_received_needs_our_own_document(tmp_path):
    ours = dict(seller=("ИП Наш", ME), buyer=("ТОО Бета", BETA))
    pays = [pay(1, "70000", "ТОО Бета", BETA), pay(2, "80000", "ТОО Гамма", GAMMA)]
    r = month(tmp_path, pays, box(esf("R-1", "70000", **ours)))
    assert states(r) == {("TX001",): "closed", ("TX002",): "missing"}
    assert "issued by us" in r.issues[0].message
    names = [p.name for p in export_all(r, tmp_path / "out")["drafts"].iterdir()]
    assert names == ["summary_for_accountant.eml"]          # nobody is asked for a document we must issue ourselves


def test_purchase_document_cannot_prove_a_sale(tmp_path):
    r = month(tmp_path, [pay(1, "112000")], box(esf("R-1", "112000")))
    assert states(r)[("TX001",)] == "missing"


def test_documents_of_another_client_are_set_aside(tmp_path):
    r = month(tmp_path, [pay(1, "-112000")], box(esf("R-1", "112000", buyer=("ТОО Чужое", GAMMA))))
    assert states(r) == {("TX001",): "missing"} and any("belongs to other companies" in i.reason for i in r.inputs.quarantine)


def test_xml_and_register_of_the_same_document_count_once(tmp_path):
    reg = _register([("R-1", "Аннулирован", "06.12.2026", "05.12.2026", ALFA, "ТОО Альфа", ME, "ИП Наш", 0, 100000)])
    r = month(tmp_path, [pay(1, "-100000")], box(esf("R-1", "100000")), [("reestr.xlsx", reg)])
    assert states(r) == {("TX001",): "missing"}              # the register knows the status the XML lacks


def test_unpaid_documents_are_listed_but_are_not_problems(tmp_path):
    r = month(tmp_path, [pay(1, "-112000")], box(esf("R-1", "112000"), esf("R-2", "40000", seller=("ТОО Бета", BETA))))
    assert states(r)[()] == "unpaid" and r.issues == []


def test_without_closing_documents_nothing_changes(tmp_path):
    r = month(tmp_path, [pay(1, "-112000")])
    assert r.coverage == [] and [i.kind for i in r.issues] == ["missing_document"]


def test_month_with_invoices_names_the_counterparty_and_skips_foreign_deals(tmp_path):
    import shutil
    from pathlib import Path
    shutil.copytree(Path(__file__).resolve().parents[1] / "sample_data" / "november_close", tmp_path / "m")
    (tmp_path / "m" / "esf").mkdir()
    (tmp_path / "m" / "esf" / "a.xml").write_text(box(esf("R-1", "1450000", seller=("ТОО PrintHub", BETA), day="10.11.2026")), encoding="utf-8")
    r = close_month(tmp_path / "m", offline=True, quiet=True)
    by_tx = {t: c for c in r.coverage for t in c.tx_ids}
    assert (by_tx["TX004"].state, by_tx["TX001"].state, by_tx["TX001"].counterparty) == ("closed", "missing", "TOO Alma Retail")
    assert (by_tx["TX005"].state, by_tx["TX015"].state, by_tx["TX007"].state) == ("foreign", "foreign", "receipt")
    assert next(t for t in r.inputs.statement.transactions if t.id == "TX001").status == "matched"   # the invoice link stays


# ------------------------------------------------------------------ outputs
def test_requests_and_excel_sheet(tmp_path):
    r = month(tmp_path, [pay(1, "-300000"), pay(2, "-200000"), pay(3, "-50000", "ТОО Бета", BETA)], box(esf("R-1", "120000"), esf("R-2", "150000")))
    out = export_all(r, tmp_path / "out")
    text = (out["drafts"] / "messages_to_suppliers.txt").read_text(encoding="utf-8")
    assert "не хватает на 230 000.00 KZT" in text and "ТОО Бета (БИН 000000000303)" in text
    assert len(list(out["drafts"].glob("request_closing_*.eml"))) == 2 and not list(out["drafts"].glob("request_document_*"))
    ws = load_workbook(out["xlsx"])["ESF & Acts"]
    assert [c.value for c in ws[2]][3:7] == ["no document", 50000, 0, "=MAX(E2-F2,0)"]


def test_uploads_route_xml_and_registers_to_the_esf_folder():
    class Up:
        def __init__(self, name, data):
            self.name, self._d = name, data

        def getvalue(self):
            return self._d
    reg = _register([("R-1", "Доставлен", "06.12.2026", "05.12.2026", ALFA, "ТОО Альфа", ME, "ИП Наш", 0, 100000)])
    folder, seen = app.build_folder_from_uploads([Up("a.xml", box(esf("R-1", "1")).encode()), Up("reestr.xlsx", reg)])
    assert sorted(p.name for p in (folder / "esf").iterdir()) == ["a.xml", "reestr.xlsx"] and "statements" not in seen


def test_claude_never_sees_closing_documents(tmp_path):
    from ledgerproof.agent import ClaudeStage
    from ledgerproof.engine import run_deterministic
    from ledgerproof.parsers.loader import load_inputs
    month(tmp_path, [pay(1, "-112000"), pay(2, "-5000", "ТОО Бета", BETA)], box(esf("R-1", "40000", seller=("Товарищество Сияние", ALFA))))
    sent = ClaudeStage(run_deterministic(load_inputs(tmp_path)), None).preview()
    assert "R-1" not in sent and "Сияние" not in sent
