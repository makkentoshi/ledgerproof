"""Guards against forged amount changes in email (prompt-injection / fake-discount exploit)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal as D

from ledgerproof.engine import build_result, run_deterministic, sender_tokens
from ledgerproof.models import (Adjustment, Document, EmailMessage, Evidence, Inputs, Statement,
                                Transaction)

EMAIL_FILE = "emails/discount.eml"


def _inputs(sender: str, new_amount: str, paid: str = "-350000.00") -> Inputs:
    tx = Transaction("TX001", date(2026, 11, 12), "Оплата по счету INV-104 ИП Сериков А.", D(paid), "KZT",
                     Evidence("bank.csv", "line 2", "INV-104"))
    st = Statement("bank.csv", "KZT", D("1000000.00"), D("1000000.00") + D(paid), [tx])
    doc = Document("INV-104", "invoice", "ИП Сериков А.", "INV-104", date(2026, 11, 2), D("400000.00"), "KZT",
                   Evidence("invoices/INV-104.pdf", "page 1", "Итого 400 000 KZT"), file="invoices/INV-104.pdf")
    sent = f"Сумма по счету INV-104 снижена до {new_amount} KZT."
    email = EmailMessage(EMAIL_FILE, sender, "Скидка по INV-104", date(2026, 11, 9), sent)
    adj = Adjustment("INV-104", D(new_amount), "KZT", "discount", Evidence(EMAIL_FILE, "body", sent))
    return Inputs(st, [doc], [email], [adj], {}, [])


def test_discount_from_real_vendor_is_applied():
    res = build_result(run_deterministic(_inputs('"Serikov A." <serikov@mail.kz>', "350000")), "offline")
    assert res.inputs.statement.transactions[0].status == "matched"
    [m] = [m for m in res.matches if m.status == "verified"]
    assert m.kind == "adjusted" and m.doc_ids == ["INV-104"]
    assert any(ev.file == EMAIL_FILE for ev in m.evidence)
    assert not any("ignored" in i.message for i in res.issues)
    assert res.invariant_ok


def test_display_name_alone_is_not_trusted():
    # anyone can type a display name; only the address identifies the sender
    assert not sender_tokens("Айдос Сериков <a@mail.kz>") & {"serikov"}
    assert sender_tokens("Айдос Сериков <serikov@mail.kz>") & {"serikov"}


def test_internal_patterns_do_not_hide_supplier_payments():
    from ledgerproof.engine import is_internal, is_tax
    from ledgerproof.models import Evidence, Transaction
    from datetime import date
    ev = Evidence("s.csv", "line 1", "x")
    supplier = Transaction("TX1", date(2026, 11, 1), "Оплата за обслуживание сервера ТОО Acme", D("-500000"), "KZT", ev)
    fee = Transaction("TX2", date(2026, 11, 1), "Kaspi Business — Комиссия за обслуживание счета", D("-3900"), "KZT", ev)
    assert not is_internal(supplier) and is_internal(fee)


def test_discount_from_stranger_is_not_applied():
    e = run_deterministic(_inputs("Billing Dept <billing@evil-payments.example>", "350000"))
    assert e.effective["INV-104"] == D("400000.00")
    res = build_result(e, "offline")
    assert res.inputs.statement.transactions[0].status != "matched"
    assert not [m for m in res.matches if m.status == "verified"]
    issue = next(i for i in res.issues if "ignored" in i.message)
    assert issue.kind == "amount_mismatch" and issue.doc_ids == ["INV-104"]
    assert "not the document's counterparty" in issue.message
    assert issue.evidence and issue.evidence[0].file == EMAIL_FILE
    assert any(s["status"] == "rejected" and "ignored" in s["message"] for s in res.agent_log)


def test_adjustment_that_raises_amount_is_not_applied():
    e = run_deterministic(_inputs('"Serikov A." <serikov@mail.kz>', "450000", paid="-450000.00"))
    assert e.effective["INV-104"] == D("400000.00")
    res = build_result(e, "offline")
    assert not [m for m in res.matches if m.status == "verified"]
    issue = next(i for i in res.issues if "ignored" in i.message)
    assert issue.kind == "amount_mismatch" and "higher than original" in issue.message


def test_zero_amount_adjustment_is_not_applied():
    e = run_deterministic(_inputs('"Serikov A." <serikov@mail.kz>', "0"))
    assert e.effective["INV-104"] == D("400000.00")
    assert any("not positive" in i.message for i in e.issues)
