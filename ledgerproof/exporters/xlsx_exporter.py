"""XLSX export with live formulas (openpyxl)."""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from ..models import CloseResult
from ._common import (STATUS_ORDER, STATUS_RU, best_match, doc_map, fmt_ev,
                      matches_for, transactions)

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
    ws.append(cols)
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
    n = len(txs)
    last = max(n + 1, 2)

    wb = Workbook()
    # ---- Summary
    ws = wb.active
    ws.title = "Summary"
    ws.append(["Показатель (Metric)", "Значение (Value)"])
    ws["A1"].fill = ws["B1"].fill = HEAD_FILL
    ws["A1"].font = ws["B1"].font = HEAD_FONT
    ws["A2"], ws["B2"] = "Входящий остаток (Opening balance)", float(st.opening_balance) if st and st.opening_balance is not None else 0
    ws["A3"], ws["B3"] = "Сумма операций (Sum of transactions)", f"=SUM(Reconciled!D2:D{last})"
    ws["A4"], ws["B4"] = "Расчётный остаток (Computed closing)", "=B2+B3"
    ws["A5"], ws["B5"] = "Остаток по выписке (Statement closing)", float(st.closing_balance) if st and st.closing_balance is not None else 0
    ws["A6"], ws["B6"] = "Разница (Difference, must be 0.00)", "=B4-B5"
    for r in range(2, 7):
        ws.cell(row=r, column=2).number_format = NUM
    ws["A6"].font = ws["B6"].font = Font(bold=True)
    ws["A8"], ws["B8"] = "Статусы операций (Status counts)", "Кол-во (Count)"
    ws["A8"].font = ws["B8"].font = Font(bold=True)
    for i, s in enumerate(STATUS_ORDER):
        r = 9 + i
        ws.cell(row=r, column=1, value=STATUS_RU[s])
        ws.cell(row=r, column=2, value=f'=COUNTIF(Reconciled!F:F,"{s}")')
    r = 9 + len(STATUS_ORDER) + 1
    ws.cell(row=r, column=1, value="Режим (Mode)")
    ws.cell(row=r, column=2, value="LIVE" if result.mode == "live" else "OFFLINE / CACHED TRACE")
    ws.cell(row=r + 1, column=1, value="Инвариант баланса (Invariant)")
    ws.cell(row=r + 1, column=2, value="OK" if result.invariant_ok else "FAIL")
    ws.cell(row=r + 1, column=2).font = Font(bold=True, color="006100" if result.invariant_ok else "9C0006")
    ws.cell(row=r + 2, column=1, value="Разница по движку (Engine diff)")
    ws.cell(row=r + 2, column=2, value=float(result.balance_diff)).number_format = NUM
    ws.column_dimensions["A"].width = 44
    ws.column_dimensions["B"].width = 26

    # ---- Reconciled
    ws = wb.create_sheet("Reconciled")
    _header(ws, ["ID", "Дата (Date)", "Описание (Description)", "Сумма (Amount)", "Валюта (Cur)",
                 "Статус (Status)", "Документы (Docs)", "Тип связи (Match kind)",
                 "Вердикт верификатора (Verifier)", "Доказательство (Evidence)", "Примечание (Note)"],
            [9, 12, 38, 16, 9, 18, 22, 14, 38, 50, 36])
    for t in txs:
        m = best_match(result, t.id)
        ev = [t.evidence] + (m.evidence if m else [])
        verdict = ""
        if m:
            verdict = m.status + (f": {m.verifier_reason}" if m.verifier_reason else "")
        ws.append([t.id, t.date, t.description, float(t.amount), t.currency, t.status or "",
                   ", ".join(m.doc_ids) if m else "", m.kind if m else "", verdict,
                   "\n".join(f"{e.file} ({e.locator})" for e in ev), t.note])
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
        row[1].number_format = "yyyy-mm-dd"
        row[3].number_format = NUM
    _finish(ws, 11)
    rng = f"A2:K{last}"
    for s, color in FILLS.items():
        ws.conditional_formatting.add(
            rng, FormulaRule(formula=[f'$F2="{s}"'], fill=PatternFill("solid", bgColor=color, fgColor=color)))

    # ---- Discrepancies
    ws = wb.create_sheet("Discrepancies")
    _header(ws, ["Тип (Kind)", "Операции (Tx)", "Документы (Docs)", "Сообщение (Message)",
                 "Сумма (Amount)", "Доказательство (Evidence)"], [20, 18, 18, 60, 16, 60])
    for i in result.issues:
        ws.append([i.kind, ", ".join(i.tx_ids), ", ".join(i.doc_ids), i.message, float(i.amount),
                   "\n".join(fmt_ev(e) for e in i.evidence)])
    for row in ws.iter_rows(min_row=2):
        row[4].number_format = NUM
    _finish(ws, 6)

    # ---- Missing Docs
    ws = wb.create_sheet("Missing Docs")
    _header(ws, ["Категория (Category)", "ID", "Дата (Date)", "Контрагент/описание (Party)",
                 "Сумма (Amount)", "Валюта (Cur)", "Примечание (Note)"], [26, 14, 12, 42, 16, 9, 40])
    for t in txs:
        if t.status == "missing_document":
            ws.append(["Нет документа к операции (Tx without doc)", t.id, t.date, t.description,
                       float(t.amount), t.currency, t.note])
    for i in result.issues:
        if i.kind == "unpaid_document":
            for did in i.doc_ids or [""]:
                d = docs.get(did)
                ws.append(["Неоплаченный документ (Unpaid doc)", did, d.date if d else None,
                           (d.vendor if d else "") or i.message, float(d.amount if d else i.amount),
                           d.currency if d else "", i.message])
    for row in ws.iter_rows(min_row=2):
        row[2].number_format = "yyyy-mm-dd"
        row[4].number_format = NUM
    _finish(ws, 7)

    # ---- Evidence Audit Trail
    ws = wb.create_sheet("Evidence Audit Trail")
    _header(ws, ["Раздел (Section)", "Операции (Tx)", "Документы (Docs)", "Тип (Kind)", "Статус (Status)",
                 "Пояснение (Explanation)", "Причина верификатора (Verifier reason)", "Курс (FX)",
                 "Разница (Diff)", "Файл (File)", "Локатор (Locator)", "Цитата (Quote)"],
            [14, 14, 18, 10, 11, 50, 44, 10, 12, 26, 16, 50])
    for m in result.matches:
        ws.append(["match", ", ".join(m.tx_ids), ", ".join(m.doc_ids), m.kind, m.status, m.explanation,
                   m.verifier_reason, float(m.fx_rate) if m.fx_rate is not None else None,
                   float(m.difference), "", "", ""])
        for e in m.evidence:
            ws.append(["evidence", ", ".join(m.tx_ids), ", ".join(m.doc_ids), "", m.status, "", "", None,
                       None, e.file, e.locator, e.quote])
    for row in ws.iter_rows(min_row=2):
        row[8].number_format = NUM
        if row[4].value == "rejected":
            for c in row:
                c.fill = PatternFill("solid", fgColor="FFC7CE")
    _finish(ws, 12)

    # ---- Quarantine
    ws = wb.create_sheet("Quarantine")
    _header(ws, ["Файл (File)", "Локатор (Locator)", "Причина (Reason)", "Исходные данные (Raw)"],
            [30, 18, 50, 70])
    for q in result.inputs.quarantine:
        ws.append([q.file, q.locator, q.reason, q.raw])
    _finish(ws, 4)

    wb.save(path)
    return path
