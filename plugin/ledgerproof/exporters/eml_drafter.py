"""RFC 5322 unsent drafts (Russian)."""

from __future__ import annotations

import re
from email.message import EmailMessage
from collections import Counter
from email.utils import format_datetime, formataddr
from datetime import datetime, timezone
from pathlib import Path

from ..models import CloseResult
from ._common import STATUS_RU, counts, money, transactions


NEUTRAL_BUSINESS = "Your business"
NEUTRAL_SENDER = "owner@example.invalid"


def business_name(result: CloseResult) -> str:
    """Who signs the drafts: the seller on the run's own sales invoices (direction == "in" -> vendor is the
    business). No sales invoice -> a neutral placeholder, never a name from someone else's data."""
    names = Counter()
    for d in result.inputs.documents:
        name = re.sub(r"[\x00-\x1f\x7f]+", " ", d.vendor or "").strip() if d.direction == "in" else ""
        if name:
            names[name] += 1
    if not names:
        return NEUTRAL_BUSINESS
    return sorted(names, key=lambda n: (-names[n], n))[0][:80]


def _msg(sender: str, to: str, subject: str, body: str) -> EmailMessage:
    m = EmailMessage()
    m["From"] = sender
    m["To"] = to
    m["Subject"] = subject
    m["Date"] = format_datetime(datetime.now(timezone.utc))
    m["X-Unsent"] = "1"
    m.set_content(body, charset="utf-8", cte="8bit")
    return m


def _write(folder: Path, name: str, msg: EmailMessage) -> Path:
    p = folder / name
    p.write_bytes(msg.as_bytes())
    return p


def request_text(row, txs: dict) -> str:
    """A short Russian message to the supplier: what was paid and what is missing. Ready for WhatsApp or e-mail."""
    lines = [f"• {txs[t].date:%d.%m.%Y} — {money(abs(txs[t].amount))} {txs[t].currency}" for t in row.tx_ids if t in txs]
    if row.state == "partial":
        ask = (f"Документы есть на {money(row.documented)} {row.currency}, не хватает на "
               f"{money(row.paid - row.documented)} {row.currency}. Пришлите, пожалуйста, недостающие ЭСФ или АВР.")
    elif row.state == "unsigned":
        ask = "Документ в системе ещё не подписан или не подтверждён. Проверьте, пожалуйста, его статус."
    else:
        ask = "Не нашли по этим оплатам ЭСФ или АВР. Выпишите или пришлите, пожалуйста."
    return "Здравствуйте! Закрываем месяц и сверяем документы.\nНаши оплаты:\n" + "\n".join(lines) + f"\n{ask}\nСпасибо!"


def closing_requests(result: CloseResult) -> list:
    """Suppliers we must ask. Money we received is our own document to issue, so nobody is asked about it."""
    return [r for r in result.coverage if r.direction == "out" and r.state in ("missing", "partial", "unsigned")]


def _closing_requests(result: CloseResult, folder: Path, sender: str, biz: str, txs: dict) -> list[Path]:
    rows = closing_requests(result)
    out = [_write(folder, f"request_closing_{n:02d}_{r.tx_ids[0]}.eml",
                  _msg(sender, "", f"Запрос ЭСФ / АВР: {r.counterparty}".replace("\n", " ")[:150],
                       request_text(r, txs) + f"\n\nС уважением,\n{biz}\n")) for n, r in enumerate(rows, 1)]
    if rows:
        p = folder / "messages_to_suppliers.txt"
        p.write_text("\n\n".join(f"=== {r.counterparty}{f' (БИН {r.bin})' if r.bin else ''} ===\n{request_text(r, txs)}" for r in rows) + "\n",
                     encoding="utf-8")
        out.append(p)
    return out


def export_drafts(result: CloseResult, folder: Path, sender: str | None = None) -> list[Path]:
    folder = Path(folder)
    biz = business_name(result)
    if sender is None:      # placeholder address (RFC 2606 .invalid); the display name is the inferred business
        sender = NEUTRAL_SENDER if biz == NEUTRAL_BUSINESS else formataddr((biz, NEUTRAL_SENDER))
    folder.mkdir(parents=True, exist_ok=True)
    txs = {t.id: t for t in transactions(result)}
    out: list[Path] = []

    partial = {tid for i in result.issues
               if i.kind == "amount_mismatch" and i.message.startswith("Partial payment") for tid in i.tx_ids}

    for iss in result.issues:
        if iss.kind == "duplicate_charge":
            lines = []
            for tid in iss.tx_ids:
                t = txs.get(tid)
                if t:
                    lines.append(f"- {t.id}: {t.date.isoformat()}, {money(t.amount)} {t.currency}, {t.description}")
                else:
                    lines.append(f"- {tid}")
            body = ("Hello,\n\nOur statement shows the same amount charged twice:\n\n"
                    + "\n".join(lines) + "\n\n"
                    f"{iss.message}\n\n"
                    "Please investigate, refund the duplicate charge and confirm in writing.\n\n"
                    "Best regards,\n" + biz + "\n"
                    "\n--- Русский ---\nЗдравствуйте!\n\n"
                    "В выписке по нашему счёту обнаружено повторное списание одной и той же суммы:\n\n"
                    + "\n".join(lines) + "\n\n"
                    "Просим проверить операции и вернуть дублирующий платёж на наш счёт, "
                    "а также подтвердить это письменно.\n\nС уважением,\n" + biz + "\n")
            key = iss.tx_ids[-1] if iss.tx_ids else "X"
            out.append(_write(folder, f"dispute_duplicate_{key}.eml",
                              _msg(sender, "support@bank.example.kz",
                                   f"Dispute: duplicate charge / Претензия ({', '.join(iss.tx_ids)})", body)))
        elif iss.kind == "missing_document" and not partial.intersection(iss.tx_ids):
            lines = []
            for tid in iss.tx_ids:
                t = txs.get(tid)
                if t:
                    lines.append(f"- {t.id}: {t.date.isoformat()}, {money(t.amount)} {t.currency}, {t.description}")
                else:
                    lines.append(f"- {tid}")
            body = ("Hello,\n\nClosing the month, we could not find an invoice, act or receipt "
                    "for this payment:\n\n" + "\n".join(lines) + "\n\nPlease send a supporting document for our "
                    "books.\n\nBest regards,\n" + biz + "\n"
                    "\n--- Русский ---\nЗдравствуйте!\n\n"
                    "При закрытии месяца мы не нашли счёт/акт/чек к следующему платежу:\n\n"
                    + "\n".join(lines) + "\n\n"
                    "Просим прислать подтверждающий документ (счёт, акт или чек) для бухгалтерского учёта.\n\n"
                    "С уважением,\n" + biz + "\n")
            key = iss.tx_ids[0] if iss.tx_ids else "X"
            out.append(_write(folder, f"request_document_{key}.eml",
                              _msg(sender, "", f"Document request / Запрос документа ({', '.join(iss.tx_ids)})", body)))

    out += _closing_requests(result, folder, sender, biz, txs)
    c = counts(result)
    st = result.inputs.statement
    state = {"verified": "reconciles, diff 0.00", "explained": "gap explained by quarantined rows — review needed",
             "not_checkable": "not checkable (no balances in statement)", "fail": "DOES NOT reconcile"}
    income = [txs[tid] for i in result.issues if i.kind == "unmatched_income" for tid in i.tx_ids if tid in txs]
    income_lines = "".join(f"- {t.id}: {t.date.isoformat()}, {money(t.amount)} {t.currency}, {t.description}\n"
                           for t in income)
    body = ("Hello,\n\nMonth-end close summary (LedgerProof):\n\n"
            f"Mode: {'LIVE' if result.mode == 'live' else 'OFFLINE / CACHED TRACE'}\n"
            f"Balance: {state.get(result.balance_state, result.balance_state)} (difference {result.balance_diff:.2f})\n"
            f"Transactions: {sum(c.values())}\n"
            + "".join(f"- {STATUS_RU[s]}: {n}\n" for s, n in c.items())
            + f"Issues: {len(result.issues)}; quarantined inputs: {len(result.inputs.quarantine)}\n"
            + (f"Statement: {st.file}\n" if st else "")
            + (("\nIncoming payments without an invoice (issue an invoice/act, or confirm what each one is):\n"
                + income_lines) if income else "")
            + "\nDetails are in monthly_close.xlsx and report.html (no attachments).\n\nBest regards,\n" + biz + "\n"
            + "\n--- Русский ---\nИтоги закрытия месяца — в monthly_close.xlsx и report.html.\n"
            + (("\nПоступления без счёта (выставите счёт/акт или уточните, что это за платёж):\n" + income_lines)
               if income else ""))
    out.append(_write(folder, "summary_for_accountant.eml",
                      _msg(sender, "accountant@example.kz", "Month-end close summary / Закрытие месяца", body)))
    return out
