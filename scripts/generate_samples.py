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
             bill_to: str, total: str, cur: str, items: list[str]) -> None:
    from fpdf import FPDF

    pdf = FPDF()
    try:
        pdf.creation_date = datetime(2026, 11, 30, tzinfo=timezone.utc)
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
    return out_root


if __name__ == "__main__":
    root = main(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
    print(f"Generated samples in {root}")
