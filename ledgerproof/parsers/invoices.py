"""Invoice / receipt parser for text PDFs and .txt files; scans and photos go through ``ocr.py``."""

from __future__ import annotations

import re
from pathlib import Path

from ..models import Document, Evidence, QuarantineItem
from . import ocr
from .common import parse_amount, parse_date

DEFAULT_BUSINESS = "Studio Nomad"
SUPPORTED_EXT = {".pdf", ".txt"} | ocr.IMAGE_EXT
NUM_RE = re.compile(r"^\s*(Invoice|Receipt)\s+No\s*[:#]\s*(\S+)", re.I | re.M)
# broader real-world layouts (tried only when the strict pattern above finds nothing)
NUM_ALT_RE = re.compile(
    r"^\s*(Invoice|Receipt|Bill|Счет|Счёт|Счет-фактура|Счёт-фактура|Чек|Квитанция|Акт)\b(?:\s+на\s+оплату)?"
    r"\s*(?:No\.?|Nr\.?|Number|№|#)?\s*[:#№]?\s*([A-Za-zА-Яа-яЁё]{0,8}[-/]?\d[\w/-]*)\s*$", re.I | re.M)
DATE_RE = re.compile(r"^\s*(?:Invoice\s+date|Date|Дата(?:\s+счета|\s+счёта)?|Күні)\s*:\s*(\S+)", re.I | re.M)
VENDOR_RE = re.compile(r"^\s*(?:Vendor|Supplier|Seller|From|Issued\s+by|Поставщик|Продавец|Исполнитель|Жеткізуші)"
                       r"\s*:\s*(.+?)\s*$", re.I | re.M)
BILL_RE = re.compile(r"^\s*(?:Bill\s+to|Billed\s+to|Customer|Buyer|Client|Покупатель|Заказчик|Плательщик|Сатып\s+алушы)"
                     r"\s*:\s*(.+?)\s*$", re.I | re.M)
TOTAL_RE = re.compile(r"^\s*Total\s*:\s*([-+]?[\d][\d\s.,]*?)\s*([A-Z]{3})\s*$", re.I | re.M)
# "Amount due: 12 500,00 ₸", "Итого к оплате: 12 500,00 тг", "Grand total 45.00 USD"
TOTAL_ALT_RE = re.compile(
    r"^\s*(?:Grand\s+total|Total\s+due|Amount\s+due|Total|Итого(?:\s+к\s+оплате)?|Всего\s+к\s+оплате|К\s+оплате|Барлығы)"
    r"\s*:?\s*([-+]?\d[\d\s\u00a0.,]*?)\s*(KZT|USD|EUR|RUB|GBP|CNY|₸|тг\.?|тенге|\$|€|₽)\s*$", re.I | re.M)
_CUR_SYM = {"₸": "KZT", "тг": "KZT", "тг.": "KZT", "тенге": "KZT", "$": "USD", "€": "EUR", "₽": "RUB"}


def _read_text(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader

        if path.stat().st_size > 15 * 1024 * 1024:   # invoices are small; refuse page/stream bombs early
            raise ValueError("PDF larger than 15 MB")
        reader = PdfReader(str(path))
        return "\n".join((p.extract_text() or "") for p in list(reader.pages)[:20])
    data = path.read_bytes()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1251", errors="replace")


def parse_documents(folder: Path, business_name: str | None = None) -> tuple[list[Document], list[QuarantineItem]]:
    folder = Path(folder)
    docs: list[Document] = []
    q: list[QuarantineItem] = []
    if not folder.is_dir():
        return docs, q
    pending: list[dict] = []
    files = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in SUPPORTED_EXT)
    cache_path = ocr.cache_path_for(folder)
    for p in files:
        rel = f"{folder.name}/{p.name}" if folder.name == "invoices" else p.name
        ocr_locator = None
        try:
            if p.stat().st_size == 0:
                q.append(QuarantineItem(rel, "file", "empty file (0 bytes)"))
                continue
            is_image = p.suffix.lower() in ocr.IMAGE_EXT
            text = "" if is_image else _read_text(p)
        except Exception as exc:  # noqa: BLE001 - dirty input must never crash
            q.append(QuarantineItem(rel, "file", f"unreadable document: {type(exc).__name__}: {exc}"[:200]))
            continue
        if is_image or (p.suffix.lower() == ".pdf" and ocr.pdf_is_scanned(text)):
            # photo / scan / image-only PDF: Claude vision (live or cached), optional tesseract, else quarantine
            try:
                out = ocr.extract_document(p, rel, cache_path)
            except Exception as exc:  # noqa: BLE001
                out = QuarantineItem(rel, "file", f"scanned document: OCR failed: {type(exc).__name__}: {exc}"[:200])
            if isinstance(out, QuarantineItem):
                q.append(out)
                continue
            if isinstance(out, dict):
                pending.append(out)
                continue
            text, ocr_locator = out                      # tesseract text -> the normal text parser below
        if not text.strip():
            q.append(QuarantineItem(rel, "page 1", "no extractable text"))
            continue
        tm = TOTAL_RE.search(text) or TOTAL_ALT_RE.search(text)
        if not tm:
            q.append(QuarantineItem(rel, "page 1", "no Total line found", text[:200]))
            continue
        try:
            amount = parse_amount(tm.group(1))
        except ValueError as exc:
            q.append(QuarantineItem(rel, "page 1", f"bad total amount: {exc}", tm.group(0).strip()))
            continue
        nm = NUM_RE.search(text) or NUM_ALT_RE.search(text)
        number = nm.group(2) if nm else p.stem
        kind = "receipt" if nm and nm.group(1).lower() in ("receipt", "чек", "квитанция") else "invoice"
        dm = DATE_RE.search(text)
        try:
            day = parse_date(dm.group(1)) if dm else None
        except ValueError:
            day = None
        vm, bm = VENDOR_RE.search(text), BILL_RE.search(text)
        quote = tm.group(0).strip()
        if ocr_locator:
            locator = ocr_locator
        else:
            locator = "page 1" if p.suffix.lower() == ".pdf" else f"line {text[:tm.start()].count(chr(10)) + 1}"
        pending.append(dict(number=number, kind=kind, day=day, amount=amount, cur=_CUR_SYM.get(tm.group(2).lower(), tm.group(2).upper()),
                            vendor=vm.group(1) if vm else "", bill=bm.group(1) if bm else "",
                            ev=Evidence(rel, locator, quote), rel=rel))
    me = (business_name or _infer_business(pending)).strip().casefold()
    for d in pending:
        incoming = d["vendor"].strip().casefold() == me
        docs.append(Document(
            id=d["number"], kind=d["kind"], vendor=d["vendor"], number=d["number"], date=d["day"],
            amount=d["amount"], currency=d["cur"], evidence=d["ev"], file=d["rel"],
            direction="in" if incoming else "out", counterparty=d["bill"] if incoming else d["vendor"]))
    return docs, q


def _infer_business(pending: list[dict]) -> str:
    """The business is the one name present on (almost) every document, as vendor or as 'Bill to'."""
    from collections import Counter
    c: Counter[str] = Counter()
    as_bill: Counter[str] = Counter()
    shown: dict[str, str] = {}
    for d in pending:
        vendor, bill = d["vendor"].strip(), d["bill"].strip()
        for n in dict.fromkeys((vendor, bill)):   # ordered and de-duplicated: no hash-seed dependence
            if n:
                c[n.casefold()] += 1
                shown.setdefault(n.casefold(), n)
        if bill:
            as_bill[bill.casefold()] += 1
    if not c:
        return DEFAULT_BUSINESS
    # tie (e.g. every document is "Alma Print -> Studio Nomad"): purchases are billed TO the business,
    # so prefer the name seen more often as "Bill to"; then alphabetical, never set/hash order
    best = sorted(c, key=lambda n: (-c[n], -as_bill[n], n))[0]
    if c[best] < 2:
        return DEFAULT_BUSINESS
    return shown[best]
