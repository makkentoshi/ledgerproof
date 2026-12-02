"""Bank statement CSV parser (RU/EN headers, cp1251/utf-8, messy amounts)."""

from __future__ import annotations

import csv
import re
from decimal import Decimal
from pathlib import Path

from ..models import Evidence, QuarantineItem, Statement, Transaction
from .common import KNOWN_CURRENCIES, parse_amount, parse_date

ALIASES = {
    "date": {"дата", "date", "дата операции", "transaction date"},
    "desc": {"описание", "description", "назначение", "назначение платежа", "details"},
    "amount": {"сумма", "amount"},
    "cur": {"валюта", "currency"},
    "oamount": {"сумма в валюте операции", "original amount", "orig amount"},
    "ocur": {"валюта операции", "original currency", "orig currency"},
}
OPENING_RE = re.compile(r"входящий\s+остаток|opening\s+balance", re.I)
CLOSING_RE = re.compile(r"исходящий\s+остаток|closing\s+balance", re.I)


def _decode(data: bytes) -> str:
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


def _header_map(cells: list[str]) -> dict[str, int]:
    mapping: dict[str, int] = {}
    for i, c in enumerate(cells):
        key = re.sub(r"\s+", " ", c.strip().lower().lstrip("﻿"))
        for canon, names in ALIASES.items():
            if key in names and canon not in mapping:
                mapping[canon] = i
    return mapping


def parse_statement(path: Path) -> tuple[Statement | None, list[QuarantineItem]]:
    path = Path(path)
    name = path.name
    q: list[QuarantineItem] = []
    try:
        data = path.read_bytes()
    except OSError as exc:
        return None, [QuarantineItem(name, "file", f"cannot read file: {exc}")]
    if not data.strip():
        return None, [QuarantineItem(name, "file", "empty file")]

    lines = _decode(data).splitlines()
    delim = _detect_delimiter(lines)
    header: dict[str, int] | None = None
    txs: list[Transaction] = []
    opening = closing = None
    account_cur: str | None = None

    def cell(cells: list[str], key: str) -> str:
        i = header.get(key) if header else None
        return cells[i].strip() if i is not None and i < len(cells) else ""

    for n, raw in enumerate(lines, start=1):
        if not raw.strip() or not raw.strip(delim + " \t"):
            continue
        cells = _split(raw, delim)
        m = _header_map(cells)
        if "date" in m and "amount" in m:
            if header is None:
                header = m
            continue  # header or repeated header
        if header is None:
            q.append(QuarantineItem(name, f"line {n}", "row before header", raw))
            continue

        label = " ".join([cell(cells, "date"), cell(cells, "desc")])
        is_open, is_close = bool(OPENING_RE.search(label)), bool(CLOSING_RE.search(label))
        try:
            if is_open or is_close:
                value = parse_amount(cell(cells, "amount"))
                cur = cell(cells, "cur").upper()
                if cur and account_cur is None and cur in KNOWN_CURRENCIES:
                    account_cur = cur
                if is_open:
                    opening = value
                else:
                    closing = value
                continue

            day = parse_date(cell(cells, "date"))
            desc = cell(cells, "desc")
            amount = parse_amount(cell(cells, "amount"))
            cur = cell(cells, "cur").upper() or account_cur or "KZT"
            if cur not in KNOWN_CURRENCIES:
                raise ValueError(f"unknown currency code {cur!r}")
            oa_text, oc_text = cell(cells, "oamount"), cell(cells, "ocur").upper()
            oamount: Decimal | None = None
            ocur: str | None = None
            if oa_text or oc_text:
                if oc_text and oc_text not in KNOWN_CURRENCIES:
                    raise ValueError(f"unknown original currency code {oc_text!r}")
                if oa_text:
                    oamount = abs(parse_amount(oa_text))
                    ocur = oc_text or None
        except ValueError as exc:
            q.append(QuarantineItem(name, f"line {n}", str(exc), raw))
            continue

        account_cur = account_cur or cur
        txs.append(Transaction(
            id=f"TX{len(txs) + 1:03d}", date=day, description=desc, amount=amount, currency=cur,
            evidence=Evidence(name, f"line {n}", raw.strip()),
            original_amount=oamount, original_currency=ocur if oamount is not None else None))

    if header is None:
        q.append(QuarantineItem(name, "file", "no recognizable header (need date and amount columns)"))
        return None, q
    return Statement(name, account_cur or "KZT", opening, closing, txs), q
