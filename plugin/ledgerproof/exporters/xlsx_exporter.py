"""XLSX export with live formulas (openpyxl)."""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from ..models import CloseResult
from ._common import append_safe, safe_cell
from ._common import (COVERAGE_LABELS, STATUS_LABELS, STATUS_ORDER, best_match, dec2, doc_map, fmt_ev,
                      money, transactions, verdict_label)

NUM = "#,##0.00"
HEAD_FILL = PatternFill("solid", fgColor="1F3A5F")
HEAD_FONT = Font(bold=True, color="FFFFFF")
FILLS = {
    "matched": "C6EFCE",
    "duplicate": "FFC7CE",
    "missing_document": "FFEB9C",
    "internal": "D9D9D9",
}


def _header(ws, cols: list[str], widths: list[int]) -> None:
    append_safe(ws, cols)
    for i, w in enumerate(widths, 1):
        c = ws.cell(row=1, column=i)
        c.fill, c.font = HEAD_FILL, HEAD_FONT
        c.alignment = Alignment(vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"


def _finish(ws, ncols: int) -> None:
    ws.auto_filter.ref = f"A1:{get_column_letter(ncols)}{max(ws.max_row, 1)}"
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(vertical="top", wrap_text=True)


def export_xlsx(result: CloseResult, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    txs = transactions(result)
    docs = doc_map(result)
    st = result.inputs.statement
    sts = [x for x in (getattr(result.inputs, "statements", None) or [st]) if x is not None]
    multi = len(sts) > 1
    n = len(txs)
    last = max(n + 1, 2)

    wb = Workbook()
    # ---- Summary
    ws = wb.active
    ws.title = "Summary"
    append_safe(ws, ["Metric", "Value"])
    ws["A1"].fill = ws["B1"].fill = HEAD_FILL
    ws["A1"].font = ws["B1"].font = HEAD_FONT
    opening = dec2(st.opening_balance) if st else None
    closing = dec2(st.closing_balance) if st else None
    checkable = opening is not None and closing is not None
    ws["A2"], ws["B2"] = "Opening balance", opening if opening is not None else "N/A"
    ws["A3"], ws["B3"] = "Sum of transactions", f"=SUM(Reconciled!D2:D{last})"
    ws["A4"], ws["B4"] = "Computed closing", "=B2+B3" if opening is not None else '=IF(ISNUMBER(B2),B2+B3,"N/A")'
    ws["A5"], ws["B5"] = "Statement closing", closing if closing is not None else "N/A"
    ws["A6"] = "Difference (must be 0.00)"
    ws["B6"] = "=ROUND(B4-B5,2)" if checkable else \
        '=IF(AND(ISNUMBER(B2),ISNUMBER(B5)),ROUND(B4-B5,2),"NOT CHECKABLE")'
    for r in range(2, 7):
        ws.cell(row=r, column=2).number_format = NUM
    ws["A6"].font = ws["B6"].font = Font(bold=True)
    note = ""
    if result.balance_state == "explained":
        note = (f"Gap of {money(abs(result.balance_diff))} equals the quarantined statement rows "
                "(see Quarantine sheet). Month NOT closed — human review needed.")
    elif st is None:
        note = "No bank statement could be read — nothing was reconciled (see Quarantine sheet)."
    elif multi:
        note = (f"{len(sts)} bank accounts in this run — the balance invariant is checked PER ACCOUNT "
                "(see the Accounts table below); totals above mix accounts and are informational only.")
    elif result.balance_state == "not_checkable" or not checkable:
        note = "Statement has no opening/closing balance — balance NOT CHECKABLE; only statuses were checked."
    if note:
        ws["A7"], ws["B7"] = "⚠ Note", note
        ws["C6"] = note
        for ref in ("A7", "B7", "C6"):
            ws[ref].font = Font(bold=True, color="9C5700")
            ws[ref].fill = PatternFill("solid", fgColor="FFEB9C")
        ws["B7"].alignment = Alignment(wrap_text=True, vertical="top")
        ws.column_dimensions["C"].width = 60
    ws["A8"], ws["B8"] = "Transaction status", "Count"
    ws["A8"].font = ws["B8"].font = Font(bold=True)
    for i, s in enumerate(STATUS_ORDER):
        r = 9 + i
        ws.cell(row=r, column=1, value=STATUS_LABELS[s])
        ws.cell(row=r, column=2, value=f'=COUNTIF(Reconciled!F:F,"{s}")')
    r = 9 + len(STATUS_ORDER) + 1
    ws.cell(row=r, column=1, value="Mode")
    ws.cell(row=r, column=2, value="LIVE" if result.mode == "live" else "OFFLINE / CACHED TRACE")
    ws.cell(row=r + 1, column=1, value="Balance invariant")
    ws.cell(row=r + 1, column=2, value="OK" if result.invariant_ok else "FAIL")
    ws.cell(row=r + 1, column=2).font = Font(bold=True, color="006100" if result.invariant_ok else "9C0006")
    ws.cell(row=r + 2, column=1, value="Engine difference")
    ws.cell(row=r + 2, column=2, value=dec2(result.balance_diff)).number_format = NUM
    ws.cell(row=r + 3, column=1, value="Balance state")
    ws.cell(row=r + 3, column=2, value=result.balance_state)
    ai = sum(1 for m in result.matches if m.kind == "agent" and m.status == "verified")
    ws.cell(row=r + 4, column=1, value="AI-proposed links needing sign-off")
    ws.cell(row=r + 4, column=2, value=ai)
    if multi:
        # one row per statement: opening + SUMIFS(transactions of that account) - closing must be 0.00
        top = r + 6
        heads = ["Account (statement file)", "Bank", "Currency", "Opening", "Sum of transactions",
                 "Statement closing", "Difference (must be 0.00)", "State"]
        for j, h_ in enumerate(heads, 1):
            c = ws.cell(row=top, column=j, value=h_)
            c.fill, c.font = HEAD_FILL, HEAD_FONT
        for i, x in enumerate(sts, 1):
            row = top + i
            o, c_ = dec2(x.opening_balance), dec2(x.closing_balance)
            vals = [x.file, x.bank, x.account_currency, o if o is not None else "N/A",
                    f"=SUMIFS(Reconciled!D:D,Reconciled!L:L,A{row})", c_ if c_ is not None else "N/A",
                    f'=IF(AND(ISNUMBER(D{row}),ISNUMBER(F{row})),ROUND(D{row}+E{row}-F{row},2),"NOT CHECKABLE")',
                    getattr(x, "balance_state", "") or ""]
            for j, v in enumerate(vals, 1):
                ws.cell(row=row, column=j, value=safe_cell(v) if j in (1, 2, 3, 8) else v)
            for j in (4, 5, 6, 7):
                ws.cell(row=row, column=j).number_format = NUM
            ws.cell(row=row, column=7).font = Font(bold=True)
        for col, w in zip("CDEFGH", (10, 16, 18, 18, 22, 14)):
            ws.column_dimensions[col].width = max(ws.column_dimensions[col].width or 0, w)
    ws.column_dimensions["A"].width = 44
    ws.column_dimensions["B"].width = 26

    # ---- Reconciled
    ws = wb.create_sheet("Reconciled")
    _header(ws, ["ID", "Date", "Description", "Amount", "Currency", "Status", "Documents", "Match kind",
                 "Verifier verdict", "Evidence", "Note"] + (["Account"] if multi else []),
            [9, 12, 38, 16, 9, 18, 22, 14, 38, 50, 36] + ([28] if multi else []))
    for t in txs:
        m = best_match(result, t.id)
        ev = [t.evidence] + (m.evidence if m else [])
        verdict = ""
        if m:
            verdict = verdict_label(m) + (f": {m.verifier_reason}" if m.verifier_reason else "")
        append_safe(ws, [t.id, t.date, t.description, dec2(t.amount), t.currency, t.status or "",
                   ", ".join(m.doc_ids) if m else "", m.kind if m else "", verdict,
                   "\n".join(f"{e.file} ({e.locator})" for e in ev), t.note] + ([t.account] if multi else []))
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
        row[1].number_format = "yyyy-mm-dd"
        row[3].number_format = NUM
    _finish(ws, 12 if multi else 11)
    rng = f"A2:{'L' if multi else 'K'}{last}"
    for s, color in FILLS.items():
        ws.conditional_formatting.add(
            rng, FormulaRule(formula=[f'$F2="{s}"'], fill=PatternFill("solid", bgColor=color, fgColor=color)))

    # ---- Discrepancies
    ws = wb.create_sheet("Discrepancies")
    _header(ws, ["Kind", "Transactions", "Documents", "Message", "Amount", "Evidence"], [20, 18, 18, 60, 16, 60])
    for i in result.issues:
        append_safe(ws, [i.kind, ", ".join(i.tx_ids), ", ".join(i.doc_ids), i.message, dec2(i.amount),
                   "\n".join(fmt_ev(e) for e in i.evidence)])
    for row in ws.iter_rows(min_row=2):
        row[4].number_format = NUM
    _finish(ws, 6)

    # ---- Missing Docs
    ws = wb.create_sheet("Missing Docs")
    _header(ws, ["Category", "ID", "Date", "Counterparty / description", "Amount", "Currency", "Note"],
            [26, 14, 12, 42, 16, 9, 40])
    for t in txs:
        if t.status == "missing_document":
            append_safe(ws, ["Transaction without document", t.id, t.date, t.description,
                       dec2(t.amount), t.currency, t.note])
    income = {tid for i in result.issues if i.kind == "unmatched_income" for tid in i.tx_ids}
    for t in txs:
        if t.id in income:
            append_safe(ws, ["Income without invoice", t.id, t.date, t.description,
                             dec2(t.amount), t.currency, "issue an invoice/act or confirm what it is"])
    for i in result.issues:
        if i.kind == "unpaid_document":
            for did in i.doc_ids or [""]:
                d = docs.get(did)
                append_safe(ws, ["Unpaid document", did, d.date if d else None,
                           (d.vendor if d else "") or i.message, dec2(d.amount if d else i.amount),
                           d.currency if d else "", i.message])
    for row in ws.iter_rows(min_row=2):
        row[2].number_format = "yyyy-mm-dd"
        row[4].number_format = NUM
    _finish(ws, 7)

    # ---- ESF & Acts: every payment against closing documents, per counterparty
    if result.coverage:
        ws = wb.create_sheet("ESF & Acts")
        _header(ws, ["Counterparty", "BIN", "Direction", "State", "Paid", "Documented", "Gap", "Currency", "Payments", "ESF / AVR", "Note"],
                [34, 15, 11, 13, 16, 16, 16, 9, 22, 40, 50])
        order = {s: n for n, s in enumerate(COVERAGE_LABELS)}
        for n, r in enumerate(sorted(result.coverage, key=lambda r: (order[r.state], -r.paid)), start=2):
            append_safe(ws, [r.counterparty, r.bin, "we paid" if r.direction == "out" else "we received", COVERAGE_LABELS[r.state],
                             dec2(r.paid), dec2(r.documented), None, r.currency, ", ".join(r.tx_ids), ", ".join(r.doc_ids), r.note])
            ws.cell(row=n, column=7).value = f"=MAX(E{n}-F{n},0)"
        for row in ws.iter_rows(min_row=2):
            for c in row[4:7]:
                c.number_format = NUM
        _finish(ws, 11)

    # ---- Evidence Audit Trail
    ws = wb.create_sheet("Evidence Audit Trail")
    _header(ws, ["Section", "Transactions", "Documents", "Kind", "Status", "Explanation", "Verifier reason",
                 "FX rate", "Difference", "File", "Locator", "Quote"],
            [14, 14, 18, 10, 11, 50, 44, 10, 12, 26, 16, 50])
    for m in result.matches:
        append_safe(ws, ["match", ", ".join(m.tx_ids), ", ".join(m.doc_ids), m.kind, verdict_label(m), m.explanation,
                   m.verifier_reason, m.fx_rate, dec2(m.difference), "", "", ""])
        for e in m.evidence:
            append_safe(ws, ["evidence", ", ".join(m.tx_ids), ", ".join(m.doc_ids), "", m.status, "", "", None,
                       None, e.file, e.locator, e.quote])
    for row in ws.iter_rows(min_row=2):
        row[8].number_format = NUM
        status = str(row[4].value or "")
        if "rejected" in status:
            for c in row:
                c.fill = PatternFill("solid", fgColor="FFC7CE")
        elif "AI-proposed" in status:
            for c in row:
                c.fill = PatternFill("solid", fgColor="FFEB9C")
    _finish(ws, 12)
    # ---- Quarantine
    ws = wb.create_sheet("Quarantine")
    _header(ws, ["File", "Locator", "Reason", "Raw data"],
            [30, 18, 50, 70])
    for q in result.inputs.quarantine:
        append_safe(ws, [q.file, q.locator, q.reason, q.raw])
    _finish(ws, 4)

    wb.save(path)
    return path
