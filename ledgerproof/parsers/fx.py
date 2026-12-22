"""FX rate table loader."""

from __future__ import annotations

import csv
from datetime import date
from decimal import Decimal
from pathlib import Path

from .common import parse_amount, parse_date


def load_fx_rates(path: Path) -> dict[tuple[date, str], Decimal]:
    rates: dict[tuple[date, str], Decimal] = {}
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return rates
    for row in csv.reader(text.splitlines(), delimiter=";"):
        if len(row) < 3:
            continue
        try:
            rates[(parse_date(row[0]), row[1].strip().upper())] = parse_amount(row[2], machine=True)
        except ValueError:
            continue  # header or bad row
    return rates


def rate_on(rates: dict[tuple[date, str], Decimal], day: date, cur: str) -> Decimal | None:
    """Rate on `day`, else the nearest earlier date; None if unknown."""
    cur = cur.upper()
    if (day, cur) in rates:
        return rates[(day, cur)]
    earlier = [d for (d, c) in rates if c == cur and d <= day]
    return rates[(max(earlier), cur)] if earlier else None
