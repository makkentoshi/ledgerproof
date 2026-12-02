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
            body = ("Здравствуйте!\n\n"
                    "В выписке по нашему счёту обнаружено повторное списание одной и той же суммы:\n\n"
                    + "\n".join(lines) + "\n\n"
                    f"{iss.message}\n\n"
                    "Просим проверить операции и вернуть дублирующий платёж на наш счёт, "
                    "а также подтвердить это письменно.\n\nС уважением,\nStudio Nomad\n")
            key = iss.tx_ids[-1] if iss.tx_ids else "X"
            out.append(_write(folder, f"dispute_duplicate_{key}.eml",
                              _msg(sender, "support@bank.example.kz",
                                   f"Претензия: дублирующее списание ({', '.join(iss.tx_ids)})", body)))
        elif iss.kind == "missing_document":
            lines = []
            for tid in iss.tx_ids:
                t = txs.get(tid)
                if t:
                    lines.append(f"- {t.id}: {t.date.isoformat()}, {money(t.amount)} {t.currency}, {t.description}")
                else:
                    lines.append(f"- {tid}")
            body = ("Здравствуйте!\n\n"
                    "При закрытии месяца мы не нашли счёт/акт/чек к следующему платежу:\n\n"
                    + "\n".join(lines) + "\n\n"
                    "Просим прислать подтверждающий документ (счёт, акт или чек) для бухгалтерского учёта.\n\n"
                    "С уважением,\nStudio Nomad\n")
            key = iss.tx_ids[0] if iss.tx_ids else "X"
            out.append(_write(folder, f"request_document_{key}.eml",
                              _msg(sender, "", f"Запрос документа по платежу ({', '.join(iss.tx_ids)})", body)))

    c = counts(result)
    st = result.inputs.statement
    body = ("Здравствуйте!\n\nИтоги закрытия месяца (LedgerProof):\n\n"
            f"Режим: {'LIVE' if result.mode == 'live' else 'OFFLINE / CACHED TRACE'}\n"
            f"Баланс сходится: {'да' if result.invariant_ok else 'НЕТ'}, разница {result.balance_diff:.2f}\n"
            f"Всего операций: {sum(c.values())}\n"
            + "".join(f"- {STATUS_RU[s]}: {n}\n" for s, n in c.items())
            + f"Замечаний: {len(result.issues)}; в карантине: {len(result.inputs.quarantine)}\n"
            + (f"Выписка: {st.file}\n" if st else "")
            + "\nПодробности — в monthly_close.xlsx и report.html. Вложений нет.\n\nС уважением,\nStudio Nomad\n")
    out.append(_write(folder, "summary_for_accountant.eml",
                      _msg(sender, "accountant@example.kz", "Закрытие месяца: сводка", body)))
    return out
