"""Shared parsing helpers."""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

KNOWN_CURRENCIES = {"KZT", "USD", "EUR", "RUB", "GBP", "CNY", "TRY", "AED", "KGS", "UZS", "JPY", "CHF"}

_WS = re.compile(r"[\s   ]+")


def parse_amount(text: str, machine: bool = False) -> Decimal:
    """Parse '-1 450 000,00', '+450 000.00', '1,234.50' ... into Decimal. Raises ValueError.

    Money has at most two decimals here, so '1,500' and '12.500' are 1500 and 12500. machine=True is for formats where
    a lone separator is always the decimal point (FX tables, XML, 1C): there '502.125' stays 502.125."""
    s = _WS.sub("", text or "")
    s = s.replace("−", "-").replace("–", "-").replace("—", "-")
    if not s:
        raise ValueError("empty amount")
    sign = ""
    if s[0] in "+-":
        sign, s = s[0], s[1:]
    m = _MONEY.fullmatch(s)                 # '₸1200', '1200KZT', '$-45.00', '45,00€', '12500тг.'
    if m and not (sign and m.group(2)) and not (
            m.group(1) and m.group(4) and normalize_currency(m.group(1)) != normalize_currency(m.group(4))):
        sign, s = sign or m.group(2), m.group(3)
    if not s or not re.fullmatch(r"[\d.,]+", s):
        raise ValueError(f"bad amount {text!r}")
    if "," in s and "." in s:
        dec = "," if s.rfind(",") > s.rfind(".") else "."
        thou = "." if dec == "," else ","
        s = s.replace(thou, "").replace(dec, ".")
    elif "," in s or "." in s:
        sep = "," if "," in s else "."
        if s.count(sep) > 1:
            if len(s.rsplit(sep, 1)[1]) != 3:        # '05.12.2026' is a date, not five million
                raise ValueError(f"bad amount {text!r}")
            s = s.replace(sep, "")
        elif not machine and re.fullmatch(r"[1-9]\d{0,2}[.,]\d{3}", s):
            s = s.replace(sep, "")
        else:
            s = s.replace(sep, ".")
    try:
        value = Decimal(s)
    except InvalidOperation as exc:
        raise ValueError(f"bad amount {text!r}") from exc
    return -value if sign == "-" else value


_TIME_TAIL = re.compile(r"[\sT]+\d{1,2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:\s*[+-]\d{2}:?\d{2}|Z)?$")
_CUR_WORDS = {"ТЕНГЕ": "KZT", "ТГ": "KZT", "₸": "KZT", "KZT": "KZT", "ДОЛЛАР": "USD", "ДОЛЛ": "USD", "$": "USD",
              "ЕВРО": "EUR", "€": "EUR", "РУБ": "RUB", "РУБЛЬ": "RUB", "₽": "RUB", "£": "GBP"}


_CUR_TOKEN = r"(?:₸|\$|€|₽|£|KZT|USD|EUR|RUB|GBP|ТЕНГЕ|ТГ\.?|РУБ\.?)"
_MONEY = re.compile(rf"({_CUR_TOKEN})?([+-]?)(\d[\d.,]*?)({_CUR_TOKEN})?", re.I)


def amount_currency(text: str) -> str | None:
    """Currency written next to an amount ('-12 500,00 ₸' -> 'KZT', '$45.00' -> 'USD'); None if absent/unreadable."""
    s = _WS.sub("", text or "").replace("−", "-").replace("–", "-").replace("—", "-").lstrip("+-")
    m = _MONEY.fullmatch(s)
    token = (m.group(1) or m.group(4)) if m else None
    cur = normalize_currency(token) if token else None
    return cur if cur in KNOWN_CURRENCIES else None


def normalize_currency(text: str) -> str:
    """'kzt', 'тенге', '₸' -> 'KZT'. Unknown strings are returned upper-cased (caller validates)."""
    s = (text or "").strip().upper().rstrip(".")
    return _CUR_WORDS.get(s, s)


def clean_bin(value) -> str:
    """12-digit BIN/IIN or ''. Excel drops leading zeros of a number, so 9-11 digits are padded back."""
    if isinstance(value, float) and value == int(value):
        value = int(value)
    digits = re.sub(r"[\s.-]", "", str(value if value is not None else ""))
    if not digits.isdigit() or not 9 <= len(digits) <= 12 or not int(digits):
        return ""
    return digits.zfill(12)


def parse_date(text: str) -> date:
    s = (text or "").strip()
    s = _TIME_TAIL.sub("", s)          # '05.12.2026 14:32:10' / '2026-12-05T14:32' -> date part
    for fmt in ("%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y", "%d.%m.%y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"invalid date {text!r}")
