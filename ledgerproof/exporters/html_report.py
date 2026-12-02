"""Self-contained HTML report (inline CSS, no external resources)."""

from __future__ import annotations

from html import escape as e
from pathlib import Path

from ..models import CloseResult
from ._common import STATUS_ORDER, STATUS_RU, best_match, counts, fmt_ev, money, transactions

CSS = """
:root{--bg:#f5f7fa;--card:#fff;--ink:#1c2733;--mut:#667085;--ok:#12805c;--okbg:#dcf5ea;--bad:#b42318;--badbg:#fde4e1;
--warn:#a15c07;--warnbg:#fdf0d0;--gry:#475467;--grybg:#e8ebf0;--line:#e3e7ee}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);
font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
.wrap{max-width:1100px;margin:0 auto;padding:16px}
header{display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center;justify-content:space-between;margin:8px 0 16px}
h1{font-size:22px;margin:0}h2{font-size:18px;margin:28px 0 10px}
.badge{padding:4px 10px;border-radius:999px;font-size:12px;font-weight:700;letter-spacing:.04em}
.live{background:var(--okbg);color:var(--ok)}.offline{background:var(--warnbg);color:var(--warn)}
.inv{border-radius:14px;padding:20px;font-size:24px;font-weight:700;margin-bottom:14px}
.inv small{display:block;font-size:13px;font-weight:400;margin-top:4px}
.inv.ok{background:var(--okbg);color:var(--ok)}.inv.fail{background:var(--badbg);color:var(--bad)}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px}
.card b{display:block;font-size:24px}.card span{color:var(--mut);font-size:12px}
.tw{overflow-x:auto;background:var(--card);border:1px solid var(--line);border-radius:12px}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{padding:8px 10px;text-align:left;border-bottom:1px solid var(--line);vertical-align:top}
th{background:#f0f3f8;font-size:12px;color:var(--mut)}td.n{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
.chip{display:inline-block;padding:2px 8px;border-radius:999px;font-size:12px;font-weight:600;white-space:nowrap}
.s-matched{background:var(--okbg);color:var(--ok)}.s-duplicate{background:var(--badbg);color:var(--bad)}
.s-missing_document{background:var(--warnbg);color:var(--warn)}.s-internal,.s-unmatched_income{background:var(--grybg);color:var(--gry)}
.log{list-style:none;margin:0;padding:0}.log li{background:var(--card);border:1px solid var(--line);
border-left:4px solid var(--line);border-radius:8px;padding:8px 12px;margin-bottom:6px}
.log li.rejected{border-left-color:var(--bad);background:var(--badbg)}.log li.verified{border-left-color:var(--ok);background:var(--okbg)}
.actor{font-size:11px;font-weight:700;text-transform:uppercase;color:var(--mut);margin-right:8px}
.list{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:6px 14px}
.list li{margin:8px 0}.mut{color:var(--mut)}
details{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:8px 12px;margin-bottom:6px}
summary{cursor:pointer;font-weight:600}details.rejected{border-color:var(--bad)}
blockquote{margin:4px 0;padding-left:10px;border-left:3px solid var(--line);color:var(--mut)}
input{width:100%;padding:8px 10px;border:1px solid var(--line);border-radius:8px;margin-bottom:8px;font:inherit}
@media(max-width:480px){.inv{font-size:19px}h1{font-size:19px}}
"""

JS = """
document.getElementById('flt').addEventListener('input',function(){var q=this.value.toLowerCase();
document.querySelectorAll('#tx tbody tr').forEach(function(r){r.style.display=r.textContent.toLowerCase().indexOf(q)<0?'none':''})});
"""


def export_html(result: CloseResult, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    txs = transactions(result)
    c = counts(result)
    live = result.mode == "live"
    ok = result.invariant_ok
    st = result.inputs.statement
    h: list[str] = []
    h.append("<!doctype html><html lang='ru'><head><meta charset='utf-8'>"
             "<meta name='viewport' content='width=device-width,initial-scale=1'>"
             f"<title>LedgerProof — отчёт о закрытии месяца</title><style>{CSS}</style></head><body><div class='wrap'>")
    h.append("<header><h1>LedgerProof — закрытие месяца</h1>"
             f"<span class='badge {'live' if live else 'offline'}'>"
             f"{'LIVE' if live else 'OFFLINE CACHED TRACE'}</span></header>")
    h.append(f"<div class='inv {'ok' if ok else 'fail'}'>"
             + (f"Баланс сходится: разница {e(f'{result.balance_diff:.2f}')}" if ok
                else f"Баланс НЕ сходится: разница {e(f'{result.balance_diff:.2f}')}")
             + "<small>"
             + (f"Входящий {e(money(st.opening_balance))} + операции = исходящий {e(money(st.closing_balance))} "
                f"({e(st.account_currency)})" if st else "Нет выписки")
             + "</small></div>")
    h.append("<div class='cards'>" + "".join(
        f"<div class='card'><b>{c[s]}</b><span>{e(STATUS_RU[s])}</span></div>" for s in STATUS_ORDER)
        + f"<div class='card'><b>{len(result.issues)}</b><span>Замечания (Issues)</span></div>"
        + f"<div class='card'><b>{len(result.inputs.quarantine)}</b><span>Карантин (Quarantine)</span></div></div>")

    h.append("<h2>Операции (Transactions)</h2><input id='flt' placeholder='Фильтр…' aria-label='Фильтр'>"
             "<div class='tw'><table id='tx'><thead><tr><th>ID</th><th>Дата</th><th>Описание</th>"
             "<th>Сумма</th><th>Статус</th><th>Документы</th><th>Вердикт</th></tr></thead><tbody>")
    for t in txs:
        m = best_match(result, t.id)
        s = t.status or ""
        h.append(f"<tr><td>{e(t.id)}</td><td>{t.date.isoformat()}</td><td>{e(t.description)}</td>"
                 f"<td class='n'>{e(money(t.amount))} {e(t.currency)}</td>"
                 f"<td><span class='chip s-{e(s)}'>{e(STATUS_RU.get(s, s))}</span></td>"
                 f"<td>{e(', '.join(m.doc_ids)) if m else ''}</td>"
                 f"<td>{e(m.status) if m else ''}</td></tr>")
    h.append("</tbody></table></div>")

    h.append("<h2>Агент и верификатор (Agent &amp; verifier)</h2><ul class='log'>")
    for en in result.agent_log:
        status = str(en.get("status", "info"))
        reason = en.get("reason") or en.get("verifier_reason") or ""
        h.append(f"<li class='{e(status)}'><span class='actor'>{e(str(en.get('actor', '')))}</span>"
                 f"<span class='mut'>#{e(str(en.get('step', '')))}</span> {e(str(en.get('message', '')))}"
                 + (f" <b>[{e(status)}]</b>" if status in ("rejected", "verified") else "")
                 + (f"<div>Причина: {e(str(reason))}</div>" if reason else "") + "</li>")
    if not result.agent_log:
        h.append("<li class='mut'>Нет записей.</li>")
    h.append("</ul>")

    h.append("<h2>Замечания (Issues)</h2><ul class='list'>")
    for i in result.issues:
        h.append(f"<li><b>{e(i.kind)}</b> {e(', '.join(i.tx_ids + i.doc_ids))} — {e(i.message)}"
                 + (f" <span class='mut'>({e(money(i.amount))})</span>" if i.amount else "")
                 + "".join(f"<blockquote>{e(fmt_ev(ev))}</blockquote>" for ev in i.evidence) + "</li>")
    if not result.issues:
        h.append("<li class='mut'>Замечаний нет.</li>")
    h.append("</ul>")

    h.append("<h2>Карантин (Quarantine)</h2><ul class='list'>")
    for q in result.inputs.quarantine:
        h.append(f"<li><b>{e(q.file)}</b> ({e(q.locator)}): {e(q.reason)}"
                 + (f"<blockquote>{e(q.raw)}</blockquote>" if q.raw else "") + "</li>")
    if not result.inputs.quarantine:
        h.append("<li class='mut'>Пусто.</li>")
    h.append("</ul>")

    h.append("<h2>Цепочка доказательств (Evidence chain)</h2>")
    for m in result.matches:
        h.append(f"<details class='{e(m.status)}'><summary>{e(', '.join(m.tx_ids))} ↔ {e(', '.join(m.doc_ids))} "
                 f"· {e(m.kind)} · <span class='chip s-{'matched' if m.status == 'verified' else 'duplicate' if m.status == 'rejected' else 'internal'}'>"
                 f"{e(m.status)}</span></summary><p>{e(m.explanation)}</p>"
                 + (f"<p><b>Верификатор:</b> {e(m.verifier_reason)}</p>" if m.verifier_reason else "")
                 + (f"<p class='mut'>FX {e(str(m.fx_rate))}</p>" if m.fx_rate is not None else "")
                 + (f"<p class='mut'>Разница: {e(money(m.difference))}</p>" if m.difference else "")
                 + "".join(f"<blockquote>{e(fmt_ev(ev))}</blockquote>" for ev in m.evidence) + "</details>")
    if not result.matches:
        h.append("<p class='mut'>Нет связей.</p>")
    h.append(f"</div><script>{JS}</script></body></html>")
    path.write_text("".join(h), encoding="utf-8")
    return path
