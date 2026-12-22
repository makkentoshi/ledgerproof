"""Payments against closing documents (ESF and AVR). Deterministic, Decimal only, nothing is sent to Claude.

An invoice for payment says "please pay"; an ESF or a signed act says "the deal is closed". So this check is separate
from invoice matching and runs only when the folder contains ESF / AVR.

  1. Corrected invoices replace the original, additional ones change its sum, an act and an ESF of the same deal count
     once, revoked documents count never.
  2. A document and a payment belong together when the counterparty's BIN is the same (or, if a side has no BIN, the
     name) and the money fits: one to one, one to several, several to one. The nearest date wins.
  3. What is left is compared per counterparty in total: paid 500 000, documents for 300 000, 200 000 to ask for.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from itertools import combinations
from typing import TYPE_CHECKING

from .models import ClosingDoc, Coverage, Issue, Match, QuarantineItem, Transaction

if TYPE_CHECKING:
    from .engine import Engine

CENT = Decimal("0.01")
DOC_BEFORE = timedelta(days=120)    # paid after the work: the document is older than the payment
DOC_AFTER = timedelta(days=60)      # prepayment: the document comes later
PAIR_DAYS = 31                      # an act and the ESF of the same deal
RECENT_DAYS = 15                    # a payment this close to the end of the month may simply be too fresh
MAX_COMBO = 12


@dataclass
class Bundle:
    """One closed deal: an ESF, an act, or both, with corrections applied."""
    docs: list[ClosingDoc]
    amount: Decimal
    used: bool = False

    @property
    def main(self) -> ClosingDoc:
        return self.docs[0]

    @property
    def day(self) -> date | None:
        return self.main.day or self.main.issued

    @property
    def proven(self) -> bool:
        return any(d.state in ("valid", "not_stated") for d in self.docs)

    @property
    def ids(self) -> list[str]:
        return [d.id for d in self.docs]


def _same_party(a: ClosingDoc, b: ClosingDoc) -> bool:
    from .engine import names_match
    if a.seller_bins and b.seller_bins:
        return bool(set(a.seller_bins) & set(b.seller_bins)) and (
            not (a.buyer_bins and b.buyer_bins) or bool(set(a.buyer_bins) & set(b.buyer_bins)))
    return names_match(a.seller, b.seller)


def infer_owner(e: "Engine") -> str:
    """BIN of the business: named by the statement, else the one BIN present in every closing document."""
    named = {s.owner_bin for s in e.statements if s.owner_bin}
    if len(named) == 1:
        return named.pop()
    docs = [d for d in e.inp.closing_docs if not d.side_unknown]
    c = Counter(b for d in docs for b in {*d.seller_bins, *d.buyer_bins})
    everywhere = [b for b, n in c.items() if n == len(docs)]
    return everywhere[0] if len(docs) >= 3 and len(everywhere) == 1 else ""


def make_bundles(docs: list[ClosingDoc]) -> list[Bundle]:
    good = [d for d in docs if d.state != "invalid"]
    by_reg = {d.reg_number: d for d in good if d.kind == "esf" and d.reg_number}

    def original(d: ClosingDoc) -> ClosingDoc | None:
        reg, num = d.related
        if reg:
            return by_reg.get(reg)
        return next((o for o in good if num and o.number == num and o is not d and o.kind == "esf" and _same_party(o, d)), None)

    replaced = {id(o) for d in good if d.doc_type == "FIXED_INVOICE" and (o := original(d))}
    bundles = [Bundle([d], d.amount) for d in good if id(d) not in replaced and d.doc_type != "ADDITIONAL_INVOICE"]
    home = {id(b.main): b for b in bundles}
    for d in good:
        if d.doc_type == "ADDITIONAL_INVOICE" and id(d) not in replaced:
            o = original(d)
            if o is not None and id(o) in home and o.currency == d.currency:
                home[id(o)].docs.append(d)
                home[id(o)].amount += d.amount
            elif d.amount > 0:
                bundles.append(Bundle([d], d.amount))
    # an act and an ESF for the same deal
    for act in [b for b in bundles if b.main.kind == "avr"]:
        near = [b for b in bundles if b.main.kind == "esf" and not any(x.kind == "avr" for x in b.docs)
                and b.amount == act.amount and b.main.currency == act.main.currency and _same_party(b.main, act.main)
                and (b.day is None or act.day is None or abs((b.day - act.day).days) <= PAIR_DAYS)]
        if near:
            best = min(near, key=lambda b: abs((b.day - act.day).days) if b.day and act.day else 999)
            best.docs += act.docs
            bundles.remove(act)
    return [b for b in bundles if b.amount > 0]


class ClosingCheck:
    def __init__(self, e: "Engine"):
        self.e = e
        self.owner = infer_owner(e)
        seen: dict[tuple, ClosingDoc] = {}
        docs: list[ClosingDoc] = []
        foreign = 0
        ids: Counter[str] = Counter()
        for d in e.inp.closing_docs:
            key = (d.kind, d.reg_number)
            if d.reg_number and key in seen:          # the same document in XML and in the register
                first = seen[key]
                if first.state == "not_stated" and d.state != "not_stated":
                    first.status, first.state = d.status, d.state
                continue
            if d.reg_number:
                seen[key] = d
            if self.owner and not d.side_unknown and (d.seller_bins and d.buyer_bins) and \
                    self.owner not in d.seller_bins + d.buyer_bins:
                foreign += 1
                e.inp.quarantine.append(QuarantineItem(d.evidence.file, d.evidence.locator,
                                                       f"{d.id} belongs to other companies, not to BIN {self.owner}", d.evidence.quote))
                continue
            ids[d.id] += 1
            if ids[d.id] > 1:
                d.id = f"{d.id}#{ids[d.id]}"
            docs.append(d)
        self.docs = docs
        self.bundles = make_bundles(docs)
        self.dead = [d for d in docs if d.state == "invalid"]
        self.linked: dict[str, list[Bundle]] = {}
        e.say("engine", f"Closing documents: {sum(d.kind == 'esf' for d in docs)} ESF, {sum(d.kind == 'avr' for d in docs)} AVR"
                        + (f", {len(self.dead)} revoked or not issued" if self.dead else "")
                        + (f", {foreign} of other companies set aside" if foreign else ""))

    # ---------- identity ----------
    def _is_party(self, tx: Transaction, d: ClosingDoc) -> bool:
        """Is the other side of this payment the seller (we pay) or the buyer (we are paid) of the document?"""
        from .engine import names_match
        out = tx.amount < 0
        theirs, name = (d.seller_bins, d.seller) if out else (d.buyer_bins, d.buyer)
        ours = d.buyer_bins if out else d.seller_bins
        if self.owner and ours and not d.side_unknown and self.owner not in ours:
            return False
        if tx.counterparty_bin and theirs:
            return tx.counterparty_bin in theirs          # two known BINs decide; a similar name does not
        return names_match(tx.description, name)

    def _near(self, tx: Transaction, day: date | None) -> bool:
        return day is None or tx.date - DOC_BEFORE <= day <= tx.date + DOC_AFTER

    def _fits(self, tx: Transaction, b: Bundle) -> bool:
        return b.main.currency == self.e.cur_of(tx) and self._is_party(tx, b.main) and self._near(tx, b.day)

    def _eligible(self) -> list[Transaction]:
        return [t for t in self.e.txs() if t.status not in ("internal", "duplicate")]

    # ---------- links ----------
    def _take(self, txs: list[Transaction], bundles: list[Bundle]) -> None:
        for b in bundles:
            b.used = True
            for d in b.docs:
                d.direction = "out" if txs[0].amount < 0 else "in"
        for t in txs:
            self.linked[t.id] = bundles

    def link(self) -> None:
        """Exact links. An open payment proven by a closing document becomes matched; runs before the Claude stage."""
        e = self.e
        free = lambda: [t for t in self._eligible() if t.id not in self.linked]      # noqa: E731
        pairs = sorted(((abs((b.day - t.date).days) if b.day else 999, n, k, t, b) for n, t in enumerate(free())
                        for k, b in enumerate(self.bundles) if abs(abs(t.amount) - b.amount) <= CENT and self._fits(t, b)),
                       key=lambda p: p[:3])
        for _, _, _, t, b in pairs:
            if t.id not in self.linked and not b.used:
                self._take([t], [b])
        for t in free():
            cands = [b for b in self.bundles if not b.used and b.amount < abs(t.amount) and self._fits(t, b)][:MAX_COMBO]
            hit = next((c for k in (2, 3) for c in combinations(cands, k) if sum(b.amount for b in c) == abs(t.amount)), None)
            if hit:
                self._take([t], list(hit))
        for b in self.bundles:
            if b.used:
                continue
            cands = [t for t in free() if abs(t.amount) < b.amount and self._fits(t, b)][:MAX_COMBO]
            hit = next((c for k in (2, 3) for c in combinations(cands, k)
                        if len({t.amount < 0 for t in c}) == 1 and sum(abs(t.amount) for t in c) == b.amount), None)
            if hit:
                self._take(list(hit), [b])

        done: set[str] = set()
        for t in e.open_txs():
            bundles = self.linked.get(t.id)
            if not bundles or t.id in done or not all(b.proven for b in bundles):
                continue
            group = [x for x in self._eligible() if self.linked.get(x.id) is bundles]
            if any(x.status is not None for x in group):
                continue
            done.update(x.id for x in group)
            invoice = self._invoice_for(group, bundles)
            docs = [d for b in bundles for d in b.docs]
            why = (f"{' + '.join(str(abs(x.amount)) for x in group)} = {' + '.join(str(b.amount) for b in bundles)} "
                   f"{e.cur_of(t)}, {', '.join(d.id for d in docs)}"
                   + (", same BIN" if t.counterparty_bin and docs[0].seller_bins + docs[0].buyer_bins else ", same name"))
            e.matches.append(Match([x.id for x in group], [d.id for d in docs] + [d.id for d in invoice], "exact" if len(group) == 1
                                   and len(bundles) == 1 else "split", why,
                                   [x.evidence for x in group] + [d.evidence for d in [*docs, *invoice]], status="verified"))
            for x in group:
                x.status = "matched"
            e.used_docs.update(d.id for d in invoice)
            e.say("engine", f"{', '.join(x.id for x in group)} ↔ {', '.join(d.id for d in docs)}: {why}", "verified")

    def _invoice_for(self, txs: list[Transaction], bundles: list[Bundle]) -> list:
        """The invoice for the same deal: the bank line may hide the name, the ESF reveals it."""
        from .engine import names_match
        direction = "out" if txs[0].amount < 0 else "in"
        total = sum((abs(t.amount) for t in txs), Decimal("0"))
        d0 = bundles[0].main
        name = d0.seller if direction == "out" else d0.buyer
        return next(([d] for d in self.e.docs(direction) if self.e.effective[d.id] == total and d.currency == self.e.cur_of(txs[0])
                     and self.e.date_ok(txs[0], d) and names_match(d.vendor if direction == "out" else d.counterparty, name)), [])

    # ---------- per counterparty ----------
    def _who(self, t: Transaction) -> str:
        return t.description.split(" — ")[0].strip()[:80] or t.id

    def report(self) -> list[Coverage]:
        e = self.e
        rows: list[Coverage] = []
        docs_of = {d.id: d for d in e.inp.documents}
        linked_docs = {tid: [docs_of[x] for x in m.doc_ids if x in docs_of] for m in e.matches if m.status == "verified" for tid in m.tx_ids}
        last = max((t.date for t in e.txs()), default=None)
        seen: set[int] = set()
        rest: list[Transaction] = []
        for t in self._eligible():
            direction = "out" if t.amount < 0 else "in"
            bundles = self.linked.get(t.id)
            if bundles:
                if id(bundles) in seen:
                    continue
                seen.add(id(bundles))
                group = [x for x in self._eligible() if self.linked.get(x.id) is bundles]
                docs = [d for b in bundles for d in b.docs]
                ok = all(b.proven for b in bundles)
                waiting = [d.id for d in docs if d.state == "unsigned"]
                kinds = {d.kind for d in docs}
                note = (f"not signed or not confirmed: {', '.join(waiting)}" if waiting else
                        "act only, no ESF" if kinds == {"avr"} else "")
                if any(d.state == "not_stated" for d in docs) and not note:
                    note = "status is not stated in the file"
                d0 = docs[0]
                rows.append(Coverage(d0.counterparty, t.counterparty_bin or next(iter(d0.seller_bins if direction == "out" else d0.buyer_bins), ""),
                                     direction, [x.id for x in group], [d.id for d in docs], "closed" if ok else "unsigned",
                                     sum((abs(x.amount) for x in group), Decimal("0")), sum((b.amount for b in bundles), Decimal("0")),
                                     e.cur_of(t), note))
                continue
            own = linked_docs.get(t.id, [])
            abroad = any(d.currency != e.cur_of(t) for d in own) or bool(t.original_currency and t.original_currency != e.cur_of(t))
            if abroad or (own and all(d.kind == "receipt" for d in own)):
                state = "receipt" if own and all(d.kind == "receipt" for d in own) else "foreign"
                name = (own[0].counterparty or own[0].vendor) if own else self._who(t)
                rows.append(Coverage(name, t.counterparty_bin, direction, [t.id], [d.id for d in own], state,
                                     abs(t.amount), abs(t.amount), e.cur_of(t),
                                     "fiscal receipt attached" if state == "receipt" else "foreign-currency deal: ESF rules differ, not checked"))
                continue
            rest.append(t)

        for group in self._groups(rest):
            t0 = group[0]
            paid = sum((abs(t.amount) for t in group), Decimal("0"))
            fit = [b for b in self.bundles if not b.used and any(self._fits(t, b) for t in group)]
            proven = [b for b in fit if b.proven]
            for b in fit:
                b.used = True
                for d in b.docs:
                    d.direction = "out" if t0.amount < 0 else "in"
            total = sum((b.amount for b in proven), Decimal("0"))
            state = "covered" if total >= paid else "partial" if total else "unsigned" if fit else "missing"
            notes = []
            waiting = [d.id for b in fit if not b.proven for d in b.docs]
            if waiting:
                notes.append(f"not signed or not confirmed: {', '.join(waiting)}")
            for d in self.dead:
                if d.currency == e.cur_of(t0) and any(self._is_party(t, d) and abs(abs(t.amount) - d.amount) <= CENT for t in group):
                    notes.append(f"{d.id} does not count: status {d.status}")
            fresh = [t.id for t in group if last and (last - t.date).days < RECENT_DAYS]
            if fresh and state in ("missing", "partial"):
                notes.append("paid recently, the document may still arrive" if len(fresh) == len(group) else
                             f"{', '.join(fresh)} paid recently, the document may still arrive")
            name = next((d.counterparty for b in fit for d in b.docs if d.counterparty), "") or \
                next((d.counterparty for t in group for d in linked_docs.get(t.id, []) if d.counterparty), "") or self._who(t0)
            rows.append(Coverage(name, t0.counterparty_bin, "out" if t0.amount < 0 else "in", [t.id for t in group],
                                 [d.id for b in fit for d in b.docs], state, paid, total, e.cur_of(t0), "; ".join(notes)))
        for b in self.bundles:
            if not b.used:
                d = b.main
                ours = self.owner and self.owner in d.seller_bins
                d.direction = "in" if ours else "out"
                rows.append(Coverage(d.counterparty, next(iter(d.buyer_bins if ours else d.seller_bins), ""), d.direction, [], b.ids, "unpaid",
                                     Decimal("0"), b.amount, d.currency, "no payment in this statement"))
        return rows

    def _groups(self, txs: list[Transaction]) -> list[list[Transaction]]:
        from .engine import name_tokens
        groups: list[list[Transaction]] = []
        for t in txs:
            def same(o: Transaction) -> bool:
                if (o.amount < 0) != (t.amount < 0) or self.e.cur_of(o) != self.e.cur_of(t):
                    return False
                if o.counterparty_bin and t.counterparty_bin:
                    return o.counterparty_bin == t.counterparty_bin
                a, b = name_tokens(self._who(o)), name_tokens(self._who(t))
                return not (o.counterparty_bin or t.counterparty_bin) and bool(a) and a == b
            home = next((g for g in groups if same(g[0])), None)
            home.append(t) if home else groups.append([t])
        return groups


def issues_for(rows: list[Coverage], e: "Engine") -> list[Issue]:
    """One issue per counterparty that still owes a document (or to whom we owe one)."""
    out = []
    by_id = {t.id: t for t in e.txs()}
    docs = {d.id: d for d in e.inp.closing_docs}
    for r in rows:
        if r.state == "covered" and any(by_id[t].status is None for t in r.tx_ids):
            out.append(Issue("amount_mismatch", list(r.tx_ids), list(r.doc_ids),
                             f"{r.counterparty}: {'paid' if r.direction == 'out' else 'received'} {r.paid} {r.currency}, closing documents "
                             f"for {r.documented} — the sums do not match one to one, please review",
                             [by_id[t].evidence for t in r.tx_ids] + [docs[d].evidence for d in r.doc_ids if d in docs],
                             amount=r.documented - r.paid))
        if r.state not in ("missing", "partial", "unsigned"):
            continue
        gap = r.paid - r.documented
        verb = "Paid" if r.direction == "out" else "Received"
        what = {"missing": "no ESF or act found" if r.direction == "out" else "no ESF or act issued by us found",
                "partial": f"documents only for {r.documented}, {gap} is not covered",
                "unsigned": "the document is not signed or not confirmed yet"}[r.state]
        out.append(Issue("no_closing_document", list(r.tx_ids), list(r.doc_ids),
                         f"{verb} {r.paid} {r.currency}, {r.counterparty}: {what}" + (f" ({r.note})" if r.note else ""),
                         [by_id[t].evidence for t in r.tx_ids] + [docs[d].evidence for d in r.doc_ids if d in docs],
                         amount=gap if r.state == "partial" else r.paid))
    return out
