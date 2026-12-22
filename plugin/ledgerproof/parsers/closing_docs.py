"""Closing documents of Kazakhstan: electronic invoices (ESF) and acts of completed work (AVR). Never raises.

Two sources:
  * XML of the state system IS ESF: an invoice (`v2.esf`, any version), an act (`v1.awp`), a container with many of
    them, or a SOAP answer with the document inside `invoiceBody` / `awpBody`. Namespaces are ignored: they change
    between versions, the tag names do not;
  * an Excel / CSV register (the portal's report or an export from 1C), recognised by its column names.

XML is untrusted input: files with a DOCTYPE are refused, so entity tricks cannot work.
"""

from __future__ import annotations

import io
import re
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from ..models import ClosingDoc, Evidence, QuarantineItem
from .common import KNOWN_CURRENCIES, clean_bin, normalize_currency, parse_amount

MAX_BYTES = 50 * 1024 * 1024
HEADER_ROWS = 25

# IS ESF status codes and the words the portal and 1C print for them
_VALID = {"CREATED", "DELIVERED", "CONFIRMED", "НЕ ПРОСМОТРЕН", "НЕПРОСМОТРЕН", "ДОСТАВЛЕН", "ПОДТВЕРЖДЕН", "ПРИНЯТ", "ПОДПИСАН"}
_WAITING = {"NOT_VIEWED", "WAITING_CUSTOMER_CONFIRMATION", "WAITING_CUSTOMER_REVOKE_CONFIRMATION", "IN_TERMINATING",
            "НА ПОДТВЕРЖДЕНИИ", "ОЖИДАЕТ ПОДТВЕРЖДЕНИЯ"}
_INVALID_PREFIX = ("CANCEL", "REVOKED", "DECLINED", "DELETED", "FAILED", "DRAFT", "TERMINATED", "IMPORTED", "IN_QUEUE",
                   "IN_PROCESSING", "SEND_TO_ISGO", "WAIT_BIOMETRICS", "АННУЛИР", "ОТОЗВАН", "ОТКЛОН", "УДАЛ", "ОШИБ", "ЧЕРНОВИК",
                   "РАСТОРГ", "ИМПОРТ", "В ОЧЕРЕДИ", "В ОБРАБОТКЕ")


def state_of(kind: str, status: str) -> str:
    """valid | not_stated | unsigned | invalid. An act counts only after the customer confirmed it; an ESF is valid
    from the moment it is registered, even if nobody opened it."""
    s = re.sub(r"\s+", " ", (status or "").strip().upper().replace("Ё", "Е"))
    if not s:
        return "not_stated"
    if s.startswith(_INVALID_PREFIX):
        return "invalid"
    if s in _WAITING:
        return "unsigned"
    if s in _VALID:
        return "unsigned" if kind == "avr" and s not in ("CONFIRMED", "ПОДТВЕРЖДЕН", "ПРИНЯТ", "ПОДПИСАН") else "valid"
    return "unsigned"          # an unknown status is never treated as proof


def _doc_id(kind: str, reg: str, number: str, loc: str) -> str:
    return f"{kind.upper()} {reg or number or loc}"


# ---------------------------------------------------------------- XML
def _local(tag: Any) -> str:
    return tag.rpartition("}")[2] if isinstance(tag, str) else ""


def _child(el: ET.Element | None, name: str) -> ET.Element | None:
    return next((c for c in el if _local(c.tag) == name), None) if el is not None else None


def _text(el: ET.Element | None, *path: str) -> str:
    for name in path:
        el = _child(el, name)
    return re.sub(r"\s+", " ", el.text).strip() if el is not None and el.text else ""


def _day(text: str) -> date | None:
    from .common import parse_date
    try:
        return parse_date(text) if text else None
    except ValueError:
        return None


def _party(doc: ET.Element, group: str, item: str) -> tuple[str, tuple[str, ...]]:
    people = [p for p in (_child(doc, group) if _child(doc, group) is not None else []) if _local(p.tag) == item]
    bins = [clean_bin(_text(p, k)) for p in people for k in ("tin", "branchTin")]
    return next((_text(p, "name") for p in people if _text(p, "name")), ""), tuple(dict.fromkeys(b for b in bins if b))


def _parse_xml_doc(el: ET.Element, kind: str, rel: str, n: int, reg: str, status: str) -> ClosingDoc:
    """Raises ValueError with a reason."""
    reg = _text(el, "registrationNumber") or reg
    status = status or _text(el, "invoiceStatus") or _text(el, "status")
    if kind == "esf":
        number, issued, day = _text(el, "num"), _text(el, "date"), _text(el, "turnoverDate")
        (seller, sb), (buyer, bb) = _party(el, "sellers", "seller"), _party(el, "customers", "customer")
        body, total_tag = _child(el, "productSet"), "totalPriceWithTax"
    else:
        number, issued, day = _text(el, "number"), _text(el, "date"), _text(el, "performedDate")
        (seller, sb), (buyer, bb) = _party(el, "senders", "sender"), _party(el, "recipients", "recipient")
        body, total_tag = _child(el, "worksPerformed"), "totalSumWithTax"
    total = _text(body, total_tag)
    if not total:
        raise ValueError(f"no {total_tag} in the document")
    amount = parse_amount(total, machine=True)
    currency = normalize_currency(_text(body, "currencyCode")) or "KZT"
    if currency not in KNOWN_CURRENCIES:
        raise ValueError(f"unknown currency {currency!r}")
    if not (sb or seller) or not (bb or buyer):
        raise ValueError("no seller or no customer in the document")
    doc_type = _text(el, "invoiceType").upper()
    if amount <= 0 and doc_type != "ADDITIONAL_INVOICE":
        raise ValueError(f"total is {amount}")
    related = _child(el, "relatedInvoice")
    loc = f"document {reg or number or n}"
    quote = " | ".join(x for x in (number and f"№ {number}", day or issued, seller, " ".join(sb), "→", buyer, " ".join(bb),
                                   f"{amount} {currency}", status) if x)
    return ClosingDoc(_doc_id(kind, reg, number, f"{rel} {n}"), kind, amount, currency, Evidence(rel, loc, quote[:300]), number, reg,
                      _day(issued), _day(day) or _day(issued), seller, buyer, sb, bb, False, status, state_of(kind, status), doc_type,
                      (_text(related, "registrationNumber"), _text(related, "num")))


def _xml_root(data: bytes) -> ET.Element:
    if b"<!DOCTYPE" in data.replace(b"\x00", b"").upper() or b"<!ENTITY" in data.replace(b"\x00", b"").upper():
        raise ValueError("XML with a DOCTYPE is refused")
    return ET.fromstring(data)


def parse_xml(data: bytes, rel: str) -> tuple[list[ClosingDoc], list[QuarantineItem]]:
    docs: list[ClosingDoc] = []
    q: list[QuarantineItem] = []
    try:
        root = _xml_root(data)
    except (ET.ParseError, ValueError) as exc:
        return [], [QuarantineItem(rel, "file", f"unreadable XML: {exc}"[:200])]

    def visit(el: ET.Element, reg: str, status: str) -> None:
        name = _local(el.tag)
        kind = ("esf" if name == "invoice" and _child(el, "productSet") is not None else
                "avr" if name == "awp" and _child(el, "worksPerformed") is not None else "")
        if kind:
            n = len(docs) + len(q) + 1
            try:
                docs.append(_parse_xml_doc(el, kind, rel, n, reg, status))
            except ValueError as exc:
                q.append(QuarantineItem(rel, f"document {_text(el, 'registrationNumber') or reg or n}", f"{kind.upper()}: {exc}"))
            return
        reg = _text(el, "registrationNumber") or reg            # invoiceInfo / awpInfo around the document
        status = _text(el, "invoiceStatus") or _text(el, "status") or status
        for c in el:
            if _local(c.tag) in ("invoiceBody", "awpBody") and (c.text or "").lstrip().startswith("<"):
                try:
                    visit(_xml_root(c.text.strip().encode("utf-8") if "encoding" not in c.text[:100] else
                                    re.sub(r"^\s*<\?xml[^>]*\?>", "", c.text).strip().encode("utf-8")), reg, status)
                except (ET.ParseError, ValueError) as exc:
                    q.append(QuarantineItem(rel, f"document {reg or '?'}", f"unreadable document body: {exc}"[:200]))
            else:
                visit(c, reg, status)

    try:
        visit(root, "", "")
    except RecursionError:
        return [], [QuarantineItem(rel, "file", "XML is nested too deeply")]
    if not docs and not q:
        q.append(QuarantineItem(rel, "file", "no ESF or AVR found in the XML"))
    return docs, q


# ---------------------------------------------------------------- Excel / CSV register
_COLS = {
    "reg": (r"^рег\w*\.?\s*(номер|№)", r"^(№|номер)\s*(эсф|эавр|авр)$", r"^регистрационный номер"),
    "number": (r"^(исходящий )?(номер|№)( счета?-фактуры| документа| акта| учетной системы)?$", r"^номер сч"),
    "day": (r"дата совершения оборота", r"дата (выполнения|оказания)", r"^дата оборота"),
    "issued": (r"^дата( выписки| документа| эсф| акта| счета-фактуры)?$", r"^дата выписки"),
    "status": (r"^статус", r"^состояние"),
    "type": (r"^тип", r"^вид документа"),
    "currency": (r"^валюта", r"^код валюты"),
    "seller_bin": (r"(бин|иин).*(поставщик|исполнител|отправител|продав)", r"(поставщик|исполнител|отправител|продав).*(бин|иин)"),
    "buyer_bin": (r"(бин|иин).*(получател|покупател|заказчик)", r"(получател|покупател|заказчик).*(бин|иин)"),
    "cp_bin": (r"^(бин|иин)\s*[/ ]?\s*(бин|иин)?( контрагента)?$", r"^контрагент.*(бин|иин)"),
    "seller": (r"^(наименование )?(поставщик|исполнител|отправител|продав)\w*$",),
    "buyer": (r"^(наименование )?(получател|покупател|заказчик)\w*$",),
    "cp": (r"^(наименование )?контрагент\w*$",),
    "total": (r"с учетом (косвенных налогов|ндс)", r"^(сумма|стоимость|всего|итого).* с ндс", r"^итого( с ндс)?$", r"^общая (сумма|стоимость)$",
              r"^всего$"),
}


def _norm(v: Any) -> str:
    return re.sub(r"\s+", " ", str(v if v is not None else "").lower().replace("ё", "е")).strip(" :*\n")


def register_header(cells: list[Any]) -> dict[str, int] | None:
    """Column map if the row is a header of an ESF / AVR register. A bank statement never has these columns together."""
    found: dict[str, int] = {}
    for i, c in enumerate(cells):
        t = _norm(c)
        if not t:
            continue
        for key, patterns in _COLS.items():
            if key not in found and any(re.search(p, t) for p in patterns):
                found[key] = i
                break
    party = found.keys() & {"seller_bin", "buyer_bin", "cp_bin", "seller", "buyer", "cp"}
    return found if "total" in found and "reg" in found and party and found.keys() & {"day", "issued"} else None


def _rows(data: bytes, name: str, limit: int | None = None):
    """(locator, cells) of every sheet / line."""
    if data[:2] == b"PK":                         # also an .xlsx saved with the .xls extension
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(data), data_only=True, read_only=True)
        for ws in wb.worksheets:
            for n, vals in enumerate(ws.iter_rows(values_only=True), start=1):
                if n > (limit or 50_000):
                    break
                yield f"sheet {ws.title}, row {n}", list(vals)
    elif name.lower().endswith(".csv"):
        from .bank_csv import _decode, _detect_delimiter, _split
        lines = _decode(data).splitlines()[:limit]
        delim = _detect_delimiter(lines)
        for n, raw in enumerate(lines, start=1):
            yield f"line {n}", _split(raw, delim)
    else:
        raise ValueError("old .xls format: open it in Excel and save as .xlsx")


def is_register_bytes(data: bytes, name: str) -> bool:
    try:
        return any(register_header(cells) for _, cells in _rows(data, name, HEADER_ROWS))
    except Exception:  # noqa: BLE001 - not a register, let the statement reader explain what is wrong
        return False


def _cell_day(v: Any) -> date | None:
    from .bank_csv import to_date
    try:
        return to_date(v)
    except (ValueError, TypeError, OverflowError):
        return None


def parse_register(data: bytes, rel: str) -> tuple[list[ClosingDoc], list[QuarantineItem]]:
    docs: list[ClosingDoc] = []
    q: list[QuarantineItem] = []
    head: dict[str, int] | None = None
    title = ""
    default_kind = "esf"
    try:
        for loc, cells in _rows(data, rel):
            if not any(_norm(c) for c in cells):
                continue
            new = register_header(cells)
            if new:
                head = new
                words = " ".join([title, rel.lower(), *(_norm(c) for c in cells)])
                default_kind = "avr" if re.search(r"\b(э?авр|акт\w*|awp)\b", words) and "эсф" not in words else "esf"
                continue
            if head is None:
                title += " " + " ".join(_norm(c) for c in cells)
                continue

            def cell(key: str) -> Any:
                i = head.get(key)
                return cells[i] if i is not None and i < len(cells) else None

            txt = {k: re.sub(r"\s+", " ", str(cell(k) if cell(k) is not None else "")).strip()
                   for k in ("reg", "number", "status", "type", "currency", "seller", "buyer", "cp")}
            if not txt["reg"] and not txt["number"]:
                continue                           # totals and signatures under the table
            raw = " | ".join(str(c) for c in cells if _norm(c))[:300]
            try:
                from .bank_csv import to_decimal
                amount = to_decimal(cell("total"))
                if amount is None:
                    raise ValueError("no total")
                currency = normalize_currency(txt["currency"]) or "KZT"
                if currency not in KNOWN_CURRENCIES:
                    raise ValueError(f"unknown currency {currency!r}")
                typ = txt["type"].lower()
                doc_type = ("ADDITIONAL_INVOICE" if "доп" in typ or "additional" in typ else
                            "FIXED_INVOICE" if "испр" in typ or "fixed" in typ else "ORDINARY_INVOICE")
                if amount <= 0 and doc_type != "ADDITIONAL_INVOICE":
                    raise ValueError(f"total is {amount}")
            except ValueError as exc:
                q.append(QuarantineItem(rel, loc, f"register row: {exc}", raw))
                continue
            kind = "avr" if re.search(r"\bэ?авр\b|акт", typ) else default_kind
            cp_bin = clean_bin(cell("cp_bin"))
            sb, bb = clean_bin(cell("seller_bin")), clean_bin(cell("buyer_bin"))
            seller, buyer = txt["seller"], txt["buyer"]
            unknown = not (sb or bb or seller or buyer)
            if unknown:
                seller = buyer = txt["cp"]
                sb = bb = cp_bin
            docs.append(ClosingDoc(_doc_id(kind, txt["reg"], txt["number"], loc), kind, amount, currency, Evidence(rel, loc, raw),
                                   txt["number"], txt["reg"], _cell_day(cell("issued")), _cell_day(cell("day")) or _cell_day(cell("issued")),
                                   seller, buyer, (sb,) if sb else (), (bb,) if bb else (), unknown, txt["status"],
                                   state_of(kind, txt["status"]), doc_type))
    except Exception as exc:  # noqa: BLE001 - dirty input must never crash
        q.append(QuarantineItem(rel, "file", f"register unreadable: {type(exc).__name__}: {exc}"[:200]))
        return docs, q
    if head is None:
        q.append(QuarantineItem(rel, "file", "no ESF / AVR register header found (need registration number, date, BIN or name, total)"))
    return docs, q


# ---------------------------------------------------------------- folder
def load_closing_docs(folder: Path, registers: list[Path]) -> tuple[list[ClosingDoc], list[QuarantineItem]]:
    """`esf/` (XML and registers), XML next to the statement or in `invoices/`, and registers found in the month folder."""
    folder = Path(folder)
    files = list(registers)
    for sub, exts in ((folder / "esf", (".xml", ".xlsx", ".xlsm", ".xls", ".csv")), (folder, (".xml",)), (folder / "invoices", (".xml",))):
        if sub.is_dir():
            files += [p for p in sub.iterdir() if p.is_file() and p.suffix.lower() in exts and not p.name.startswith("~$")]
    docs: list[ClosingDoc] = []
    q: list[QuarantineItem] = []
    for p in sorted(dict.fromkeys(files)):
        rel = p.relative_to(folder).as_posix()
        try:
            if p.stat().st_size > MAX_BYTES:
                q.append(QuarantineItem(rel, "file", "larger than 50 MB"))
                continue
            data = p.read_bytes()
            d, dq = parse_xml(data, rel) if p.suffix.lower() == ".xml" else parse_register(data, rel)
        except Exception as exc:  # noqa: BLE001
            d, dq = [], [QuarantineItem(rel, "file", f"closing documents unreadable: {type(exc).__name__}: {exc}"[:200])]
        docs += d
        q += dq
    return docs, q
