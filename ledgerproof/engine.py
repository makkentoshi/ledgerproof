"""Deterministic reconciliation engine. All money math lives here (Decimal only)."""

from __future__ import annotations

import re
from datetime import timedelta
from email.utils import parseaddr
from decimal import Decimal
from itertools import combinations

from .models import (CloseResult, Document, Evidence, Inputs, Issue, Match, Transaction)

CENT = Decimal("0.01")
FX_SPREAD_MAX = Decimal("0.03")      # bank FX spread / fees we accept as explainable
DATE_BEFORE = timedelta(days=45)     # a document may be issued up to 45 days before payment
DATE_AFTER = timedelta(days=5)       # ...or a few days after (receipts e-mailed later)

INTERNAL_PATTERNS = [
    # bank-fee wording only: a supplier invoice "за обслуживание сервера" must NOT be hidden as internal
    r"комисси[яи] банка", r"bank fee", r"^\s*service fee",
    r"(комисси\w*|плата) за (обслуживани\w*|ведение) (сч[её]т|карт|пакет)", r"обслуживани\w* (сч[её]та|карты|пакета)",
    r"собственн\w* (счет|депозит)", r"перевод на собственн", r"\bown accounts?\b", r"между своими",
]
# Wording of a transfer between the owner's own accounts (used only to pair two of OUR statements)
TRANSFER_PATTERNS = [r"перев\w*", r"transfer", r"пополнени\w*", r"аударым", r"аудару", r"\bown accounts?\b",
                     r"собственн\w*", r"между сво\w*", r"(со|на) сво\w* (сч[её]т|карт)", r"с карты на карту",
                     r"card to card", r"top[- ]?up"]
TRANSFER_DAYS = 3
# Kazakhstan sole-proprietor taxes and social payments: paid to the state, no supplier document needed
TAX_PATTERNS = [r"\bопв\b", r"\bво\s?смс\b", r"\bвосмс\b", r"\bсо\b.*социальн", r"социальн\w* отчислен",
                r"пенсионн\w* взнос", r"\bипн\b", r"индивидуальн\w* подоходн", r"\bкбк\b", r"\bкнп\s*9\d\d\b"]
# ...unless the text names a supplier: "ТОО БухСервис консультация по ИПН" is a service, not a tax payment
_TAX_CODE_RE = re.compile(r"\bкбк\b|\bкнп\s*9\d\d\b")
_NOT_TAX_RE = re.compile(r"^\W*(?:тоо|too|llp|ltd|llc)\b|консультац|услуг|бухгалтер|обучени|семинар|\bкурс|сопровожден|consult|"
                         r"accounting|training")

_TRANSLIT = str.maketrans({
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e", "ж": "zh", "з": "z",
    "и": "i", "й": "i", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r",
    "с": "s", "т": "t", "у": "u", "ф": "f", "х": "h", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya", "ә": "a", "ғ": "g", "қ": "k",
    "ң": "n", "ө": "o", "ұ": "u", "ү": "u", "һ": "h", "і": "i",
})
# Generic words only: legal forms, payment wording, card-network noise, big cities. No sample-specific names.
_STOP = {"too", "tov", "ip", "inc", "llc", "ltd", "llp", "gmbh", "sarl", "corp", "co", "com", "www",
         "oplata", "oplatu", "po", "schetu", "schetam", "schet", "dogovoru", "invoice", "payment", "pay",
         "the", "and", "for", "p2p", "pos", "card", "purchase",
         "office", "group", "trade", "service", "services", "shop", "market", "store", "company", "studio",
         "almaty", "astana", "san", "francisco", "london", "dublin"}


def q(x: Decimal) -> Decimal:
    return x.quantize(CENT)


def name_tokens(text: str) -> set[str]:
    t = text.lower().translate(_TRANSLIT)
    t = re.sub(r"[^a-z0-9 ]+", " ", t)
    return {w for w in t.split() if len(w) >= 3 and w not in _STOP and not w.isdigit()}


_INITIAL_RE = re.compile(r"([^\W\d_]{3,})\s+([^\W\d_])\.")


def _initials(text: str) -> dict[str, str]:
    """'ИП Ахметов Д.' -> {'ahmetov': 'd'}"""
    return {t: m.group(2).lower().translate(_TRANSLIT)[:1] for m in _INITIAL_RE.finditer(text)
            for t in name_tokens(m.group(1))}


def names_match(text: str, name: str) -> bool:
    """Does the bank text name this counterparty? One shared word is not enough when both sides also have words of
    their own: 'Ахметов Данияр' is not 'Ахметов Айдар', 'Digital Hub' is not 'Digital Ocean'."""
    a, b = name_tokens(text), name_tokens(name)
    both = a & b
    ia, ib = _initials(text), _initials(name)
    for word in both & ia.keys():         # 'Ахметов А.' is 'Ахметов Айдар' and is not 'Ахметов Данияр'
        known = {ib[word]} if word in ib else {w[0] for w in b - both}
        if known:
            return ia[word] in known
    return bool(both) and (both == a or both == b or (len(both) >= 2 and len(both) * 2 > len(b)))


# Generic mailbox / mail-host words: never evidence that a sender is a specific counterparty.
_MAIL_STOP = {"mail", "gmail", "googlemail", "yandex", "outlook", "hotmail", "live", "yahoo", "icloud", "inbox",
              "list", "proton", "protonmail", "example", "billing", "sales", "info", "noreply", "reply",
              "support", "accounts", "accounting", "hello", "contact", "admin", "office", "finance"}


def sender_tokens(sender: str) -> set[str]:
    """Name tokens of an email sender: display name + address local part + domain (minus TLD and mail hosts)."""
    display, addr = parseaddr(sender or "")
    if "@" not in addr:                       # bare name without an address: use the raw header text
        return name_tokens(sender or "") - _MAIL_STOP
    local, _, domain = addr.partition("@")
    host = domain.rsplit(".", 1)[0] if "." in domain else domain
    # the display name is free text anyone can type ("Alma Print" <x@evil.tld>): trust only the address itself
    parts = " ".join([local, host.replace(".", " ")])
    return name_tokens(parts) - _MAIL_STOP


# Mail services anyone can register at: the domain says nothing about who writes.
_PUBLIC_MAIL = {"mail", "gmail", "googlemail", "yandex", "ya", "outlook", "hotmail", "live", "msn", "yahoo", "icloud", "me",
                "inbox", "list", "bk", "internet", "rambler", "proton", "protonmail", "aol", "gmx", "zoho", "tutanota"}
_SECOND_LEVEL = {"com", "co", "org", "net", "gov", "edu", "ac"}
_LEGAL_FORMS = {"too", "tov", "ao", "llc", "ltd", "llp", "inc", "gmbh", "sarl", "corp", "co", "limited"}


def _domain_name(sender: str) -> str:
    """'x@pay.almaprint.com.kz' -> 'almaprint': the part somebody had to register; subdomains are free text."""
    parts = parseaddr(sender or "")[1].lower().rpartition("@")[2].split(".")
    if len(parts) < 2:
        return ""
    return parts[-3] if len(parts) > 2 and parts[-2] in _SECOND_LEVEL else parts[-2]


def _fold(word: str) -> str:
    """One spelling for the usual variants: stroi / stroy, servis / service."""
    return word.replace("y", "i").replace("ce", "s")


def _words(name: str) -> list[str]:
    return re.sub(r"[^a-z0-9]+", " ", name.lower().translate(_TRANSLIT)).split()


def sender_matches(sender: str, doc: Document) -> bool:
    """Does this email come from the document's vendor or counterparty?

    A company is recognised by its own domain (almaprint.kz for "TOO Alma Print"): the mailbox name before @ is chosen
    by the sender and proves nothing. A person may write from a public mail service when the mailbox holds the whole
    name (serikov@mail.kz for "IP Serikov A."). A From header can be forged, so this is a filter, not a proof."""
    domain = _domain_name(sender)
    if not domain:
        return False
    for name in {doc.vendor, doc.counterparty} - {""}:
        words = _words(name)
        if domain in _PUBLIC_MAIL:
            wanted = name_tokens(name)
            if wanted and not _LEGAL_FORMS & set(words) and wanted <= sender_tokens(sender):
                return True
            continue
        words = [_fold(w) for w in words if w not in _LEGAL_FORMS and w != "ip"]
        label = _fold(re.sub(r"[^a-z0-9]", "", domain))
        # "qazaqpack" for "Qazaq Packaging", "amazon" for "Amazon Web Services": whole first word, then in order
        if words and len(label) >= max(3, len(words[0])) and "".join(words).startswith(label):
            return True
    return False


def is_internal(tx: Transaction) -> bool:
    d = tx.description.lower()
    return any(re.search(p, d) for p in INTERNAL_PATTERNS)


_OWN_RE = re.compile(r"свою|своими|свой|собственн|\bown accounts?\b|between own|между сво|өз шот", re.I)


def is_own_wording(tx: Transaction) -> bool:
    """Wording that says the money moves between the owner's own accounts (not merely 'перевод')."""
    return bool(_OWN_RE.search(tx.description))


def is_transfer_wording(tx: Transaction) -> bool:
    d = tx.description.lower()
    return is_internal(tx) or any(re.search(p, d) for p in TRANSFER_PATTERNS)


def is_tax(tx: Transaction) -> bool:
    d = tx.description.lower()
    if _NOT_TAX_RE.search(d) and not _TAX_CODE_RE.search(d):
        return False
    return any(re.search(p, d) for p in TAX_PATTERNS)


_DEAL_RE = re.compile(r"(?<!\w)(?:тоо|ип|ао|too|llp|llc|ltd|inc|gmbh)(?!\w)|услуг|товар|договор|invoice|(?<!\w)inv-?\d|"
                      r"по сч[её]ту|сч[её]т на оплату|(?<!\w)(?:за|for) \w", re.I)


def is_deal_wording(tx: Transaction) -> bool:
    """The text names a company, a contract or what was bought: a customer or supplier, not an own transfer."""
    return not is_own_wording(tx) and bool(_DEAL_RE.search(tx.description))


_REF_RE = re.compile(r"(?:\binv(?:oice)?|\bсч[её]т\w*|\bдоговор\w*|\bакт\w*|\bзаказ\w*|\border|\bbill|№)(?:\s+на\s+оплату)?"
                     r"\s*(?:№|no\.?|#|:|-)?\s*([a-zа-я]{0,6}[-/]?\d[\w/-]*)|\b([a-zа-я]{2,6}-\d[\w/-]*)", re.I)


def other_document_named(a: str, b: str) -> bool:
    """Both texts name a document number and the numbers differ: two purchases, not one charge taken twice."""
    x, y = ({(m.group(1) or m.group(2)).upper().lstrip("-/") for m in _REF_RE.finditer(s)} for s in (a, b))
    return bool(x and y and not x & y)


def mentions_doc(description: str, number: str) -> bool:
    """Document number appears as a whole token (avoids '12' matching dates or amounts)."""
    if len(re.sub(r"\W", "", number)) < 4:
        return False
    return re.search(rf"(?<![\w-]){re.escape(number)}(?![\w-])", description, re.IGNORECASE) is not None


def _amount_in_raw(raw: str) -> Decimal | None:
    """Best-effort amount from a quarantined statement line (third ';'/',' field or first money-looking token)."""
    from .parsers.common import parse_amount
    for part in re.split(r"[;\t]", raw or "")[1:]:
        try:
            v = parse_amount(part)
        except Exception:
            v = None
        if v is not None and v != 0:
            return v
    return None


def rate_on(rates: dict, day, cur: str) -> Decimal | None:
    best = None
    for (d, c), r in rates.items():
        if c == cur and d <= day and (best is None or d > best[0]):
            best = (d, r)
    return best[1] if best else None


class Engine:
    def __init__(self, inputs: Inputs):
        self.inp = inputs
        self.st = inputs.statement
        self.cur = self.st.account_currency if self.st else "KZT"
        # every bank statement of the run; one statement -> [statement] (behaviour identical to single-account)
        self.statements = [x for x in (inputs.statements or [self.st]) if x is not None]
        self.multi = len(self.statements) > 1
        self.acct = {t.id: x for x in self.statements for t in x.transactions}
        self.log: list[dict] = []
        # document ids must be unique: a re-sent copy of INV-1 becomes "INV-1#2" (dedupe_documents flags it)
        seen_ids: dict[str, int] = {}
        for d in inputs.documents:
            n = seen_ids.get(d.id, 0) + 1
            seen_ids[d.id] = n
            if n > 1:
                d.id = f"{d.id}#{n}"
        self.matches: list[Match] = []
        self.issues: list[Issue] = []
        self.used_docs: set[str] = set()
        self.effective: dict[str, Decimal] = {d.id: d.amount for d in inputs.documents}
        self.adj_evidence: dict[str, Evidence] = {}
        self.closing = None           # ClosingCheck, only when the folder has ESF / AVR
        self.coverage: list = []
        self.balance_state = "fail"   # verified | explained | not_checkable | fail

    # ---------- helpers ----------
    def say(self, actor: str, message: str, status: str = "info", **extra) -> None:
        self.log.append({"step": len(self.log) + 1, "actor": actor, "message": message, "status": status, **extra})

    def docs(self, direction: str | None = None) -> list[Document]:
        return [d for d in self.inp.documents if d.id not in self.used_docs
                and (direction is None or d.direction == direction)]

    def txs(self) -> list[Transaction]:
        return self.st.transactions if self.st else []

    def cur_of(self, tx: Transaction) -> str:
        """Account currency of the statement this transaction belongs to."""
        x = self.acct.get(tx.id)
        return x.account_currency if x else self.cur

    def where(self, tx: Transaction) -> str:
        """' [file]' suffix naming the statement file — only when the run has several statements."""
        return f" [{self.acct[tx.id].file}]" if self.multi and tx.id in self.acct else ""

    def open_txs(self) -> list[Transaction]:
        return [t for t in self.txs() if t.status is None]

    def amount_check(self, tx: Transaction, docs: list[Document]) -> tuple[bool, str, Decimal | None, Decimal]:
        """Can these documents explain this transaction's amount? Returns (ok, why, fx_rate, difference)."""
        target = abs(tx.amount)
        cur = self.cur_of(tx)
        if tx.currency and tx.currency != cur:
            return False, f"row currency {tx.currency} differs from account currency {cur}", None, target
        if not docs:
            return False, "no documents", None, target
        curs = {d.currency for d in docs}
        if len(curs) != 1:
            return False, "documents in different currencies", None, target
        doc_cur = curs.pop()
        total = sum((self.effective[d.id] for d in docs), Decimal("0"))
        if doc_cur == cur:
            diff = q(target - total)
            ok = abs(diff) <= CENT
            return ok, f"{q(total)} {doc_cur} vs paid {q(target)} {cur}", None, diff
        if tx.original_currency == doc_cur and tx.original_amount is not None:
            orig = abs(tx.original_amount)
            ok = q(orig) == q(total)
            implied = q(target / orig) if orig else None
            return ok, (f"bank shows {q(orig)} {doc_cur}, documents total {q(total)} {doc_cur}"), implied, Decimal("0")
        rate = rate_on(self.inp.fx_rates, tx.date, doc_cur)   # official rate on the payment date
        if rate is None:
            return False, f"no {doc_cur} rate", None, target
        converted = q(total * rate)
        spread = (target - converted) / converted if converted else Decimal("1")
        # paying: bank sells above the official rate (spread >= 0); receiving: bank buys below it (spread <= 0)
        ok = (Decimal("0") <= spread <= FX_SPREAD_MAX) if tx.amount < 0 else (-FX_SPREAD_MAX <= spread <= Decimal("0"))
        return ok, f"{q(total)} {doc_cur} x {rate} = {converted} {cur}, paid {q(target)} (spread {spread:.2%})", rate, q(target - converted)

    def date_ok(self, tx: Transaction, doc: Document) -> bool:
        return doc.date is None or (tx.date - DATE_BEFORE <= doc.date <= tx.date + DATE_AFTER)

    def link(self, txs: list[Transaction], docs: list[Document], kind: str, why: str,
             rate=None, diff=Decimal("0"), status="verified") -> Match:
        ev = [t.evidence for t in txs] + [d.evidence for d in docs]
        ev += [self.adj_evidence[d.id] for d in docs if d.id in self.adj_evidence]
        m = Match([t.id for t in txs], [d.id for d in docs], kind, why, ev, status=status, fx_rate=rate, difference=diff)
        self.matches.append(m)
        if status == "verified":
            for t in txs:
                t.status = "matched"
            self.used_docs.update(d.id for d in docs)
        return m

    # ---------- passes ----------
    def apply_adjustments(self) -> None:
        """Apply amount changes agreed by email - but only when the counterparty itself sent them.

        Email text is untrusted input: a stranger's "INV-104 reduced to 100 KZT" must not silently
        rewrite what we expect to pay. An adjustment is applied only if the sender's name/address matches
        the document's vendor or counterparty and the new amount is a reduction (0 < new <= original).
        """
        by_num = {d.number.upper(): d for d in self.inp.documents}
        by_file = {m.file: m for m in self.inp.emails}
        for a in self.inp.adjustments:
            d = by_num.get(a.doc_number.upper())
            if not d or a.currency != d.currency:
                continue
            msg = by_file.get(a.evidence.file)
            sender = msg.sender if msg else ""
            if not sender_matches(sender, d):
                why = (f"Amount change for {d.id} ignored: email sender {sender or '(unknown)'} "
                       f"is not the document's counterparty ({d.vendor or d.counterparty})")
            elif not (Decimal("0") < a.new_amount <= d.amount):
                why = (f"Amount change for {d.id} ignored: new amount {a.new_amount} {a.currency} "
                       f"is {'higher than original' if a.new_amount > d.amount else 'not positive'} "
                       f"({d.amount} {d.currency})")
            elif a.doubt:
                why = (f"Amount change for {d.id} not applied: {a.doubt}. If {a.new_amount} {a.currency} was agreed, "
                       "please confirm it with the counterparty")
            else:
                self.effective[d.id] = a.new_amount
                self.adj_evidence[d.id] = a.evidence
                self.say("engine", f"Adjustment from email: {d.id} {d.amount} -> {a.new_amount} {a.currency} "
                                   f"({a.evidence.file}, sender address belongs to the counterparty)")
                continue
            self.issues.append(Issue("amount_mismatch", [], [d.id], why, [a.evidence]))
            self.say("engine", why, "rejected")

    def cross_transfers(self) -> None:
        """Money out of one own account and the same amount into another own account (same currency, within
        TRANSFER_DAYS, transfer wording on at least one side) -> both rows `internal`, one Match with evidence
        from both statement files. Runs only when the folder has several statements."""
        if not self.multi:
            return
        for a in self.open_txs():
            if a.amount >= 0 or a.status is not None:
                continue
            best = None
            for b in self.open_txs():
                if (b.amount <= 0 or b.status is not None or self.acct.get(b.id) is self.acct.get(a.id)
                        or self.cur_of(a) != self.cur_of(b) or q(b.amount) != q(-a.amount)
                        or abs((b.date - a.date).days) > TRANSFER_DAYS
                        or is_deal_wording(a) or is_deal_wording(b)
                        # "Перевод ТОО Альфа за услуги" is a supplier payment, not an own transfer: require
                        # own-account wording on one side, or transfer wording on both sides
                        or not (is_own_wording(a) or is_own_wording(b)
                                or (is_transfer_wording(a) and is_transfer_wording(b)))):
                    continue
                score = abs((b.date - a.date).days) - (2 if is_transfer_wording(a) and is_transfer_wording(b) else 0)
                if best is None or score < best[0]:
                    best = (score, b)
            if not best:
                continue
            b = best[1]
            fa, fb = self.acct[a.id].file, self.acct[b.id].file
            why = (f"transfer between own accounts: {q(-a.amount)} {self.cur_of(a)} out of {fa} ({a.id}, {a.date}) "
                   f"= in to {fb} ({b.id}, {b.date})")
            self.matches.append(Match([a.id, b.id], [], "exact", why, [a.evidence, b.evidence], status="verified"))
            a.status = b.status = "internal"
            a.note = f"transfer to own account {fb} ({b.id}) — no document needed"
            b.note = f"transfer from own account {fa} ({a.id}) — no document needed"
            self.say("engine", f"{a.id} ↔ {b.id} — {why}", "verified")

    def mark_internal(self) -> None:
        for t in self.open_txs():
            # bank-fee wording also appears inside SWIFT income narratives ("correspondent bank fee deducted"):
            # only money going out can be an internal fee / own transfer
            if t.amount < 0 and is_internal(t):
                t.status = "internal"
                t.note = "bank fee / transfer between own accounts — no document needed"
                self.say("engine", f"{t.id} — internal operation: {t.description}")
            elif t.amount < 0 and is_tax(t):   # a tax refund / income mentioning ИПН is not a state payment
                t.status = "internal"
                t.note = ("sole-proprietor taxes and social contributions (OPV/SO/VOSMS/IPN) — "
                          "proven by the state payment receipt, no supplier invoice needed")
                self.say("engine", f"{t.id} — taxes and contributions: {t.description}")

    def one_to_one(self) -> None:
        for t in self.open_txs():
            direction = "out" if t.amount < 0 else "in"
            best = None
            # If the payment names a specific invoice, only that invoice may explain it
            # (a second charge "по счету AP-1101" must not grab AP-1102 by vendor name).
            named = {d.number.upper() for d in self.inp.documents if d.number and mentions_doc(t.description, d.number)}
            for d in self.docs(direction):
                if not self.date_ok(t, d) or (named and d.number.upper() not in named):
                    continue
                ref = mentions_doc(t.description, d.number)
                name = names_match(t.description, d.counterparty or d.vendor)
                if not (ref or name):
                    continue
                ok, why, rate, diff = self.amount_check(t, [d])
                if ok:
                    score = (2 if ref else 0) + (1 if name else 0) - abs((t.date - (d.date or t.date)).days) / 100
                    if best is None or score > best[0]:
                        best = (score, d, why, rate, diff)
            if best:
                _, d, why, rate, diff = best
                kind = "adjusted" if d.id in self.adj_evidence else ("fx" if d.currency != self.cur_of(t) else "exact")
                self.link([t], [d], kind, why, rate, diff)
                self.say("engine", f"{t.id} ↔ {d.id} ({kind}): {why}", "verified")

    def duplicates(self) -> None:
        matched = [t for t in self.txs() if t.status == "matched"]
        for t in self.open_txs():
            if t.amount >= 0:
                continue
            for o in matched:
                if (o.amount == t.amount and name_tokens(o.description) == name_tokens(t.description)
                        and not other_document_named(o.description, t.description)
                        and abs((o.date - t.date).days) <= 2 and self.acct.get(o.id) is self.acct.get(t.id)):
                    t.status = "duplicate"
                    t.note = f"repeat of charge {o.id}"
                    self.issues.append(Issue("duplicate_charge", [t.id, o.id], [],
                                             f"Duplicate charge: {t.id} repeats {o.id} ({t.description}, {t.amount} {t.currency})",
                                             [t.evidence, o.evidence], amount=abs(t.amount)))
                    self.say("engine", f"{t.id} — duplicate charge (repeat of {o.id})", "rejected")
                    break

    def splits(self) -> None:
        for t in self.open_txs():
            direction = "out" if t.amount < 0 else "in"
            cands = [d for d in self.docs(direction) if self.date_ok(t, d)
                     and names_match(t.description, d.counterparty or d.vendor)]
            done = False
            for k in (2, 3):
                for combo in combinations(cands, k):
                    ok, why, rate, diff = self.amount_check(t, list(combo))
                    if ok:
                        self.link([t], list(combo), "split", why, rate, diff)
                        self.say("engine", f"{t.id} ↔ {' + '.join(d.id for d in combo)} (split): {why}", "verified")
                        done = True
                        break
                if done:
                    break

    def dedupe_documents(self) -> None:
        """Same invoice received twice (re-sent by email, scanned again): count it once."""
        seen: dict[tuple, Document] = {}
        for d in self.inp.documents:
            k = (d.direction, frozenset(name_tokens(d.vendor)), d.number.upper(), self.effective[d.id], d.currency)
            if not d.number:
                continue
            if k in seen:
                self.used_docs.add(d.id)
                self.issues.append(Issue("duplicate_document", [], [d.id, seen[k].id],
                                         f"Duplicate document: {d.file or d.id} — copy of {seen[k].number} "
                                         f"({d.vendor}, {self.effective[d.id]} {d.currency}), counted once",
                                         [d.evidence, seen[k].evidence], amount=self.effective[d.id]))
                self.say("engine", f"{d.file or d.id} — copy of document {seen[k].number}, counted once")
            else:
                seen[k] = d

    def multi_payments(self) -> None:
        """One document paid in 2-3 instalments (prepayment + balance)."""
        for d in list(self.docs()):
            sign = -1 if d.direction == "out" else 1
            cands = [t for t in self.open_txs() if (t.amount < 0) == (sign < 0) and self.date_ok(t, d)
                     and self.cur_of(t) == d.currency
                     and (mentions_doc(t.description, d.number) or names_match(t.description, d.counterparty or d.vendor))]
            for k in (2, 3):
                hit = next((c for c in combinations(cands, k)
                            if q(sum((abs(t.amount) for t in c), Decimal("0"))) == q(self.effective[d.id])), None)
                if hit:
                    why = f"{' + '.join(str(abs(t.amount)) for t in hit)} = {q(self.effective[d.id])} {d.currency}"
                    self.link(list(hit), [d], "split", f"partial payments: {why}")
                    self.say("engine", f"{' + '.join(t.id for t in hit)} ↔ {d.id} (partial payments): {why}", "verified")
                    break

    def near_misses(self) -> None:
        """Same counterparty / invoice reference but the amount is slightly off: flag, never auto-match."""
        for t in self.open_txs():
            direction = "out" if t.amount < 0 else "in"
            for d in self.docs(direction):
                if not self.date_ok(t, d):
                    continue
                named = mentions_doc(t.description, d.number)
                if not (named or names_match(t.description, d.counterparty or d.vendor)):
                    continue
                if d.currency == self.cur_of(t):
                    paid = abs(t.amount)
                elif t.original_currency == d.currency and t.original_amount is not None:
                    paid = abs(t.original_amount)       # compare in the invoice currency (e.g. SWIFT fee deducted)
                else:
                    continue
                due = self.effective[d.id]
                gap = q(paid - due)
                if gap == 0:
                    continue
                if abs(gap) <= due * Decimal("0.05"):
                    kind = "underpayment" if gap < 0 else "overpayment"
                    msg = (f"Amount mismatch: {t.id} {paid} vs {d.id} {due} {d.currency} ({kind} {abs(gap)}"
                           f"{', likely an intermediary bank fee' if d.currency != self.cur_of(t) and gap < 0 else ''}) "
                           "— please review, not linked automatically")
                elif gap < 0 and named:
                    msg = (f"Partial payment: {t.id} paid {paid} of {due} {d.currency} on {d.id}, "
                           f"remaining {abs(gap)} — invoice not settled")
                else:
                    continue
                self.issues.append(Issue("amount_mismatch", [t.id], [d.id], msg, [t.evidence, d.evidence], amount=abs(gap)))
                t.note = msg
                self.say("engine", f"{t.id} ≈ {d.id}: {msg}", "rejected")
                break

    def undocumented_duplicates(self) -> None:
        """Same charge twice (amount, normalised descriptor, account, <= 2 days apart) where NEITHER copy has a
        document — `duplicates()` only fires when one copy is matched. Statuses are not touched (both stay
        missing_document): the issue only asks a human to check. A monthly repeat (> 2 days apart) is not flagged."""
        seen: list[Transaction] = []
        for t in self.txs():
            if t.status != "missing_document" or t.amount >= 0:
                continue
            for o in seen:
                same_name = (name_tokens(o.description) == name_tokens(t.description) and (
                    name_tokens(t.description) or o.description.strip().casefold() == t.description.strip().casefold()))
                if (o.amount == t.amount and same_name and abs((o.date - t.date).days) <= 2
                        and not other_document_named(o.description, t.description)
                        and self.acct.get(o.id) is self.acct.get(t.id)):
                    t.note = t.note or f"possible repeat of charge {o.id} — check"
                    self.issues.append(Issue(
                        "duplicate_charge", [t.id, o.id], [],
                        f"Possible duplicate charge — check: {t.id} ({t.date:%d.%m}) repeats {o.id} ({o.date:%d.%m}), "
                        f"{t.description}, {t.amount} {t.currency}{self.where(t)}; neither has a supporting document",
                        [t.evidence, o.evidence], amount=abs(t.amount)))
                    self.say("engine", f"{t.id} — possible duplicate charge (same as {o.id}, no document for either)",
                             "rejected")
                    break
            seen.append(t)

    def finalize(self) -> None:
        self.near_misses()
        if self.closing:              # compares every payment with ESF / AVR and reports per counterparty
            from .closing import issues_for
            self.coverage = self.closing.report()
            found = issues_for(self.coverage, self)
            self.issues += found
            reported = {tid for i in found for tid in i.tx_ids}
        else:
            reported = set()
        for t in self.open_txs():
            if t.id in reported:
                t.status = "missing_document" if t.amount < 0 else "unmatched_income"
                continue
            if t.amount < 0:
                t.status = "missing_document"
                self.issues.append(Issue("missing_document", [t.id], [],
                                         f"No supporting document: {t.date:%d.%m} {t.description} {t.amount} {t.currency}{self.where(t)}",
                                         [t.evidence], amount=abs(t.amount)))
            else:
                t.status = "unmatched_income"
                # a short or partial payment already has its invoice: amount_mismatch covers it
                if any(i.kind == "amount_mismatch" and t.id in i.tx_ids for i in self.issues):
                    continue
                self.issues.append(Issue("unmatched_income", [t.id], [],
                                         f"Income without an invoice: {t.description} {t.amount} {t.currency}{self.where(t)}",
                                         [t.evidence], amount=t.amount))
        self.undocumented_duplicates()
        for d in self.docs():
            label = "Invoice not paid by customer" if d.direction == "in" else "Document present, no payment in statement"
            self.issues.append(Issue("unpaid_document", [], [d.id],
                                     f"{label}: {d.id} {d.vendor if d.direction == 'out' else d.counterparty} {self.effective[d.id]} {d.currency}",
                                     [d.evidence], amount=self.effective[d.id]))
        for qi in self.inp.quarantine:
            self.issues.append(Issue("quarantine", [], [], f"Quarantine: {qi.file} {qi.locator} — {qi.reason}",
                                     [Evidence(qi.file, qi.locator, qi.raw[:120])]))

    def invariant(self) -> tuple[Decimal, bool]:
        if not self.st:
            return Decimal("0"), False
        if not self.multi:
            diff, state, ok = self._invariant_one(self.st, "")
            self.balance_state = state
            self.st.balance_diff, self.st.balance_state = (None if state == "not_checkable" else diff), state
            return diff, ok
        # several accounts: the invariant must hold for EACH statement; the month gets the worst state
        rank = {"verified": 0, "explained": 1, "not_checkable": 2, "fail": 3}
        res = []
        for x in self.statements:
            diff, state, ok = self._invariant_one(x, f"{x.file}: ")
            x.balance_diff, x.balance_state = (None if state == "not_checkable" else diff), state
            res.append((diff, state, ok))
            if state == "fail":
                self.issues.append(Issue("amount_mismatch", [], [],
                                         f"Balance does not reconcile for {x.file}: difference {diff} "
                                         f"{x.account_currency}. Do not close this month.", amount=abs(diff)))
        worst = max(res, key=lambda r: rank[r[1]])
        self.balance_state = worst[1]
        nonzero = [d for d, _, _ in res if d != 0]
        diff = worst[0] if worst[0] != 0 else (nonzero[0] if nonzero else Decimal("0"))
        self.say("system", f"{len(res)} accounts checked separately — month balance: {self.balance_state} "
                           f"(worst account): " + "; ".join(f"{x.file} {r[1]}" for x, r in zip(self.statements, res)),
                 "verified" if self.balance_state == "verified" else "rejected")
        return diff, all(r[2] for r in res)

    def _invariant_one(self, st, label: str) -> tuple[Decimal, str, bool]:
        """Balance invariant of one statement -> (diff, state, ok). label prefixes messages (multi-account)."""
        total = sum((t.amount for t in st.transactions), Decimal("0"))
        statuses_ok = all(t.status for t in st.transactions)
        if st.opening_balance is None or st.closing_balance is None:
            self.say("system", f"{label}Statement has no opening/closing balance — balance cannot be checked (NOT CHECKABLE), "
                               "only transaction statuses were checked", "info")
            return Decimal("0"), "not_checkable", False
        diff = q(st.opening_balance + total - st.closing_balance)
        self.say("system", f"{label}Balance invariant: {st.opening_balance} + ({q(total)}) − {st.closing_balance} = {diff}",
                 "verified" if diff == 0 else "rejected")
        rows = [(qi, qi.amount if qi.amount is not None else _amount_in_raw(qi.raw))
                for qi in self.inp.quarantine if qi.file == st.file]
        rows = [(qi, amt) for qi, amt in rows if amt]
        lines = [f"{qi.locator} ({amt})" for qi, amt in rows]
        quarantined = sum((amt for _, amt in rows), Decimal("0"))
        if diff == 0 and statuses_ok:
            if not (any(amt > 0 for _, amt in rows) and any(amt < 0 for _, amt in rows)):
                return diff, "verified", True
            # money in and money out are both unread: they can cancel out, so 0.00 does not prove the month is complete
            self.issues.append(Issue("amount_mismatch", [], [],
                                     f"{label}Month not closed: the balance is 0.00, but unread rows can cancel each other out: "
                                     f"{', '.join(lines)}. Review them manually.", amount=Decimal("0")))
            self.say("system", f"{label}Balance is 0.00, but quarantined rows {', '.join(lines)} may cancel out — "
                               "manual review needed", "rejected")
            return diff, "explained", True
        # A gap is acceptable only if it is exactly the amount of statement rows we quarantined.
        if lines and q(diff + quarantined) == 0:
            self.issues.append(Issue("amount_mismatch", [], [],
                                     f"{label}Month not closed: difference {diff} is fully explained by quarantined rows: "
                                     f"{', '.join(lines)}. Review them manually.", amount=abs(diff)))
            self.say("system", f"{label}Difference {diff} = quarantined rows {', '.join(lines)} — source found, "
                               "manual review needed", "info")
            return diff, "explained", statuses_ok
        return diff, "fail", False


def run_deterministic(inputs: Inputs) -> Engine:
    e = Engine(inputs)
    if not e.st:
        e.say("system", "Bank statement could not be read — see quarantine", "rejected")
        return e
    e.say("engine", f"Loaded: {len(e.txs())} transactions, {len(inputs.documents)} documents, "
                    f"{len(inputs.emails)} emails, {len(inputs.quarantine)} quarantined")
    if e.multi:
        e.say("engine", f"{len(e.statements)} bank statements in one run: " + "; ".join(
            f"{x.file} ({x.account_currency}, {len(x.transactions)} rows)" for x in e.statements))
    e.apply_adjustments()
    e.dedupe_documents()
    e.cross_transfers()
    e.mark_internal()
    e.one_to_one()
    e.duplicates()
    e.splits()
    e.multi_payments()
    if inputs.closing_docs:
        from .closing import ClosingCheck
        e.closing = ClosingCheck(e)
        e.closing.link()
    return e


def build_result(e: Engine, mode: str) -> CloseResult:
    e.finalize()
    diff, ok = e.invariant()
    return CloseResult(e.inp, e.matches, e.issues, diff, ok, mode, e.log, balance_state=e.balance_state,
                       coverage=e.coverage)
