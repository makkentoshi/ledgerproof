"""Self-contained HTML report (inline CSS, no external resources)."""

from __future__ import annotations

from html import escape as e
from decimal import Decimal
from pathlib import Path

from ..models import CloseResult
from ._common import (AGENT_ACCEPTED, HUMAN_KIND_LABELS, HUMAN_KINDS, STATUS_LABELS, STATUS_ORDER, best_match,
                      counts, fmt_ev, matches_for, money, transactions, verdict_label)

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
.inv .acct{display:block;margin-top:3px;overflow-wrap:anywhere}
.inv.ok{background:var(--okbg);color:var(--ok)}.inv.fail{background:var(--badbg);color:var(--bad)}
.inv.warn{background:var(--warnbg);color:var(--warn)}
.human{background:var(--card);border:2px solid var(--warn);border-radius:14px;padding:14px 16px;margin-bottom:14px}
.human h2{margin:0 0 8px;color:var(--warn)}.human ol{margin:0;padding-left:22px}.human li{margin:10px 0}
.kind{display:inline-block;font-size:11px;font-weight:700;text-transform:uppercase;color:var(--warn);margin-right:6px}
.how{font-size:13px;color:var(--mut);margin:-6px 0 14px}
.s-ai{background:var(--warnbg);color:var(--warn)}.s-rej{background:var(--badbg);color:var(--bad)}
tr.ev td{border-bottom:1px solid var(--line);padding-top:0;background:#fbfcfe}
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
document.getElementById('flt').addEventListener('input',function(){var q=this.value.toLowerCase(),show=true;
document.querySelectorAll('#tx tbody tr').forEach(function(r){if(r.classList.contains('ev')){r.style.display=show?'':'none';return;}
var t=r.textContent,n=r.nextElementSibling;while(n&&n.classList.contains('ev')){t+=' '+n.textContent;n=n.nextElementSibling;}
show=t.toLowerCase().indexOf(q)>=0;r.style.display=show?'':'none'})});
"""


def _evq(evs) -> str:
    if not evs:
        return "<div class='mut'>No source evidence attached — check the original files.</div>"
    return "".join(f"<blockquote>{e(fmt_ev(ev))}</blockquote>" for ev in evs)


def _human_items(result: CloseResult) -> list[str]:
    """Everything a person must look at before signing off the month, each with its evidence."""
    items: list[str] = []
    for m in result.matches:
        if m.status == "rejected":
            who = "AI proposal" if m.kind == "agent" else f"Rule link ({m.kind})"
            items.append(f"<li><span class='kind'>Verifier rejected</span>{e(who)}: {e(', '.join(m.tx_ids))} ↔ "
                         f"{e(', '.join(m.doc_ids))} — <b>reason:</b> {e(m.verifier_reason or 'not given')}"
                         f"{_evq(m.evidence)}</li>")
    rank = {k: i for i, k in enumerate(HUMAN_KINDS)}
    for i in sorted(result.issues, key=lambda i: rank.get(i.kind, len(HUMAN_KINDS))):
        refs = ", ".join(i.tx_ids + i.doc_ids)
        items.append(f"<li><span class='kind'>{e(HUMAN_KIND_LABELS.get(i.kind, i.kind))}</span>"
                     + (f"{e(refs)} — " if refs else "") + e(i.message)
                     + (f" <span class='mut'>({e(money(i.amount))})</span>" if i.amount else "")
                     + _evq(i.evidence) + "</li>")
    for m in result.matches:
        if m.kind == "agent" and m.status == "verified":
            items.append(f"<li><span class='kind'>Sign-off</span>{e(', '.join(m.tx_ids))} ↔ {e(', '.join(m.doc_ids))} — "
                         f"{e(AGENT_ACCEPTED)}. Claude proposed it and an isolated verifier accepted it; Python's "
                         f"deterministic rules did not make this link.{_evq(m.evidence[:1])}</li>")
    return items


def _banner(result: CloseResult) -> tuple[str, str]:
    diff = e(f"{result.balance_diff:.2f}")
    state = result.balance_state
    if result.inputs.statement is None:
        return "fail", "No bank statement could be read — nothing was reconciled. See Quarantine."
    if state == "explained":
        return "warn", (f"Gap of {e(money(abs(result.balance_diff)))} is fully explained by quarantined statement rows "
                        "— human review needed")
    if state == "not_checkable":
        return "warn", ("Balance NOT CHECKABLE — the statement has no opening/closing balance. "
                        "Only transaction statuses were checked.")
    if state == "verified" and result.invariant_ok:
        return "ok", (f"Balance arithmetic reconciles (diff {diff}). "
                      "This does not mean every transaction is documented.")
    return "fail", f"Balance does NOT reconcile: diff {diff}. Do not close this month."


def _how_line(result: CloseResult) -> str:
    u = getattr(result, "usage", None) or {}
    if not u:
        return ""
    tokens = int(u.get("tokens_in", 0) or 0) + int(u.get("tokens_out", 0) or 0)
    return (f"<p class='how'><b>How this month was closed:</b> Python resolved {e(str(u.get('deterministic_txs', 0)))} "
            f"of {e(str(u.get('total_txs', 0)))} at 0 tokens · Claude linked {e(str(u.get('agent_txs', 0)))} "
            f"({tokens:,} tokens) · {e(str(u.get('review_txs', 0)))} routed to human review</p>")


def _accounts_lines(sts) -> str:
    """One balance line per bank statement: opening + transactions - closing = diff, and its state."""
    rows = []
    for x in sts:
        total = sum((t.amount for t in x.transactions), Decimal("0"))
        diff = getattr(x, "balance_diff", None)
        state = getattr(x, "balance_state", "") or ""
        mark = "✔" if state == "verified" else ("⚠" if state in ("explained", "not_checkable") else "✘")
        bank = f"{e(x.bank)} · " if getattr(x, "bank", "") else ""
        rows.append(f"<span class='acct'>{mark} {bank}<b>{e(x.file)}</b> ({e(x.account_currency)}, "
                    f"{len(x.transactions)} rows): {e(money(x.opening_balance) or 'N/A')} + ({e(money(total))}) − "
                    f"{e(money(x.closing_balance) or 'N/A')} = {e(money(diff) if diff is not None else 'N/A')} "
                    f"· {e(state or 'n/a')}</span>")
    return "".join(rows)


def export_html(result: CloseResult, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    txs = transactions(result)
    c = counts(result)
    live = result.mode == "live"
    st = result.inputs.statement
    h: list[str] = []
    h.append("<!doctype html><html lang='en'><head><meta charset='utf-8'>"
             "<meta name='viewport' content='width=device-width,initial-scale=1'>"
             f"<title>LedgerProof — Month-end close report</title><style>{CSS}</style></head><body><div class='wrap'>")
    h.append("<header><h1>LedgerProof — Month-end close</h1>"
             f"<span class='badge {'live' if live else 'offline'}'>"
             f"{'LIVE' if live else 'OFFLINE CACHED TRACE'}</span></header>")
    h.append(_how_line(result))

    items = _human_items(result)
    h.append(f"<section class='human' id='needs-human'><h2>⚠ Needs a human — do not skip · {len(items)}</h2>")
    h.append("<ol>" + "".join(items) + "</ol>" if items else "<p class='mut'>Nothing flagged. Spot-check a few links anyway.</p>")
    h.append("</section>")

    cls, text = _banner(result)
    sts = [x for x in (getattr(result.inputs, "statements", None) or [st]) if x is not None]
    if len(sts) > 1:
        small = f"Balance checked separately for each of {len(sts)} accounts:" + _accounts_lines(sts)
    else:
        small = (f"Opening {e(money(st.opening_balance) or 'N/A')} + transactions = closing "
                 f"{e(money(st.closing_balance) or 'N/A')} ({e(st.account_currency)})" if st else "No statement")
    h.append(f"<div class='inv {cls}'>{text}<small>{small}</small></div>")
    h.append("<div class='cards'>" + "".join(
        f"<div class='card'><b>{c[s]}</b><span>{e(STATUS_LABELS[s])}</span></div>" for s in STATUS_ORDER)
        + f"<div class='card'><b>{len(result.issues)}</b><span>Issues</span></div>"
        + f"<div class='card'><b>{len(result.inputs.quarantine)}</b><span>Quarantine</span></div></div>")

    h.append("<h2>Transactions</h2><input id='flt' placeholder='Filter…' aria-label='Filter transactions'>"
             "<div class='tw'><table id='tx'><thead><tr><th>ID</th><th>Date</th><th>Description</th>"
             "<th>Amount</th><th>Status</th><th>Documents</th><th>Verdict</th></tr></thead><tbody>")
    for t in txs:
        m = best_match(result, t.id)
        s = t.status or ""
        if m and m.kind == "agent":
            chip = "s-ai" if m.status == "verified" else "s-rej"
            verdict = f"<span class='chip {chip}'>{e(verdict_label(m))}</span>"
        else:
            verdict = e(verdict_label(m))
        h.append(f"<tr><td>{e(t.id)}</td><td>{t.date.isoformat()}</td><td>{e(t.description)}</td>"
                 f"<td class='n'>{e(money(t.amount))} {e(t.currency)}</td>"
                 f"<td><span class='chip s-{e(s)}'>{e(STATUS_LABELS.get(s, s))}</span></td>"
                 f"<td>{e(', '.join(m.doc_ids)) if m else ''}</td><td>{verdict}</td></tr>")
        sub: list[str] = []
        if m and m.kind == "agent" and m.status == "verified" and m.evidence:
            sub.append(f"<blockquote>Evidence: {e(fmt_ev(m.evidence[0]))}</blockquote>")
        for r in matches_for(result, t.id):
            if r.kind == "agent" and r.status == "rejected":
                sub.append(f"<div class='mut'><span class='chip s-rej'>AI proposal rejected</span> "
                           f"↔ {e(', '.join(r.doc_ids))} — verifier: {e(r.verifier_reason or 'no reason given')}</div>")
        if sub:
            h.append(f"<tr class='ev'><td></td><td colspan='6'>{''.join(sub)}</td></tr>")
    h.append("</tbody></table></div>")

    h.append("<h2>Agent &amp; verifier log</h2><ul class='log'>")
    for en in result.agent_log:
        status = str(en.get("status", "info"))
        reason = en.get("reason") or en.get("verifier_reason") or ""
        h.append(f"<li class='{e(status)}'><span class='actor'>{e(str(en.get('actor', '')))}</span>"
                 f"<span class='mut'>#{e(str(en.get('step', '')))}</span> {e(str(en.get('message', '')))}"
                 + (f" <b>[{e(status)}]</b>" if status in ("rejected", "verified") else "")
                 + (f"<div>Reason: {e(str(reason))}</div>" if reason else "") + "</li>")
    if not result.agent_log:
        h.append("<li class='mut'>No entries.</li>")
    h.append("</ul>")

    h.append("<h2>Quarantine</h2><ul class='list'>")
    for q in result.inputs.quarantine:
        h.append(f"<li><b>{e(q.file)}</b> ({e(q.locator)}): {e(q.reason)}"
                 + (f"<blockquote>{e(q.raw)}</blockquote>" if q.raw else "") + "</li>")
    if not result.inputs.quarantine:
        h.append("<li class='mut'>Empty.</li>")
    h.append("</ul>")

    h.append("<h2>Evidence chain</h2>")
    for m in result.matches:
        chip = "matched" if m.status == "verified" else "duplicate" if m.status == "rejected" else "internal"
        if m.kind == "agent" and m.status == "verified":
            chip = "ai"
        h.append(f"<details class='{e(m.status)}'><summary>{e(', '.join(m.tx_ids))} ↔ {e(', '.join(m.doc_ids))} "
                 f"· {e(m.kind)} · <span class='chip s-{chip}'>{e(verdict_label(m))}</span></summary>"
                 f"<p>{e(m.explanation)}</p>"
                 + (f"<p><b>Verifier:</b> {e(m.verifier_reason)}</p>" if m.verifier_reason else "")
                 + (f"<p class='mut'>FX {e(str(m.fx_rate))}</p>" if m.fx_rate is not None else "")
                 + (f"<p class='mut'>Difference: {e(money(m.difference))}</p>" if m.difference else "")
                 + "".join(f"<blockquote>{e(fmt_ev(ev))}</blockquote>" for ev in m.evidence) + "</details>")
    if not result.matches:
        h.append("<p class='mut'>No links.</p>")
    h.append(f"</div><script>{JS}</script></body></html>")
    path.write_text("".join(h), encoding="utf-8")
    return path
