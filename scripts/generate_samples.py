"""Deterministically generate sample_data/november_close and sample_data/edge_cases.

Usage: python scripts/generate_samples.py [output_root]
"""

from __future__ import annotations

import csv
import io
import json
import sys
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

OPENING = Decimal("2450000.00")
BROKEN_AMOUNT = Decimal("-5000.00")

# (date or None, description, amount, orig_amount, orig_cur) ; None date + str => special raw rows
TX_ROWS = [
    ("02.11.2026", 'ТОО "Alma Retail" оплата по счету INV-201', "450000.00", None, None),
    ("03.11.2026", "FIGMA INC SAN FRANCISCO", "-22950.00", "45.00", "USD"),
    ("03.11.2026", "FIGMA INC SAN FRANCISCO", "-22950.00", "45.00", "USD"),
    ("05.11.2026", 'ТОО "PrintHub" оплата по счетам', "-1450000.00", None, None),
    ("07.11.2026", "AWS EMEA aws.amazon.com", "-30722.40", "60.00", "USD"),
    ("10.11.2026", "ИП Сериков А. оплата дизайн-работ", "-350000.00", None, None),
    ("12.11.2026", "KASPI* TECHNODOM", "-120000.00", None, None),
    "BROKEN",
    "EMPTY",
    ("15.11.2026", "Комиссия банка за обслуживание", "-1200.00", None, None),
    ("18.11.2026", "Перевод на собственный депозит", "-200000.00", None, None),
    ("20.11.2026", "GOOGLE *WORKSPACE", "-3090.60", "6.00", "USD"),
    ("21.11.2026", "KARIMOVA AIGERIM P2P", "180000.00", None, None),
    ("22.11.2026", 'ТОО "Alma Retail" оплата по счету INV-203', "300000.00", None, None),
    ("25.11.2026", 'ТОО "Office Mag"', "-120000.00", None, None),
    ("28.11.2026", "YANDEX.GO", "-4500.00", None, None),
    ("29.11.2026", "PAYONEER*UPWORK 8812", "244925.00", "500.00", "USD"),
]


def fmt_ru(value: Decimal, plus: bool = False) -> str:
    sign = "-" if value < 0 else ("+" if plus else "")
    q = abs(value).quantize(Decimal("0.01"))
    whole, frac = f"{q:.2f}".split(".")
    groups = []
    while whole:
        groups.insert(0, whole[-3:])
        whole = whole[:-3]
    return f"{sign}{' '.join(groups)},{frac}"


def _csv_line(cells: list[str], delimiter: str) -> str:
    buf = io.StringIO()
    csv.writer(buf, delimiter=delimiter, lineterminator="").writerow(cells)
    return buf.getvalue()


def write_statement(path: Path) -> tuple[Decimal, list[Decimal]]:
    lines = [";".join(["Дата", "Описание", "Сумма", "Валюта", "Сумма в валюте операции", "Валюта операции"])]
    lines.append(f"Входящий остаток;;{fmt_ru(OPENING)};KZT;;")
    valid: list[Decimal] = []
    for row in TX_ROWS:
        if row == "BROKEN":
            lines.append("2026-13-45;СБОЙ ЭКСПОРТА БАНКА;-5 000,00;KZT;;")
            continue
        if row == "EMPTY":
            lines.append(";;;;;")
            continue
        d, desc, amt, oa, oc = row
        amount = Decimal(amt)
        valid.append(amount)
        plus = amount > 0 and len(valid) % 2 == 0  # mix "+450 000,00" and "450 000,00"
        cells = [d, desc, fmt_ru(amount, plus=plus), "KZT",
                 fmt_ru(Decimal(oa)) if oa else "", oc or ""]
        lines.append(_csv_line(cells, ";"))
    closing = OPENING + sum(valid, Decimal("0")) + BROKEN_AMOUNT  # bank closing includes the broken row
    lines.append(f"Исходящий остаток;;{fmt_ru(closing)};KZT;;")
    path.write_bytes(("\r\n".join(lines) + "\r\n").encode("cp1251"))
    return closing, valid


def make_pdf(path: Path, number_label: str, number: str, day: str, vendor: str,
             bill_to: str, total: str, cur: str, items: list[str],
             created: datetime = datetime(2026, 11, 30, tzinfo=timezone.utc)) -> None:
    from fpdf import FPDF

    pdf = FPDF()
    try:
        pdf.creation_date = created
    except Exception:
        pass
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    lines = [f"{number_label} No: {number}", f"Date: {day}", f"Vendor: {vendor}",
             f"Bill to: {bill_to}", ""]
    lines += [f"Item {i + 1}: {t}" for i, t in enumerate(items)]
    lines += ["", f"Total: {total} {cur}"]
    for line in lines:
        pdf.cell(0, 8, line, new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(path))


DOCS = [
    # file, label, number, date, vendor, bill_to, total, cur, items
    ("INV-101.pdf", "Invoice", "INV-101", "2026-11-01", "TOO PrintHub", "Studio Nomad", "900000.00", "KZT",
     ["Business cards 5000 pcs", "Brochures A4 2000 pcs"]),
    ("INV-102.pdf", "Invoice", "INV-102", "2026-11-02", "TOO PrintHub", "Studio Nomad", "550000.00", "KZT",
     ["Large format posters", "Lamination", "Delivery"]),
    ("figma_receipt_FG-8812.pdf", "Receipt", "FG-8812", "2026-11-03", "Figma, Inc.", "Studio Nomad", "45.00", "USD",
     ["Figma Professional seat, monthly", "Tax 0.00"]),
    ("aws_invoice_EUINKZ26-1187.pdf", "Invoice", "EUINKZ26-1187", "2026-11-06", "Amazon Web Services EMEA SARL",
     "Studio Nomad", "60.00", "USD", ["EC2 usage", "S3 storage", "Data transfer"]),
    ("INV-104.pdf", "Invoice", "INV-104", "2026-11-08", "IP Serikov A.", "Studio Nomad", "400000.00", "KZT",
     ["Design works: brand book", "Design works: packaging"]),
    ("technodom_TD-55120.pdf", "Receipt", "TD-55120", "2026-11-12", "Technodom", "Studio Nomad", "120000.00", "KZT",
     ["Monitor 27 inch"]),
    ("google_workspace_GW-20261120.pdf", "Receipt", "GW-20261120", "2026-11-20", "Google Workspace", "Studio Nomad",
     "6.00", "USD", ["Business Starter, 1 user"]),
    ("komus_KM-3391.pdf", "Receipt", "KM-3391", "2026-11-24", "Komus Office", "Studio Nomad", "118500.00", "KZT",
     ["Office paper A4", "Stationery set", "Printer cartridges"]),
    ("INV-201.pdf", "Invoice", "INV-201", "2026-11-01", "Studio Nomad", "TOO Alma Retail", "450000.00", "KZT",
     ["Website redesign, stage 1", "Brand guidelines"]),
    ("INV-202.pdf", "Invoice", "INV-202", "2026-11-15", "Studio Nomad", "Arman Karimov", "180000.00", "KZT",
     ["Logo design", "Logo variations"]),
    ("INV-204.pdf", "Invoice", "INV-204", "2026-11-20", "Studio Nomad", "Acme Labs LLC", "500.00", "USD",
     ["UI kit design, milestone 2"]),
    ("INV-203.pdf", "Invoice", "INV-203", "2026-11-18", "Studio Nomad", "TOO Alma Retail", "300000.00", "KZT",
     ["Website redesign, stage 2"]),
]


def eml(sender: str, to: str, subject: str, day: str, body: str, msg_id: str) -> str:
    return (f"From: {sender}\nTo: {to}\nSubject: {subject}\nDate: {day}\nMessage-ID: <{msg_id}>\n"
            "MIME-Version: 1.0\nContent-Type: text/plain; charset=utf-8\nContent-Transfer-Encoding: 8bit\n\n"
            f"{body}\n")


EMAILS = {
    "acme_payment.eml": eml(
        "Acme Labs Finance <finance@acmelabs.io>", "studio@nomad.kz", "Payment for INV-204", "Sun, 29 Nov 2026 11:00:00 +0000",
        "Hello,\n\nWe have paid invoice INV-204 (500 USD) through Upwork.\n"
        "The payout will arrive via Payoneer.\n\nAcme Labs Finance", "acme-1@acmelabs.io"),
    "serikov_discount.eml": eml(
        "Serikov A. <serikov@mail.kz>", "studio@nomad.kz", "Скидка по INV-104", "Mon, 09 Nov 2026 10:15:00 +0500",
        "Здравствуйте!\n\nВ связи с задержкой сроков сумма по счету INV-104 снижена до 350 000 KZT.\n"
        "Остальные условия без изменений.\n\nС уважением,\nАйдос Сериков", "serikov-1@mail.kz"),
    "printhub_invoices.eml": eml(
        "PrintHub Billing <billing@printhub.kz>", "studio@nomad.kz", "Счета INV-101 и INV-102", "Mon, 02 Nov 2026 12:00:00 +0500",
        "Добрый день!\n\nНаправляем счета INV-101 и INV-102.\n"
        "Оплатить оба счета можно одним платежом на сумму 1 450 000 KZT.\n\nPrintHub", "printhub-1@printhub.kz"),
    "karimov_payment.eml": eml(
        "Arman Karimov <arman.karimov@gmail.com>", "studio@nomad.kz", "Оплата логотипа INV-202", "Sat, 21 Nov 2026 09:30:00 +0500",
        "Привет!\n\nОплатил счет за логотип INV-202 с карты жены, поэтому отправитель будет KARIMOVA A.\n"
        "Сумма 180 000 KZT.\n\nАрман", "karimov-1@gmail.com"),
    "aws_billing.eml": eml(
        "AWS Billing <aws-billing@amazon.com>", "studio@nomad.kz", "Your AWS invoice is available", "Fri, 06 Nov 2026 03:00:00 +0000",
        "Hello,\n\nYour invoice EUINKZ26-1187 for November is now available in the Billing console.\n\nAmazon Web Services", "aws-1@amazon.com"),
    "newsletter.eml": eml(
        "Deals Weekly <news@deals-weekly.example>", "studio@nomad.kz", "MEGA SALE -70% only today!!!", "Wed, 11 Nov 2026 08:00:00 +0000",
        "Don't miss our mega sale! Click here to unsubscribe. Best offers of the season.", "news-1@deals-weekly.example"),
}


def write_fx(path: Path) -> None:
    lines = ["date;currency;rate"]
    d = date(2026, 11, 1)
    while d <= date(2026, 11, 30):
        rate = "500.00" if d.day <= 5 else ("502.00" if d.day <= 19 else "505.00")
        lines.append(f"{d.isoformat()};USD;{rate}")
        d += timedelta(days=1)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def ground_truth(closing: Decimal) -> dict:
    stmt = "bank_statement_nov2026.csv"
    return {
        "opening": str(OPENING),
        "closing": str(closing),
        "quarantine": [
            {"file": stmt, "reason_contains": "date"},
            {"file": "invoices/corrupted_scan.pdf", "reason_contains": "empty"},
        ],
        "tx": {
            "TX001": "matched", "TX002": "matched", "TX003": "duplicate", "TX004": "matched",
            "TX005": "matched", "TX006": "matched", "TX007": "matched", "TX008": "internal",
            "TX009": "internal", "TX010": "matched", "TX011": "matched", "TX012": "matched",
            "TX013": "missing_document", "TX014": "missing_document", "TX015": "matched",
        },
        "matches": [
            {"tx": ["TX001"], "docs": ["INV-201"], "kind": "exact"},
            {"tx": ["TX002"], "docs": ["FG-8812"], "kind": "fx"},
            {"tx": ["TX004"], "docs": ["INV-101", "INV-102"], "kind": "split"},
            {"tx": ["TX005"], "docs": ["EUINKZ26-1187"], "kind": "fx"},
            {"tx": ["TX006"], "docs": ["INV-104"], "kind": "adjusted"},
            {"tx": ["TX007"], "docs": ["TD-55120"], "kind": "exact"},
            {"tx": ["TX010"], "docs": ["GW-20261120"], "kind": "fx"},
            {"tx": ["TX011"], "docs": ["INV-202"], "kind": "agent"},
            {"tx": ["TX012"], "docs": ["INV-203"], "kind": "exact"},
            {"tx": ["TX015"], "docs": ["INV-204"], "kind": "agent"},
        ],
        "issues": [
            {"kind": "duplicate_charge", "tx": ["TX003", "TX002"], "docs": []},
            {"kind": "missing_document", "tx": ["TX013"], "docs": []},
            {"kind": "missing_document", "tx": ["TX014"], "docs": []},
            {"kind": "unpaid_document", "tx": [], "docs": ["KM-3391"]},
        ],
        "expected_balance_diff": "-5000.00",
        "diff_explained_by_quarantine": True,
        "notes": "KM-3391 (118 500 KZT) must NOT be matched to TX013 (120 000 KZT, Office Mag).",
    }


def write_edge_cases(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    (root / "empty.csv").write_bytes(b"")
    (root / "swapped_columns.csv").write_text(
        "Amount,Date,Description,Currency\n"
        "-1500.50,2026-11-03,Coffee shop,USD\n"
        "2500.00,2026-11-04,Client payment,USD\n"
        "-99.99,2026-11-05,Subscription,USD\n", encoding="utf-8")
    (root / "duplicate_header.csv").write_text(
        "Date,Description,Amount,Currency\n"
        "2026-11-03,Coffee shop,-10.00,USD\n"
        "Date,Description,Amount,Currency\n"
        "2026-11-04,Taxi,-20.00,USD\n", encoding="utf-8")
    (root / "bad_currency.csv").write_text(
        "Date,Description,Amount,Currency\n"
        "2026-11-03,Mystery coin,-10.00,XXX\n", encoding="utf-8")
    (root / "broken.pdf").write_bytes(bytes((i * 37 + 11) % 256 for i in range(512)))


# ======================================================================================
# December holdout: "Qazaq Code" (IT freelancer, sole proprietor), Kaspi-like .xlsx statement.
# Ground truth below states what is CORRECT for a careful accountant, not what the engine does.
# KNP codes / IIN / IBAN are illustrative sample values, not real identifiers.
# ======================================================================================
DEC_OPENING = Decimal("1842300.00")
DEC_BROKEN = Decimal("-6500.00")
DEC_FILE = "bank_statement_dec2026.xlsx"

# (datetime str, counterparty, BIN/IIN, KNP, purpose, amount (+in / -out), orig amount, orig cur) or "BROKEN"
DEC_ROWS = [
    ("02.12.2026 09:14:05", "NORDLICHT SOFTWARE GMBH", "", "", "SWIFT transfer, payment for INV-301, correspondent bank fee deducted", "596647.50", "1185.00", "USD"),
    ("03.12.2026 10:02:41", 'ТОО "Steppe Coworking"', "190340011223", "710", "Оплата по счету SC-2026-118 за аренду рабочих мест", "-150000.00", None, None),
    ("03.12.2026 16:25:10", "SULPAK ALMATY", "", "", "Покупка по карте *4412, механическая клавиатура", "-45000.00", None, None),
    ("04.12.2026 03:11:57", "NOTION LABS INC", "", "", "Оплата картой *4412 NOTION.SO SAN FRANCISCO", "-5105.00", "10.00", "USD"),
    ("05.12.2026 04:40:12", "GITHUB INC", "", "", "Оплата картой *4412 GITHUB.COM", "-2030.00", "4.00", "USD"),
    ("08.12.2026 11:48:30", 'ТОО "Zhetysu Logistics"', "180640005566", "710", "Предоплата 50% по счету INV-302", "700000.00", None, None),
    ("09.12.2026 11:02:19", "OPENAI *CHATGPT SUBSCR", "", "", "Оплата картой *4412 OPENAI SAN FRANCISCO", "-10180.00", "20.00", "USD"),
    ("09.12.2026 11:03:44", "OPENAI *CHATGPT SUBSCR", "", "", "Оплата картой *4412 OPENAI SAN FRANCISCO", "-10180.00", "20.00", "USD"),
    ("10.12.2026 15:20:00", "ИП Жумабаев Н.", "881020300778", "710", "Оплата за дизайн иконок по счету ZH-2026-09", "-90000.00", None, None),
    ("11.12.2026 12:05:33", 'ТОО "Altyn Orda Media"', "200940017788", "710", "Оплата по счету INV-303 за разработку API", "650000.00", None, None),
    ("14.12.2026 00:01:00", "Kaspi Business", "", "", "Комиссия за обслуживание счета и переводы", "-3900.00", None, None),
    ("16.12.2026 13:44:09", "CHOCOFOOD.KZ", "", "", "Оплата картой *4412 бизнес-ланч", "-18600.00", None, None),
    "BROKEN",
    ("18.12.2026 10:30:15", "SULPAK ALMATY", "", "", "Возврат средств на карту *4412, возврат товара", "45000.00", None, None),
    ("22.12.2026 09:00:02", "КГД МФ РК", "", "010", "ОПВ за декабрь", "-8500.00", None, None),
    ("22.12.2026 09:00:40", "КГД МФ РК", "", "013", "ВОСМС за декабрь", "-4760.00", None, None),
    ("23.12.2026 09:15:21", "КГД МФ РК", "", "911", "ИПН и СН за 2 полугодие", "-61200.00", None, None),
    ("25.12.2026 08:12:58", "WISE EUROPE SA", "", "", "Incoming transfer, reference 8841-2209", "251800.00", "500.00", "USD"),
]

DEC_DOCS = [
    # file, label, number, date, vendor, bill_to, total, cur, items
    ("SC-2026-118.pdf", "Invoice", "SC-2026-118", "2026-12-01", "TOO Steppe Coworking", "IP Qazaq Code", "150000.00", "KZT",
     ["Coworking desks, December", "Meeting room 6 hours"]),
    ("notion_receipt_N-77410.pdf", "Receipt", "N-77410", "2026-12-04", "Notion Labs, Inc.", "IP Qazaq Code", "10.00", "USD",
     ["Notion Plus, monthly"]),
    ("github_receipt_GH-4471206.pdf", "Receipt", "GH-4471206", "2026-12-05", "GitHub, Inc.", "IP Qazaq Code", "4.00", "USD",
     ["GitHub Pro, monthly"]),
    ("openai_receipt_OA-3318-5520.pdf", "Receipt", "OA-3318-5520", "2026-12-09", "OpenAI, LLC", "IP Qazaq Code", "20.00", "USD",
     ["ChatGPT Plus, monthly"]),
    ("ZH-2026-09.pdf", "Invoice", "ZH-2026-09", "2026-12-05", "IP Zhumabaev N.", "IP Qazaq Code", "100000.00", "KZT",
     ["Icon set, 48 icons", "Source files"]),
    ("sulpak_SP-908114.pdf", "Receipt", "SP-908114", "2026-12-03", "Sulpak", "IP Qazaq Code", "45000.00", "KZT",
     ["Mechanical keyboard"]),
    ("print_express_PR-77120.pdf", "Receipt", "PR-77120", "2026-12-15", "Almaty Print Express", "IP Qazaq Code", "12400.00", "KZT",
     ["Printing of contracts", "Binding"]),
    ("INV-301.pdf", "Invoice", "INV-301", "2026-11-24", "IP Qazaq Code", "Nordlicht Software GmbH", "1200.00", "USD",
     ["Backend development, November"]),
    ("INV-302.pdf", "Invoice", "INV-302", "2026-12-02", "IP Qazaq Code", "TOO Zhetysu Logistics", "1400000.00", "KZT",
     ["Fleet tracking portal, full scope"]),
    ("INV-303.pdf", "Invoice", "INV-303", "2026-12-03", "IP Qazaq Code", "TOO Altyn Orda Media", "650000.00", "KZT",
     ["REST API development", "Documentation"]),
    ("INV-304.pdf", "Invoice", "INV-304", "2026-12-10", "IP Qazaq Code", "Pixel Harbor Studio LLC", "500.00", "USD",
     ["Mobile app consulting, 10 hours"]),
]

DEC_EMAILS = {
    "zhumabaev_discount.eml": eml(
        "Нурлан Жумабаев <zhumabaev@mail.kz>", "hello@qazaqcode.kz", "Скидка по счету ZH-2026-09", "Fri, 11 Dec 2026 09:40:00 +0500",
        "Здравствуйте!\n\nСпасибо, что приняли работу раньше срока. Сумма по счету ZH-2026-09 снижена до 90 000 KZT.\n"
        "Остальные условия без изменений.\n\nНурлан", "zh-1@mail.kz"),
    "zhetysu_prepayment.eml": eml(
        "Zhetysu Logistics Finance <fin@zhetysu-logistics.kz>", "hello@qazaqcode.kz", "Предоплата по INV-302", "Tue, 08 Dec 2026 12:10:00 +0500",
        "Добрый день!\n\nОтправили предоплату 50% по счету INV-302, это 700 000 KZT.\n"
        "Вторую половину оплатим после подписания акта, ориентировочно в январе.\n\nБухгалтерия Zhetysu Logistics",
        "zhetysu-1@zhetysu-logistics.kz"),
    "pixel_harbor_wise.eml": eml(
        "Pixel Harbor Billing <billing@pixelharbor.studio>", "hello@qazaqcode.kz", "Payment for INV-304", "Fri, 25 Dec 2026 07:00:00 +0000",
        "Hi,\n\nWe paid invoice INV-304 (500 USD) through Wise from our payroll entity, "
        "so the sender will show as WISE EUROPE SA.\n\nPixel Harbor Billing", "ph-1@pixelharbor.studio"),
    "promo.eml": eml(
        "Tech Deals <promo@tech-deals.example>", "hello@qazaqcode.kz", "Скидки до 70% на ноутбуки!", "Mon, 14 Dec 2026 08:00:00 +0000",
        "Только сегодня скидки до 70% на всю технику. Отписаться по ссылке.", "promo-1@tech-deals.example"),
}


def write_dec_fx(path: Path) -> None:
    lines = ["date;currency;rate"]
    d = date(2026, 12, 1)
    while d <= date(2026, 12, 31):
        rate = "506.00" if d.day <= 10 else ("508.50" if d.day <= 20 else "511.00")
        lines.append(f"{d.isoformat()};USD;{rate}")
        d += timedelta(days=1)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_dec_statement(path: Path) -> Decimal:
    import zipfile

    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    wb.properties.creator = "sample"
    wb.properties.created = wb.properties.modified = datetime(2026, 12, 31, 12, 0, 0)
    ws = wb.active
    ws.title = "Выписка"
    ws.append(["ВЫПИСКА ПО СЧЁТУ (образец формата Kaspi Business, вымышленные данные)"])
    ws.append(["Владелец счёта: ИП Qazaq Code"])
    ws.append(["ИИН: 900101300123"])
    ws.append(["Номер счёта: KZ00000000000000000000"])
    ws.append(["Период: 01.12.2026 - 31.12.2026"])
    ws.append(["Валюта счёта: KZT"])
    ws.append(["Остаток на начало периода: 1 842 300,00"])        # value inside the label cell
    ws.append([])
    ws.append(["Остаток на конец периода", None, None, None, None, None, None, None])  # value filled below
    closing_row = ws.max_row
    ws.append([])
    header = ["№", "Дата и время", "Контрагент", "БИН/ИИН контрагента", "КНП", "Назначение платежа",
              "Приход", "Расход", "Валюта счета", "Сумма в валюте операции", "Валюта операции"]
    ws.append(header)
    for c in ws[ws.max_row]:
        c.font = Font(bold=True)
    total_in = total_out = Decimal("0")
    n = 0
    for row in DEC_ROWS:
        n += 1
        if row == "BROKEN":
            ws.append([n, "32.12.2026 10:15:00", "YANDEX GO", "", "", "Оплата картой *4412 поездка (сбой экспорта)",
                       None, float(-DEC_BROKEN), "KZT", None, None])
            total_out += -DEC_BROKEN
            continue
        dt_s, cp, bin_, knp, purpose, amt, oa, oc = row
        amount = Decimal(amt)
        dt = datetime.strptime(dt_s, "%d.%m.%Y %H:%M:%S")
        ws.append([n, dt, cp, bin_ or None, knp or None, purpose,
                   float(amount) if amount > 0 else None, float(-amount) if amount < 0 else None,
                   "KZT", float(oa) if oa else None, oc])
        r = ws.max_row
        ws.cell(r, 2).number_format = "DD.MM.YYYY HH:MM:SS"
        if amount > 0:
            total_in += amount
        else:
            total_out += -amount
    valid_sum = sum((Decimal(r[5]) for r in DEC_ROWS if r != "BROKEN"), Decimal("0"))
    closing = DEC_OPENING + valid_sum + DEC_BROKEN          # bank closing includes the broken row
    ws.cell(closing_row, 7).value = float(closing)
    ws.append(["Итого оборотов", None, None, None, None, None, float(total_in), float(total_out)])
    ws.append([])
    ws.append(["Сформировано 01.01.2027 в Kaspi Business (образец)"])
    tmp = path.with_suffix(".tmp")
    wb.save(str(tmp))
    # openpyxl stamps current time into zip entries: rewrite with a fixed time so output is reproducible
    with zipfile.ZipFile(tmp) as zin, zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            zi = zipfile.ZipInfo(info.filename, date_time=(2026, 12, 31, 12, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zout.writestr(zi, zin.read(info.filename))
    tmp.unlink()
    return closing


def december_ground_truth(closing: Decimal) -> dict:
    return {
        "opening": str(DEC_OPENING),
        "closing": str(closing),
        "quarantine": [{"file": DEC_FILE, "reason_contains": "date"}],
        "tx": {
            "TX001": "unmatched_income",   # 1185 USD received vs 1200 USD invoiced: short by intermediary fee
            "TX002": "matched", "TX003": "matched", "TX004": "matched", "TX005": "matched",
            "TX006": "unmatched_income",   # 50% prepayment: invoice is only partially paid
            "TX007": "matched", "TX008": "duplicate", "TX009": "matched", "TX010": "matched",
            "TX011": "internal", "TX012": "missing_document",
            "TX013": "unmatched_income",   # merchant refund: a reversal of TX003, needs the return document
            "TX014": "internal", "TX015": "internal", "TX016": "internal",
            "TX017": "matched",
        },
        "matches": [
            {"tx": ["TX002"], "docs": ["SC-2026-118"], "kind": "exact"},
            {"tx": ["TX003"], "docs": ["SP-908114"], "kind": "exact"},
            {"tx": ["TX004"], "docs": ["N-77410"], "kind": "fx"},
            {"tx": ["TX005"], "docs": ["GH-4471206"], "kind": "fx"},
            {"tx": ["TX007"], "docs": ["OA-3318-5520"], "kind": "fx"},
            {"tx": ["TX009"], "docs": ["ZH-2026-09"], "kind": "adjusted"},
            {"tx": ["TX010"], "docs": ["INV-303"], "kind": "exact"},
            {"tx": ["TX017"], "docs": ["INV-304"], "kind": "agent"},
        ],
        "expected_not_matched": [
            {"tx": ["TX001"], "docs": ["INV-301"],
             "why": "received 1185 USD vs invoiced 1200 USD: 15 USD intermediary fee. Do not auto-match; flag, "
                    "confirm with the client, book the fee as a bank expense."},
            {"tx": ["TX006"], "docs": ["INV-302"],
             "why": "50% prepayment (700 000 of 1 400 000 KZT). Partial payments are not supported: flag, keep the "
                    "invoice open for the remaining 700 000 KZT."},
            {"tx": ["TX013"], "docs": [],
             "why": "refund from Sulpak reverses the TX003 purchase; no credit note / return receipt in the folder."},
        ],
        "issues": [
            {"kind": "amount_mismatch", "tx": ["TX001"], "docs": ["INV-301"]},
            {"kind": "amount_mismatch", "tx": ["TX006"], "docs": ["INV-302"]},
            {"kind": "duplicate_charge", "tx": ["TX008", "TX007"], "docs": []},
            {"kind": "missing_document", "tx": ["TX012"], "docs": []},
            {"kind": "unmatched_income", "tx": ["TX013"], "docs": []},
            {"kind": "unpaid_document", "tx": [], "docs": ["PR-77120"]},
        ],
        "expected_balance_diff": str(-DEC_BROKEN),
        "diff_explained_by_quarantine": True,
        "notes": "Holdout month. PR-77120 (12 400 KZT receipt, paid in cash) has no statement row. "
                 "TX017 arrives from WISE EUROPE SA (no counterparty name match, no invoice number): "
                 "only the pixel_harbor_wise.eml explanation links it to INV-304 (kind agent).",
    }


def generate_december(base: Path) -> Path:
    from datetime import timezone as tz
    created = datetime(2026, 12, 31, tzinfo=tz.utc)
    (base / "invoices").mkdir(parents=True, exist_ok=True)
    (base / "emails").mkdir(parents=True, exist_ok=True)
    closing = write_dec_statement(base / DEC_FILE)
    for fname, label, num, day, vendor, bill, total, cur, items in DEC_DOCS:
        make_pdf(base / "invoices" / fname, label, num, day, vendor, bill, total, cur, items, created=created)
    for name, text in DEC_EMAILS.items():
        (base / "emails" / name).write_text(text, encoding="utf-8", newline="\n")
    write_dec_fx(base / "fx_rates.csv")
    (base / "ground_truth.json").write_text(
        json.dumps(december_ground_truth(closing), ensure_ascii=False, indent=2), encoding="utf-8")
    return base


def main(out_root: Path | None = None) -> Path:
    out_root = Path(out_root) if out_root else Path(__file__).resolve().parent.parent / "sample_data"
    base = out_root / "november_close"
    (base / "invoices").mkdir(parents=True, exist_ok=True)
    (base / "emails").mkdir(parents=True, exist_ok=True)
    closing, _ = write_statement(base / "bank_statement_nov2026.csv")
    for fname, label, num, day, vendor, bill, total, cur, items in DOCS:
        make_pdf(base / "invoices" / fname, label, num, day, vendor, bill, total, cur, items)
    (base / "invoices" / "corrupted_scan.pdf").write_bytes(b"")
    for name, text in EMAILS.items():
        (base / "emails" / name).write_text(text, encoding="utf-8", newline="\n")
    write_fx(base / "fx_rates.csv")
    (base / "ground_truth.json").write_text(
        json.dumps(ground_truth(closing), ensure_ascii=False, indent=2), encoding="utf-8")
    write_edge_cases(out_root / "edge_cases")
    generate_december(out_root / "december_close")
    return out_root


if __name__ == "__main__":
    root = main(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
    print(f"Generated samples in {root}")
