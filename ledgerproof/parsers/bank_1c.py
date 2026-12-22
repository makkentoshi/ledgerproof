"""Bank statement in the 1C exchange format (`1CClientBankExchange`, a .txt file). Never raises.

This is what Kazakhstani banks offer as "export for 1C". Both dialects are read:
  * Kazakhstan, version 2.00: ПлательщикНаименование / БИН_ИИН / ИИК, СуммаПриход / СуммаРасход, КНП;
  * the original 1.0x standard: Плательщик1 / ПлательщикИНН / ПлательщикСчет, Сумма, ДатаСписано / ДатаПоступило.

Real files differ from the textbook, so the reader expects: keys in any letter case; `СекцияДокумент` nested inside
another `СекцияДокумент` (Colvir); `КодНазначениеПлатежа` as well as `КодНазначенияПлатежа`; one balance section per
day; a payment purpose broken over several lines; UTF-8, Windows-1251 or DOS encoding.

Direction is never guessed: it comes from СуммаПриход / СуммаРасход or from our own account being the payer or the
recipient. Otherwise the document goes to quarantine. The purpose text is written by the counterparty, so a second,
different value for a sum, date or account inside one document is a reason for quarantine, not an update.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path

from ..models import Evidence, QuarantineItem, Statement, Transaction
from .common import KNOWN_CURRENCIES, clean_bin, normalize_currency, parse_amount, parse_date

MARKER = "1cclientbankexchange"
MAX_BYTES = 20 * 1024 * 1024
_KEY_RE = re.compile(r"\s*([А-Яа-яЁёA-Za-z_][\w ]{0,60}?)\s*=(.*)", re.S)
# currency digits inside a 20-digit account of the original standard
_ACCOUNT_CODES = {"398": "KZT", "643": "RUB", "810": "RUB", "840": "USD", "978": "EUR", "826": "GBP", "156": "CNY"}

_IN, _OUT, _SUM = "суммаприход", "суммарасход", "сумма"
_PAYER_ACC = ("плательщикиик", "плательщиксчет", "плательщикрасчсчет")
_PAYEE_ACC = ("получательиик", "получательсчет", "получательрасчсчет")
_PAYER_NAME = ("плательщикнаименование", "плательщик1", "плательщик")
_PAYEE_NAME = ("получательнаименование", "получатель1", "получатель")
_PAYER_ID = ("плательщикбин_иин", "плательщикиин", "плательщикбин", "плательщикинн")
_PAYEE_ID = ("получательбин_иин", "получательиин", "получательбин", "получательинн")
_PURPOSE = "назначениеплатежа"
_KNP = ("кодназначенияплатежа", "кодназначениеплатежа", "кнп")
_NUMBER = ("номердокумента", "номер")
_CRITICAL = frozenset({_IN, _OUT, _SUM, "датаоперации", "датадокумента", "дата", "датасписано", "датапоступило",
                       *_PAYER_ACC, *_PAYEE_ACC})
_TEXT_KEYS = re.compile(r"назначениеплатежа\s?\d*|плательщик\d?|получатель\d?|\w+наименование")


@dataclass
class _Section:
    line: int
    fields: dict[str, str] = field(default_factory=dict)
    conflicts: list[str] = field(default_factory=list)

    def first(self, keys: tuple[str, ...]) -> str:
        return next((self.fields[k] for k in keys if self.fields.get(k)), "")


def _same(key: str, a: str, b: str) -> bool:
    if a == b:
        return True
    try:
        return key in (_IN, _OUT, _SUM) and parse_amount(a, machine=True) == parse_amount(b, machine=True)      # 100000 and 100000.00
    except ValueError:
        return False


def decode(data: bytes) -> str:
    from .bank_csv import _decode
    text = _decode(data)
    if "секция" not in text.casefold():        # Кодировка=DOS: the marker is Latin, the keys are not
        dos = data.decode("cp866", errors="replace")
        if "секция" in dos.casefold():
            return dos
    return text


def is_1c_bytes(data: bytes) -> bool:
    """The marker is the first non-empty line. UTF-16 files have NULs between the letters."""
    head = data[:400].replace(b"\x00", b"").decode("latin-1").lstrip("ï»¿ÿþ \r\n\t")
    return head.casefold().startswith(MARKER)


def is_1c_file(path: Path) -> bool:
    try:
        with open(path, "rb") as f:
            return is_1c_bytes(f.read(400))
    except OSError:
        return False


def _read_sections(text: str) -> tuple[_Section, list[_Section], list[tuple[_Section, bool]], bool]:
    """-> (file header, balance sections, [(document, closed)], end-of-file marker seen)."""
    header, balances, docs = _Section(1), [], []
    cur, last_key, in_doc, ended = header, "", False, False
    for n, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        low = line.casefold().replace(" ", "")
        if not line or low == MARKER:
            continue
        if low == "конецфайла":
            ended = True
            break
        if low.startswith("секциярасчсчет") and not in_doc:
            cur, last_key = _Section(n), ""
            balances.append(cur)
            continue
        if low == "конецрасчсчет" and not in_doc:
            cur, last_key = header, ""
            continue
        if low.startswith("секциядокумент="):
            if not in_doc:                      # a nested section (Colvir) continues the open document
                cur, in_doc = _Section(n), True
            last_key = ""
            continue
        if low == "конецдокумента":
            if in_doc:
                docs.append((cur, True))
            cur, last_key, in_doc = header, "", False
            continue
        m = _KEY_RE.fullmatch(raw)
        key = re.sub(r"\s+", "", m.group(1)).casefold().replace("ё", "е") if m else ""
        if not m:
            if in_doc and _TEXT_KEYS.fullmatch(last_key or ""):     # a long text broken over several lines
                cur.fields[last_key] = f"{cur.fields[last_key]} {line}".strip()
            continue
        value = re.sub(r"\s+", " ", m.group(2)).strip()
        old = cur.fields.get(key)
        if old and value and key in _CRITICAL and in_doc and not _same(key, old, value):
            cur.conflicts.append(m.group(1).strip())
        if not old:
            cur.fields[key] = value
        last_key = key
    if in_doc:
        docs.append((cur, False))
    return header, balances, docs, ended


def _money(text: str) -> Decimal | None:
    return parse_amount(text, machine=True) if text.strip() else None


def _account(text: str) -> str:
    return re.sub(r"\s+", "", text or "").upper()


def _currency(header: _Section, balances: list[_Section], account: str) -> str:
    for s in (*balances, header):
        cur = normalize_currency(s.first(("валюта", "валютасчета", "кодвалюты")))
        cur = _ACCOUNT_CODES.get(cur, cur)
        if cur in KNOWN_CURRENCIES:
            return cur
    if re.fullmatch(r"\d{20}", account):
        return _ACCOUNT_CODES.get(account[5:8], "KZT")
    return account[7:10] if account[7:10] in KNOWN_CURRENCIES else "KZT"    # KZ86 125 KZT 5004100100


def _signed_amount(d: _Section, account: str) -> Decimal:
    """Money in is positive. Raises ValueError when the file does not say which way the money moved."""
    credit, debit = _money(d.fields.get(_IN, "")), _money(d.fields.get(_OUT, ""))
    if credit and debit:
        raise ValueError("both СуммаПриход and СуммаРасход are filled in")
    if credit or debit:
        return credit if credit else -debit      # a reversal has a negative sum and keeps its sign
    total = _money(d.fields.get(_SUM, ""))
    if not total:
        raise ValueError("no amount in the document")
    ours_out = bool(account) and account in {_account(d.fields.get(k, "")) for k in _PAYER_ACC}
    ours_in = bool(account) and account in {_account(d.fields.get(k, "")) for k in _PAYEE_ACC}
    if ours_out == ours_in:                      # neither side is ours, or both are
        ours_out, ours_in = bool(d.fields.get("датасписано")), bool(d.fields.get("датапоступило"))
    if ours_out == ours_in:
        raise ValueError("direction unknown: no СуммаПриход / СуммаРасход and our account is not on one side")
    return -total if ours_out else total


def _day(d: _Section, incoming: bool) -> date:
    own = ("датапоступило", "датасписано") if incoming else ("датасписано", "датапоступило")
    text = d.first(("датаоперации", *own, "датавалютирования", "датадокумента", "дата"))
    if not text:
        raise ValueError("no operation date")
    return parse_date(text)


def _purpose(d: _Section) -> str:
    return d.fields.get(_PURPOSE) or " ".join(d.fields[f"{_PURPOSE}{i}"] for i in range(1, 7) if d.fields.get(f"{_PURPOSE}{i}"))


def _balances(sections: list[_Section], name: str) -> tuple[Decimal | None, Decimal | None, Decimal | None, Decimal | None,
                                                          list[QuarantineItem]]:
    """Opening, closing, total in, total out. Daily sections are joined; days that do not connect are reported."""
    q: list[QuarantineItem] = []
    rows = []
    for s in sections:
        vals: dict[str, Decimal | None] = {}
        for k in ("начальныйостаток", "конечныйостаток", "всегопоступило", "всегосписано"):
            try:
                vals[k] = _money(s.fields.get(k, ""))
            except ValueError as exc:
                vals[k] = None
                q.append(QuarantineItem(name, f"line {s.line}", f"unreadable balance: {exc}"))
        try:
            day = parse_date(s.fields.get("датаначала", ""))
        except ValueError:
            day = None
        rows.append((day, s.line, vals))
    if not rows:
        return None, None, None, None, q
    if all(r[0] for r in rows):
        rows.sort(key=lambda r: (r[0], r[1]))
    for (_, _, a), (day, line, b) in zip(rows, rows[1:]):
        prev, nxt = a["конечныйостаток"], b["начальныйостаток"]
        if prev is not None and nxt is not None and prev != nxt:
            q.append(QuarantineItem(name, f"line {line}", f"balance sections do not connect: {prev} at the end of the previous "
                                    f"section, {nxt} at the start of {day or 'the next one'} — a day may be missing"))

    def total(key: str) -> Decimal | None:
        vals = [r[2][key] for r in rows]
        return sum(vals, Decimal("0")) if all(v is not None for v in vals) else None

    return rows[0][2]["начальныйостаток"], rows[-1][2]["конечныйостаток"], total("всегопоступило"), total("всегосписано"), q


def parse_1c(path: Path) -> tuple[Statement | None, list[QuarantineItem]]:
    path = Path(path)
    name = path.name
    try:
        if path.stat().st_size > MAX_BYTES:
            return None, [QuarantineItem(name, "file", "1C file larger than 20 MB — not a monthly bank statement")]
        data = path.read_bytes()
    except OSError as exc:
        return None, [QuarantineItem(name, "file", f"cannot read file: {exc}")]
    if not is_1c_bytes(data):
        return None, [QuarantineItem(name, "file", "not a 1C exchange file (no 1CClientBankExchange in the first line)")]

    header, balances, docs, ended = _read_sections(decode(data))
    accounts = list(dict.fromkeys(a for a in (_account(s.fields.get("расчсчет", "")) for s in balances) if a))
    if not accounts and header.fields.get("расчсчет"):
        accounts = [_account(header.fields["расчсчет"])]
    if len(accounts) > 1:
        return None, [QuarantineItem(name, "file", f"the file holds {len(accounts)} different accounts: export each account "
                                     "to its own file", ", ".join(accounts))]
    account = accounts[0] if accounts else ""
    if not balances and not docs:
        return None, [QuarantineItem(name, "file", "1C exchange file without balances and documents")]

    currency = _currency(header, balances, account)
    opening, closing, total_in, total_out, q = _balances(balances, name)
    txs: list[Transaction] = []
    seen_in = seen_out = Decimal("0")
    all_amounts_known = True
    bank = owner = ""
    for d, closed in docs:
        number = d.first(_NUMBER)
        loc = f"line {d.line}" + (f", document {number}" if number else "")
        day_text = d.first(("датаоперации", "датадокумента", "дата"))
        amount: Decimal | None = None
        try:
            amount = _signed_amount(d, account)
            if d.conflicts:
                amount = None
                raise ValueError(f"two different values for {', '.join(dict.fromkeys(d.conflicts))} in one document")
            if not closed:
                amount = None
                raise ValueError("the document is cut off (no КонецДокумента)")
            day = _day(d, amount > 0)
        except ValueError as exc:
            all_amounts_known &= amount is not None
            if amount is not None:
                seen_in, seen_out = seen_in + max(amount, Decimal("0")), seen_out + max(-amount, Decimal("0"))
            # the signed amount stays second, so a balance gap can be attributed to this document
            raw = "\t".join([day_text or "—", format(amount, "f") if amount is not None else "—",
                             d.first(_PAYER_NAME), d.first(_PAYEE_NAME), _purpose(d)])
            q.append(QuarantineItem(name, loc, str(exc), raw, amount))
            continue
        if d.fields.get(_IN) or d.fields.get(_OUT):
            # a reversal (negative sum) is booked by the bank in its own column
            seen_in += _money(d.fields.get(_IN, "")) or Decimal("0")
            seen_out += _money(d.fields.get(_OUT, "")) or Decimal("0")
        else:
            seen_in, seen_out = seen_in + max(amount, Decimal("0")), seen_out + max(-amount, Decimal("0"))

        outgoing = amount < 0
        if account and account in {_account(d.fields.get(k, "")) for k in _PAYER_ACC + _PAYEE_ACC}:
            outgoing = account in {_account(d.fields.get(k, "")) for k in _PAYER_ACC}    # right name also for a reversal
        other, other_id = (_PAYEE_NAME, _PAYEE_ID) if outgoing else (_PAYER_NAME, _PAYER_ID)
        bank = bank or d.fields.get("плательщикбанкнаименование" if outgoing else "получательбанкнаименование", "")
        if account and account in {_account(d.fields.get(k, "")) for k in _PAYER_ACC + _PAYEE_ACC}:
            owner = owner or clean_bin(d.first(_PAYER_ID if outgoing else _PAYEE_ID))
        cp, purpose, knp = d.first(other), _purpose(d), d.first(_KNP)
        desc = " — ".join(p for p in (cp if cp.lower() not in purpose.lower() else "", purpose) if p) or f"document {number or '?'}"
        if re.fullmatch(r"\d{3}", knp):
            desc += f" (КНП {knp})"
        quote = " | ".join(p for p in (day.strftime("%d.%m.%Y"), format(amount, "f"), cp, d.first(other_id), purpose,
                                       f"КНП {knp}" if knp else "") if p)
        txs.append(Transaction(id=f"TX{len(txs) + 1:03d}", date=day, description=desc, amount=amount, currency=currency,
                               evidence=Evidence(name, loc, quote[:300]), counterparty_bin=clean_bin(d.first(other_id))))

    if not ended:
        q.append(QuarantineItem(name, "end of file", "no КонецФайла: the export may be cut off"))
    if all_amounts_known:
        for label, stated, got in (("ВсегоПоступило", total_in, seen_in), ("ВсегоСписано", total_out, seen_out)):
            if stated is not None and abs(stated) != abs(got):
                q.append(QuarantineItem(name, "balance section", f"{label} is {stated}, but the documents add up to {got} — "
                                        "a document may be missing"))
    return Statement(name, currency, opening, closing, txs, bank=bank, owner_bin=owner), q
