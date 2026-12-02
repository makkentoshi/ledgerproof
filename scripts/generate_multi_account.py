"""Deterministically generate sample_data/multi_account_close: three bank statements closed in ONE run.

  01_kaspi_kzt_dec2026.csv   Kaspi-style CSV, cp1251, KZT
  02_halyk_kzt_dec2026.xlsx  Halyk-style XLSX (Kazakh bank export with header block), KZT
  03_freedom_usd_dec2026.csv USD card account, utf-8

Story: a transfer Kaspi -> Halyk (both rows `internal`, paired across files), suppliers paid from every account
(USD suppliers from the USD account: no FX needed), a one-sided bank fee, a tax payment, one taxi ride without a
receipt (missing_document, left for a human; nothing left for Claude).

Usage: python scripts/generate_multi_account.py [output_root]
"""

from __future__ import annotations

import json
import sys
import zipfile
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_samples import _csv_line, eml, fmt_ru, make_pdf  # noqa: E402

KASPI_FILE = "01_kaspi_kzt_dec2026.csv"
HALYK_FILE = "02_halyk_kzt_dec2026.xlsx"
USD_FILE = "03_freedom_usd_dec2026.csv"

KASPI_OPENING = Decimal("1200000.00")
HALYK_OPENING = Decimal("150000.00")
USD_OPENING = Decimal("1000.00")

KASPI_ROWS = [  # date, description, amount (KZT)
    ("03.12.2026", 'ТОО "Alma Retail" оплата по счету INV-501', "600000.00"),
    ("05.12.2026", 'ТОО "PrintHub" оплата по счету PH-7701', "-250000.00"),
    ("08.12.2026", "Перевод на свою карту Halyk Bank", "-300000.00"),
    ("10.12.2026", "YANDEX.GO", "-4500.00"),
    ("14.12.2026", "KASPI* TECHNODOM", "-120000.00"),
    ("15.12.2026", "Комиссия банка за обслуживание счета", "-1500.00"),
]
HALYK_ROWS = [  # datetime, counterparty, purpose, amount (KZT)
    ("08.12.2026 14:02:11", "Kaspi Bank", "Пополнение с карты Kaspi Gold, перевод между своими счетами", "300000.00"),
    ("09.12.2026 10:30:00", 'ТОО "Office Mag"', 'ТОО "Office Mag" оплата по счету OM-4410', "-85000.00"),
    ("12.12.2026 16:45:00", "ИП Сериков А.", "ИП Сериков А. оплата дизайн-работ", "-200000.00"),
    ("18.12.2026 09:00:00", "УГД по Бостандыкскому р-ну", "ОПВ пенсионные взносы за ноябрь КБК 901101", "-42500.00"),
]
USD_ROWS = [  # date, description, amount (USD)
    ("02.12.2026", "ACME LABS LLC payment INV-502", "1500.00"),
    ("11.12.2026", "FIGMA INC SAN FRANCISCO", "-45.00"),
    ("16.12.2026", "AWS EMEA aws.amazon.com", "-60.00"),
    ("28.12.2026", "Service fee monthly", "-5.00"),
]

DOCS = [
    # file, label, number, date, vendor, bill_to, total, cur, items
    ("INV-501.pdf", "Invoice", "INV-501", "2026-12-01", "Studio Nomad", "TOO Alma Retail", "600000.00", "KZT",
     ["Website support, December"]),
    ("INV-502.pdf", "Invoice", "INV-502", "2026-11-28", "Studio Nomad", "Acme Labs LLC", "1500.00", "USD",
     ["UI kit design, milestone 3"]),
    ("PH-7701.pdf", "Invoice", "PH-7701", "2026-12-02", "TOO PrintHub", "Studio Nomad", "250000.00", "KZT",
     ["Brochures A4 1500 pcs"]),
    ("technodom_TD-60311.pdf", "Receipt", "TD-60311", "2026-12-14", "Technodom", "Studio Nomad", "120000.00", "KZT",
     ["Monitor 27 inch"]),
    ("OM-4410.pdf", "Invoice", "OM-4410", "2026-12-07", "TOO Office Mag", "Studio Nomad", "85000.00", "KZT",
     ["Office chairs 2 pcs"]),
    ("INV-SR-12.pdf", "Invoice", "INV-SR-12", "2026-12-10", "IP Serikov A.", "Studio Nomad", "200000.00", "KZT",
     ["Design works: landing page"]),
    ("figma_receipt_FG-9120.pdf", "Receipt", "FG-9120", "2026-12-11", "Figma, Inc.", "Studio Nomad", "45.00", "USD",
     ["Figma Professional seat, monthly"]),
    ("aws_invoice_EUINKZ26-1290.pdf", "Invoice", "EUINKZ26-1290", "2026-12-05", "Amazon Web Services EMEA SARL",
     "Studio Nomad", "60.00", "USD", ["EC2 usage", "S3 storage"]),
]

EMAILS = {
    "printhub_invoice.eml": eml(
        "PrintHub Billing <billing@printhub.kz>", "studio@nomad.kz", "Счет PH-7701", "Wed, 02 Dec 2026 12:00:00 +0500",
        "Добрый день!\n\nНаправляем счет PH-7701 на 250 000 KZT.\n\nPrintHub", "printhub-7701@printhub.kz"),
}


def write_csv(path: Path, rows, opening: Decimal, cur: str, encoding: str) -> Decimal:
    lines = [";".join(["Дата", "Описание", "Сумма", "Валюта", "Сумма в валюте операции", "Валюта операции"])]
    lines.append(f"Входящий остаток;;{fmt_ru(opening)};{cur};;")
    total = Decimal("0")
    for d, desc, amt in rows:
        amount = Decimal(amt)
        total += amount
        lines.append(_csv_line([d, desc, fmt_ru(amount), cur, "", ""], ";"))
    closing = opening + total
    lines.append(f"Исходящий остаток;;{fmt_ru(closing)};{cur};;")
    path.write_bytes(("\r\n".join(lines) + "\r\n").encode(encoding))
    return closing


def write_halyk_xlsx(path: Path) -> Decimal:
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    wb.properties.creator = "sample"
    wb.properties.created = wb.properties.modified = datetime(2026, 12, 31, 12, 0, 0)
    ws = wb.active
    ws.title = "Выписка"
    ws.append(["ВЫПИСКА ПО СЧЁТУ (образец формата Halyk Business, вымышленные данные)"])
    ws.append(["Владелец счёта: ИП Studio Nomad"])
    ws.append(["Номер счёта: KZ00601000000000000"])
    ws.append(["Период: 01.12.2026 - 31.12.2026"])
    ws.append(["Валюта счёта: KZT"])
    ws.append([f"Остаток на начало периода: {fmt_ru(HALYK_OPENING)}"])
    ws.append([])
    ws.append(["Остаток на конец периода", None, None, None, None, None, None, None])
    closing_row = ws.max_row
    ws.append([])
    ws.append(["№", "Дата и время", "Контрагент", "БИН/ИИН контрагента", "КНП", "Назначение платежа",
               "Приход", "Расход", "Валюта счета"])
    for c in ws[ws.max_row]:
        c.font = Font(bold=True)
    total = total_in = total_out = Decimal("0")
    for n, (dt_s, cp, purpose, amt) in enumerate(HALYK_ROWS, 1):
        amount = Decimal(amt)
        total += amount
        if amount > 0:
            total_in += amount
        else:
            total_out += -amount
        ws.append([n, datetime.strptime(dt_s, "%d.%m.%Y %H:%M:%S"), cp, None, None, purpose,
                   float(amount) if amount > 0 else None, float(-amount) if amount < 0 else None, "KZT"])
        ws.cell(ws.max_row, 2).number_format = "DD.MM.YYYY HH:MM:SS"
    closing = HALYK_OPENING + total
    ws.cell(closing_row, 7).value = float(closing)
    ws.append(["Итого оборотов", None, None, None, None, None, float(total_in), float(total_out)])
    tmp = path.with_suffix(".tmp")
    wb.save(str(tmp))
    # openpyxl stamps the current time into zip entries: rewrite with a fixed time so output is reproducible
    with zipfile.ZipFile(tmp) as zin, zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            zi = zipfile.ZipInfo(info.filename, date_time=(2026, 12, 31, 12, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zout.writestr(zi, zin.read(info.filename))
    tmp.unlink()
    return closing


def ground_truth(closings: dict[str, Decimal]) -> dict:
    return {
        "statements": {f: str(c) for f, c in closings.items()},
        "quarantine": [],
        "tx": {
            "TX001": "matched", "TX002": "matched", "TX003": "internal", "TX004": "missing_document",
            "TX005": "matched", "TX006": "internal",
            "S2-TX001": "internal", "S2-TX002": "matched", "S2-TX003": "matched", "S2-TX004": "internal",
            "S3-TX001": "matched", "S3-TX002": "matched", "S3-TX003": "matched", "S3-TX004": "internal",
        },
        "matches": [
            {"tx": ["TX001"], "docs": ["INV-501"], "kind": "exact"},
            {"tx": ["TX002"], "docs": ["PH-7701"], "kind": "exact"},
            {"tx": ["TX003", "S2-TX001"], "docs": [], "kind": "exact"},   # transfer Kaspi -> Halyk, both files
            {"tx": ["TX005"], "docs": ["TD-60311"], "kind": "exact"},
            {"tx": ["S2-TX002"], "docs": ["OM-4410"], "kind": "exact"},
            {"tx": ["S2-TX003"], "docs": ["INV-SR-12"], "kind": "exact"},
            {"tx": ["S3-TX001"], "docs": ["INV-502"], "kind": "exact"},
            {"tx": ["S3-TX002"], "docs": ["FG-9120"], "kind": "exact"},
            {"tx": ["S3-TX003"], "docs": ["EUINKZ26-1290"], "kind": "exact"},
        ],
        "issues": [
            {"kind": "missing_document", "tx": ["TX004"], "docs": []},
        ],
        "expected_balance_diff": "0.00",
        "diff_explained_by_quarantine": False,
        "notes": "Three accounts closed together. Invariant must hold per statement. TX003 (Kaspi, out) and "
                 "S2-TX001 (Halyk, in) are one transfer between own accounts: internal on both sides, one Match with "
                 "evidence from both files. USD suppliers paid from the USD account match without FX.",
    }


def main(out_root: Path | None = None) -> Path:
    out_root = Path(out_root) if out_root else Path(__file__).resolve().parent.parent / "sample_data"
    base = out_root / "multi_account_close"
    (base / "invoices").mkdir(parents=True, exist_ok=True)
    (base / "emails").mkdir(parents=True, exist_ok=True)
    created = datetime(2026, 12, 31, tzinfo=timezone.utc)
    closings = {
        KASPI_FILE: write_csv(base / KASPI_FILE, KASPI_ROWS, KASPI_OPENING, "KZT", "cp1251"),
        HALYK_FILE: write_halyk_xlsx(base / HALYK_FILE),
        USD_FILE: write_csv(base / USD_FILE, USD_ROWS, USD_OPENING, "USD", "utf-8"),
    }
    for fname, label, num, day, vendor, bill, total, cur, items in DOCS:
        make_pdf(base / "invoices" / fname, label, num, day, vendor, bill, total, cur, items, created=created)
    for name, text in EMAILS.items():
        (base / "emails" / name).write_text(text, encoding="utf-8", newline="\n")
    (base / "ground_truth.json").write_text(json.dumps(ground_truth(closings), ensure_ascii=False, indent=2),
                                            encoding="utf-8")
    return base


if __name__ == "__main__":
    print(main(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
