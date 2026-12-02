"""Shared parsing helpers."""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

KNOWN_CURRENCIES = {"KZT", "USD", "EUR", "RUB", "GBP", "CNY", "TRY", "AED", "KGS", "UZS", "JPY", "CHF"}

_WS = re.compile(r"[\s   ]+")


def parse_amount(text: str) -> Decimal:
    """Parse '-1 450 000,00', '+450 000.00', '1,234.50' ... into Decimal. Raises ValueError."""
    s = _WS.sub("", text or "")
    s = s.replace("−", "-").replace("–", "-").replace("—", "-")
    if not s:
        raise ValueError("empty amount")
    sign = ""
    if s[0] in "+-":
        sign, s = s[0], s[1:]
    if not s or not re.fullmatch(r"[\d.,]+", s):
        raise ValueError(f"bad amount {text!r}")
    if "," in s and "." in s:
        dec = "," if s.rfind(",") > s.rfind(".") else "."
        thou = "." if dec == "," else ","
        s = s.replace(thou, "").replace(dec, ".")
    elif "," in s:
        s = s.replace(",", "") if s.count(",") > 1 else s.replace(",", ".")
    elif s.count(".") > 1:
        s = s.replace(".", "")
    try:
        value = Decimal(s)
    except InvalidOperation as exc:
        raise ValueError(f"bad amount {text!r}") from exc
    return -value if sign == "-" else value


def parse_date(text: str) -> date:
    s = (text or "").strip()
    for fmt in ("%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"invalid date {text!r}")
