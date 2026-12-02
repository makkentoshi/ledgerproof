"""Excel (.xlsx) bank statement reader: workbook -> rows -> bank_csv.parse_table. Never raises."""

from __future__ import annotations

from pathlib import Path

from ..models import QuarantineItem, Statement
from .bank_csv import parse_table


def parse_xlsx(path: Path) -> tuple[Statement | None, list[QuarantineItem]]:
    path = Path(path)
    name = path.name
    try:
        if path.stat().st_size == 0:
            return None, [QuarantineItem(name, "file", "empty file")]
        from openpyxl import load_workbook
        if path.stat().st_size > 20 * 1024 * 1024:
            return None, [QuarantineItem(name, "file", "xlsx larger than 20 MB — not a bank statement export")]
        wb = load_workbook(str(path), data_only=True, read_only=True)
    except Exception as exc:  # noqa: BLE001 - corrupt zip, password-protected, renamed .xls ...
        return None, [QuarantineItem(name, "file", f"unreadable xlsx: {type(exc).__name__}: {exc}"[:200])]

    q: list[QuarantineItem] = []
    statement: Statement | None = None
    sheets = [ws for ws in wb.worksheets if ws.sheet_state == "visible"] or list(wb.worksheets)
    failures: list[QuarantineItem] = []
    for ws in sheets:
        try:
            rows = []
            for n, vals in enumerate(ws.iter_rows(values_only=True), start=1):
                if n > 50_000:   # far beyond any monthly statement; guards against declared-dimension bombs
                    break
                rows.append((f"sheet {ws.title}, row {n}", list(vals), None))
            st, sq = parse_table(name, rows, lenient_footer=True)
        except Exception as exc:  # noqa: BLE001
            failures.append(QuarantineItem(name, f"sheet {ws.title}", f"sheet unreadable: {type(exc).__name__}: {exc}"[:200]))
            continue
        if st is None:
            failures += [QuarantineItem(i.file, f"sheet {ws.title}", i.reason, i.raw) for i in sq]
            continue
        if statement is None:
            statement, q = st, sq
        else:
            q.append(QuarantineItem(name, f"sheet {ws.title}", f"second statement table ignored ({len(st.transactions)} rows)"))
    if statement is None:
        reason = failures[0].reason if failures else "no sheets"
        return None, [QuarantineItem(name, "file", f"no statement table in any sheet: {reason}",
                                     failures[0].raw if failures else "")]
    return statement, q
