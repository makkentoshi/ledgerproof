"""RFC 5322 unsent drafts (Russian)."""

from __future__ import annotations

from email.message import EmailMessage
from email.utils import format_datetime
from datetime import datetime, timezone
from pathlib import Path

from ..models import CloseResult
from ._common import STATUS_RU, counts, money, transactions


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


def export_drafts(result: CloseResult, folder: Path, sender: str = "studio.nomad@example.kz") -> list[Path]:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    txs = {t.id: t for t in transactions(result)}
    out: list[Path] = []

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
                    "Best regards,\nStudio Nomad\n"
                    "\n--- Русский ---\nЗдравствуйте!\n\n"
                    "В выписке по нашему счёту обнаружено повторное списание одной и той же суммы:\n\n"
                    + "\n".join(lines) + "\n\n"
                    "Просим проверить операции и вернуть дублирующий платёж на наш счёт, "
                    "а также подтвердить это письменно.\n\nС уважением,\nStudio Nomad\n")
            key = iss.tx_ids[-1] if iss.tx_ids else "X"
            out.append(_write(folder, f"dispute_duplicate_{key}.eml",
                              _msg(sender, "support@bank.example.kz",
                                   f"Dispute: duplicate charge / Претензия ({', '.join(iss.tx_ids)})", body)))
        elif iss.kind == "missing_document":
            lines = []
            for tid in iss.tx_ids:
                t = txs.get(tid)
                if t:
                    lines.append(f"- {t.id}: {t.date.isoformat()}, {money(t.amount)} {t.currency}, {t.description}")
                else:
                    lines.append(f"- {tid}")
            body = ("Hello,\n\nClosing the month, we could not find an invoice, act or receipt "
                    "for this payment:\n\n" + "\n".join(lines) + "\n\nPlease send a supporting document for our "
                    "books.\n\nBest regards,\nStudio Nomad\n"
                    "\n--- Русский ---\nЗдравствуйте!\n\n"
                    "При закрытии месяца мы не нашли счёт/акт/чек к следующему платежу:\n\n"
                    + "\n".join(lines) + "\n\n"
                    "Просим прислать подтверждающий документ (счёт, акт или чек) для бухгалтерского учёта.\n\n"
                    "С уважением,\nStudio Nomad\n")
            key = iss.tx_ids[0] if iss.tx_ids else "X"
            out.append(_write(folder, f"request_document_{key}.eml",
                              _msg(sender, "", f"Document request / Запрос документа ({', '.join(iss.tx_ids)})", body)))

    c = counts(result)
    st = result.inputs.statement
    state = {"verified": "reconciles, diff 0.00", "explained": "gap explained by quarantined rows — review needed",
             "not_checkable": "not checkable (no balances in statement)", "fail": "DOES NOT reconcile"}
    body = ("Hello,\n\nMonth-end close summary (LedgerProof):\n\n"
            f"Mode: {'LIVE' if result.mode == 'live' else 'OFFLINE / CACHED TRACE'}\n"
            f"Balance: {state.get(result.balance_state, result.balance_state)} (difference {result.balance_diff:.2f})\n"
            f"Transactions: {sum(c.values())}\n"
            + "".join(f"- {STATUS_RU[s]}: {n}\n" for s, n in c.items())
            + f"Issues: {len(result.issues)}; quarantined inputs: {len(result.inputs.quarantine)}\n"
            + (f"Statement: {st.file}\n" if st else "")
            + "\nDetails are in monthly_close.xlsx and report.html (no attachments).\n\nBest regards,\nStudio Nomad\n"
            + "\n--- Русский ---\nИтоги закрытия месяца — в monthly_close.xlsx и report.html.\n")
    out.append(_write(folder, "summary_for_accountant.eml",
                      _msg(sender, "accountant@example.kz", "Month-end close summary / Закрытие месяца", body)))
    return out
