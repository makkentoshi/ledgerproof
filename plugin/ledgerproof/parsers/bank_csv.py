"""Bank statement parser: CSV and Excel (.xlsx), RU/EN/KZ-bank headers, messy amounts.

The format-independent table logic lives here (`parse_table`); `bank_xlsx.py` only turns a workbook
into rows. Supported layouts:
  * one signed amount column (Сумма / Сумма операции / Amount), or two columns Приход / Расход
    (credit / debit -> signed amount, outflow negative);
  * metadata rows above the real header (title, account, period, opening/closing balance, currency) —
    the header row is searched in the first HEADER_SCAN_ROWS rows;
  * optional Контрагент / БИН-ИИН / КНП / Назначение платежа columns (merged into the description so the
    engine can see the counterparty name, document numbers and the tax code);
  * opening/closing balance in the header area, as a table row, or in a footer.
Anything that cannot be read goes to the quarantine list with a reason; nothing here raises on bad input.
"""

from __future__ import annotations

import csv
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from ..models import Evidence, QuarantineItem, Statement, Transaction
from .common import KNOWN_CURRENCIES, amount_currency, clean_bin, normalize_currency, parse_amount, parse_date

HEADER_SCAN_ROWS = 25

ALIASES = {
    "date": {"дата", "date", "дата операции", "transaction date", "дата и время", "дата/время",
             "дата и время операции", "дата проводки", "дата транзакции", "дата совершения операции",
             "дата платежа", "booking date", "value date"},
    "desc": {"описание", "description", "назначение", "назначение платежа", "details", "детали",
             "детали операции", "описание операции", "назначение платежа/детали", "payment details",
             "purpose", "комментарий"},
    "amount": {"сумма", "amount", "сумма операции", "сумма транзакции", "сумма в валюте счета",
               "сумма в тенге", "сумма платежа"},
    "credit": {"приход", "поступление", "поступления", "кредит", "credit", "зачисление", "зачисления",
               "сумма прихода", "сумма поступления", "по кредиту", "income", "money in"},
    "debit": {"расход", "списание", "списания", "дебет", "debit", "сумма расхода", "сумма списания",
              "по дебету", "expense", "money out"},
    "cur": {"валюта", "currency", "валюта счета"},
    "oamount": {"сумма в валюте операции", "original amount", "orig amount", "сумма в валюте",
                "сумма в оригинальной валюте"},
    "ocur": {"валюта операции", "original currency", "orig currency", "оригинальная валюта"},
    "cp": {"контрагент", "получатель", "плательщик", "получатель/плательщик", "плательщик/получатель",
           "наименование контрагента", "наименование получателя", "наименование плательщика", "counterparty",
           "beneficiary", "отправитель"},
    "bin": {"бин/иин контрагента", "бин/иин", "иин/бин", "бин", "иин", "бин контрагента", "иин контрагента",
            "бин/иин получателя", "бин/иин плательщика", "бин/иин отправителя"},
    "knp": {"кнп", "код назначения платежа", "knp"},
    "balance": {"остаток", "остаток на счете", "баланс", "balance"},
}
OPENING_RE = re.compile(r"входящ\w*\s+остаток|остаток\s+на\s+начало|сальдо\s+на\s+начало|баланс\s+на\s+начало|"
                        r"opening\s+balance|beginning\s+balance", re.I)
CLOSING_RE = re.compile(r"исходящ\w*\s+остаток|остаток\s+на\s+конец|сальдо\s+на\s+конец|баланс\s+на\s+конец|"
                        r"closing\s+balance|ending\s+balance", re.I)
# A dated row is a balance only when the cell says nothing else: "Closing balance of INV-77" is a payment purpose.
BALANCE_ONLY_RE = re.compile(rf"\s*(?:{OPENING_RE.pattern}|{CLOSING_RE.pattern})(?:\s+(?:на|on|as\s+of))?[\s\d.,:/()+−–-]*"
                             r"(?:[A-Z]{3}|₸|тг\.?|тенге)?[\s)]*", re.I)
TOTALS_RE = re.compile(r"^\s*(итого|всего|итоги|total|totals|оборот)", re.I)
CUR_LABEL_RE = re.compile(r"^\s*валюта(?:\s+сч[её]та)?\s*[:：]?\s*(.*)$", re.I)
AMOUNT_AFTER_COLON = re.compile(r"[:：=]\s*([-+−–]?\s*\d[\d\s  .,]*\d|\d)")
_DASHES = {"", "-", "—", "–", "−", "n/a", "нет"}


# ---------------------------------------------------------------- cell helpers
def cell_text(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, datetime):
        return v.strftime("%d.%m.%Y %H:%M:%S") if (v.hour or v.minute or v.second) else v.strftime("%d.%m.%Y")
    if isinstance(v, date):
        return v.strftime("%d.%m.%Y")
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, float):
        return str(int(v)) if v == int(v) else f"{v:.2f}"
    return re.sub(r"\s+", " ", str(v).replace("﻿", "")).strip()


def to_decimal(v: Any) -> Decimal | None:
    """None for blank / dash cells; raises ValueError for text that is not a number."""
    if v is None or isinstance(v, bool):
        if isinstance(v, bool):
            raise ValueError(f"bad amount {v!r}")
        return None
    if isinstance(v, Decimal):
        return v
    if isinstance(v, (int, float)):
        try:
            return Decimal(repr(v)) if isinstance(v, float) else Decimal(v)
        except InvalidOperation as exc:
            raise ValueError(f"bad amount {v!r}") from exc
    if isinstance(v, (datetime, date)):
        raise ValueError(f"bad amount {v!r}")
    s = cell_text(v)
    if s.lower() in _DASHES:
        return None
    return parse_amount(s)


def to_date(v: Any) -> date:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    if isinstance(v, (int, float)) and not isinstance(v, bool) and 20000 < v < 80000:   # Excel serial date
        from openpyxl.utils.datetime import from_excel
        return from_excel(v).date()
    return parse_date(cell_text(v))


def _norm_key(c: Any) -> str:
    return re.sub(r"\s+", " ", cell_text(c).lower().replace("ё", "е")).strip(" :*")


def header_map(cells: list[Any]) -> dict[str, int]:
    mapping: dict[str, int] = {}
    for i, c in enumerate(cells):
        key = _norm_key(c)
        if not key:
            continue
        short = re.split(r"[,(]", key)[0].strip()     # "Приход, KZT" / "Расход (тенге)"
        for canon, names in ALIASES.items():
            if (key in names or short in names) and canon not in mapping:
                mapping[canon] = i
                break
    return mapping


def is_header(m: dict[str, int]) -> bool:
    return "date" in m and ("amount" in m or "credit" in m or "debit" in m)


def _is_blank_row(cells: list[Any]) -> bool:
    return all(not cell_text(c).strip(" ;\t,") for c in cells)


def _looks_like_date(v: Any) -> bool:
    try:
        to_date(v)
        return not (isinstance(v, (int, float)) and not isinstance(v, bool))
    except (ValueError, TypeError, OverflowError):
        return False


def _balance_value(cells: list[Any], label_idx: int, amount_idx: int | None) -> Decimal | None:
    """Number belonging to a balance label: 'Остаток ...: 1 000,00' in the same cell, else next numeric cell."""
    m = AMOUNT_AFTER_COLON.search(cell_text(cells[label_idx]))
    if m:
        try:
            return parse_amount(m.group(1))
        except ValueError:
            pass
    order = list(range(label_idx + 1, len(cells)))
    if amount_idx is not None and amount_idx in order:
        order.remove(amount_idx)
        order.insert(0, amount_idx)
    for i in order:
        c = cells[i]
        if _looks_like_date(c):
            continue
        try:
            v = to_decimal(c)
        except ValueError:
            continue
        if v is not None:
            return v
    return None


def _find_balance(cells: list[Any], amount_idx: int | None) -> tuple[str, Decimal | None] | None:
    for i, c in enumerate(cells):
        t = cell_text(c)
        if not t or len(t) > 100:
            continue
        kind = "opening" if OPENING_RE.search(t) else ("closing" if CLOSING_RE.search(t) else None)
        if kind:
            return kind, _balance_value(cells, i, amount_idx)
    return None


def _balance_rows(rows: list, first: int, header: dict[str, int]) -> set[int]:
    """Indexes of the table rows that state a balance. The purpose text is written by third parties, so a row with a
    date is a balance only if its text is nothing but the label, it is the first or last row of the table, and the
    statement does not state that balance anywhere else. Every other dated row is an operation."""
    date_i, amount_i = header["date"], header.get("amount")
    plain: set[int] = set()
    dated: list[tuple[int, str]] = []
    stated = {b[0] for _, cells, _r in rows[:first] if (b := _find_balance(cells, None)) and b[1] is not None}
    body = [i for i in range(first + 1, len(rows)) if not _is_blank_row(rows[i][1])]
    for i in body:
        cells = rows[i][1]
        bal = _find_balance(cells, amount_i)
        if not bal:
            continue
        date_t = cell_text(cells[date_i]) if date_i < len(cells) else ""
        if not date_t or OPENING_RE.search(date_t) or CLOSING_RE.search(date_t):
            plain.add(i)
            stated.add(bal[0])
        elif any(BALANCE_ONLY_RE.fullmatch(cell_text(c)) for c in cells):
            dated.append((i, bal[0]))
    operations = [i for i in body if i not in plain]
    ends = {operations[0], operations[-1]} if operations else set()
    kinds = [k for _, k in dated]
    return plain | {i for i, k in dated if i in ends and k not in stated and kinds.count(k) == 1}


def _find_currency(cells: list[Any]) -> str | None:
    for i, c in enumerate(cells):
        m = CUR_LABEL_RE.match(cell_text(c))
        if not m:
            continue
        val = m.group(1).strip()
        if not val:
            val = next((cell_text(x) for x in cells[i + 1:] if cell_text(x)), "")
        cur = normalize_currency(val)
        if cur in KNOWN_CURRENCIES:
            return cur
    return None


# ---------------------------------------------------------------- table parser
def parse_table(name: str, rows: list[tuple[str, list[Any], str | None]], lenient_footer: bool = False,
                ) -> tuple[Statement | None, list[QuarantineItem]]:
    """rows: (locator, cells, original_line_or_None). Never raises."""
    q: list[QuarantineItem] = []
    header: dict[str, int] | None = None
    hdr_i = -1
    for i, (_, cells, _raw) in enumerate(rows[:HEADER_SCAN_ROWS]):
        m = header_map(cells)
        if is_header(m):
            header, hdr_i = m, i
            break
    if header is None:
        first = next((" | ".join(cell_text(c) for c in cells if cell_text(c)) for _, cells, _r in rows
                      if not _is_blank_row(cells)), "")
        q.append(QuarantineItem(name, "file", "no recognizable header (need date and amount or credit/debit "
                                f"columns in the first {HEADER_SCAN_ROWS} rows)", first[:200]))
        return None, q

    txs: list[Transaction] = []
    opening = closing = None
    account_cur: str | None = None
    two_cols = "credit" in header or "debit" in header
    balance_rows = _balance_rows(rows, hdr_i, header)

    def cell(cells: list[Any], key: str) -> Any:
        i = header.get(key)
        return cells[i] if i is not None and i < len(cells) else None

    def canonical_raw(cells: list[Any], date_t: str, amount_t: str) -> str:
        used = {header.get(k) for k in ("date", "amount", "credit", "debit")}
        others = [cell_text(c) for i, c in enumerate(cells) if i not in used and cell_text(c)]
        return "\t".join([date_t, amount_t] + others)

    for hi, (loc, cells, line) in enumerate(rows):
        if _is_blank_row(cells):
            continue
        if hi < hdr_i:                      # header area: balances, currency, otherwise just metadata text
            bal = _find_balance(cells, None)
            if bal:
                kind, val = bal
                if kind == "opening" and opening is None:
                    opening = val
                elif kind == "closing":
                    closing = val
                continue
            cur = _find_currency(cells)
            if cur:
                account_cur = account_cur or cur
                continue
            if any(_looks_like_date(c) for c in cells) and any(
                    _safe_number(c) not in (None,) for c in cells if not _looks_like_date(c)):
                q.append(QuarantineItem(name, loc, "row before header", line or "\t".join(cell_text(c) for c in cells)))
            continue
        if hi == hdr_i:
            continue
        if is_header(header_map(cells)):    # repeated header (page break in the export)
            continue

        bal = _find_balance(cells, header.get("amount")) if hi in balance_rows else None
        if bal:
            kind, val = bal
            if val is None:
                q.append(QuarantineItem(name, loc, f"{kind} balance row without a readable number",
                                        line or "\t".join(cell_text(c) for c in cells)))
                continue
            cur_t = normalize_currency(cell_text(cell(cells, "cur")))
            if cur_t in KNOWN_CURRENCIES and account_cur is None:
                account_cur = cur_t
            if kind == "opening":
                opening = val
            else:
                closing = val
            continue

        non_empty = [cell_text(c) for c in cells if cell_text(c)]
        if TOTALS_RE.match(non_empty[0]) and not _looks_like_date(cell(cells, "date")):
            continue                        # "Итого оборотов ..." footer

        date_t = cell_text(cell(cells, "date"))
        amount_t = ""
        amount: Decimal | None = None
        try:
            try:
                day = to_date(cell(cells, "date"))
            except (ValueError, TypeError, OverflowError) as exc:
                if lenient_footer and len(non_empty) <= 2 and not any(
                        _safe_number(cell(cells, k)) not in (None,) for k in ("amount", "credit", "debit")):
                    continue                # free-text footer ("Сформировано ...", signature line)
                raise ValueError(str(exc) if "invalid date" in str(exc) else f"invalid date {date_t!r}") from exc

            amt_cell = cell(cells, "amount")
            credit = debit = None
            if two_cols:
                credit, debit = _amount_cells(cell(cells, "credit"), cell(cells, "debit"), loc_ok=True)
            if credit or debit:
                if credit and debit:
                    raise ValueError("both credit (Приход) and debit (Расход) filled in one row")
                amount = abs(credit) if credit else -abs(debit)
            elif "amount" in header:
                a = to_decimal(amt_cell)
                if a is None:
                    raise ValueError("empty amount")
                amount = a
            else:
                raise ValueError("empty or zero amount in credit/debit columns")
            amount_t = format(amount, "f")

            if "cur" not in header and account_cur is None:
                # no currency column/label: '-12 500,00 ₸' / '$45.00' in the amount cell names the account currency
                account_cur = next((c for c in (amount_currency(cell_text(cell(cells, k)))
                                                for k in ("amount", "credit", "debit")) if c), None)
            cur = normalize_currency(cell_text(cell(cells, "cur"))) or account_cur or "KZT"
            if cur not in KNOWN_CURRENCIES:
                raise ValueError(f"unknown currency code {cur!r}")
            oa = to_decimal(cell(cells, "oamount")) if cell_text(cell(cells, "oamount")) else None
            oc = normalize_currency(cell_text(cell(cells, "ocur")))
            oamount: Decimal | None = None
            ocur: str | None = None
            if oa is not None or oc:
                if oc and oc not in KNOWN_CURRENCIES:
                    raise ValueError(f"unknown original currency code {oc!r}")
                if oa:
                    oamount, ocur = abs(oa), oc or None
        except ValueError as exc:
            if not amount_t:
                try:        # best effort: keep the signed amount so the balance gap can be attributed to this row
                    cr, db = _amount_cells(cell(cells, "credit"), cell(cells, "debit"), loc_ok=True) if two_cols else (None, None)
                    a = abs(cr) if cr else (-abs(db) if db else (to_decimal(cell(cells, "amount")) if "amount" in header else None))
                    amount, amount_t = a, format(a, "f") if a is not None else ""
                except ValueError:
                    amount_t = " / ".join(cell_text(cell(cells, k)) for k in ("amount", "credit", "debit")
                                          if cell_text(cell(cells, k)))
            raw = line if (line is not None and not two_cols) else canonical_raw(cells, date_t, amount_t)
            q.append(QuarantineItem(name, loc, str(exc), raw, amount))
            continue

        purpose, cp, knp = (cell_text(cell(cells, k)) for k in ("desc", "cp", "knp"))
        parts = [p for p in (cp if cp and cp.lower() not in purpose.lower() else "", purpose) if p]
        desc = " — ".join(parts)
        if knp and re.fullmatch(r"\d{3}", knp):
            desc += f" (КНП {knp})"
        account_cur = account_cur or cur
        quote = line.strip() if line is not None else " | ".join(non_empty)
        txs.append(Transaction(
            id=f"TX{len(txs) + 1:03d}", date=day, description=desc, amount=amount, currency=cur,
            evidence=Evidence(name, loc, quote[:300]),
            original_amount=oamount, original_currency=ocur if oamount is not None else None,
            counterparty_bin=clean_bin(cell(cells, "bin"))))

    return Statement(name, account_cur or "KZT", opening, closing, txs), q


def _safe_number(v: Any) -> Decimal | None:
    try:
        return to_decimal(v)
    except ValueError:
        return Decimal("NaN")      # non-numeric junk still counts as "something is in the amount cell"


def _amount_cells(credit: Any, debit: Any, loc_ok: bool) -> tuple[Decimal | None, Decimal | None]:
    c = to_decimal(credit)
    d = to_decimal(debit)
    return (c or None), (d or None)


# ---------------------------------------------------------------- CSV reader
def _decode(data: bytes) -> str:
    """Bytes -> text. Excel's 'Unicode text' export is UTF-16 (with BOM, sometimes without); never raises."""
    if data[:3] == b"\xef\xbb\xbf":
        return data[3:].decode("utf-8", errors="replace")
    utf16 = "utf-16" if data[:2] in (b"\xff\xfe", b"\xfe\xff") else None      # the BOM decides the byte order
    if utf16 is None and b"\x00" in data[:4096]:                              # BOM-less UTF-16: NULs on one parity
        head = data[:4096]
        even, odd = head[0::2].count(0), head[1::2].count(0)
        if max(even, odd) > len(head) // 4:
            utf16 = "utf-16-le" if odd > even else "utf-16-be"
    if utf16:
        return data.decode(utf16, errors="replace").lstrip("\ufeff").replace("\x00", "")
    for enc in ("utf-8-sig", "utf-8", "cp1251"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("cp1251", errors="replace")


def _detect_delimiter(lines: list[str]) -> str:
    sample = next((ln for ln in lines if ln.strip()), "")
    counts = {d: sample.count(d) for d in (";", ",", "\t")}
    best = max(counts, key=counts.get)
    if counts[best] > 0:
        # metadata rows above the header often have fewer separators: prefer the row that looks like a header
        for ln in lines[:HEADER_SCAN_ROWS]:
            for d in (";", ",", "\t"):
                if ln.count(d) >= 2 and is_header(header_map(_split(ln, d))):
                    return d
        return best
    try:
        return csv.Sniffer().sniff("\n".join(lines[:10])).delimiter
    except csv.Error:
        return ";"


def _split(line: str, delim: str) -> list[str]:
    try:
        return next(csv.reader([line], delimiter=delim), [])
    except csv.Error:
        return line.split(delim)


def parse_csv(path: Path) -> tuple[Statement | None, list[QuarantineItem]]:
    name = path.name
    try:
        data = path.read_bytes()
    except OSError as exc:
        return None, [QuarantineItem(name, "file", f"cannot read file: {exc}")]
    if not data.strip():
        return None, [QuarantineItem(name, "file", "empty file")]
    lines = _decode(data).splitlines()
    delim = _detect_delimiter(lines)
    rows = [(f"line {n}", _split(raw, delim), raw) for n, raw in enumerate(lines, start=1)]
    return parse_table(name, rows)


def parse_statement(path: Path) -> tuple[Statement | None, list[QuarantineItem]]:
    """Parse a statement file (.csv, .xlsx or a 1C exchange .txt). Never raises; returns (statement or None, quarantine)."""
    path = Path(path)
    try:
        if path.suffix.lower() in (".xlsx", ".xlsm"):
            from .bank_xlsx import parse_xlsx
            return parse_xlsx(path)
        if path.suffix.lower() == ".txt":
            from .bank_1c import parse_1c
            return parse_1c(path)
        return parse_csv(path)
    except Exception as exc:  # noqa: BLE001 - dirty input must never crash
        return None, [QuarantineItem(path.name, "file", f"statement parser failed: {type(exc).__name__}: {exc}"[:200])]
