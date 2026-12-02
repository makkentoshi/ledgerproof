"""Exporters: XLSX, accounting CSV, .eml drafts, HTML report."""

from __future__ import annotations

from pathlib import Path

from ..models import CloseResult
from .accounting_csv import export_accounting_csv
from .eml_drafter import export_drafts
from .html_report import export_html
from .xlsx_exporter import export_xlsx

__all__ = ["export_all", "export_xlsx", "export_accounting_csv", "export_drafts", "export_html"]


def export_all(result: CloseResult, out_dir: Path) -> dict[str, Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    drafts = out_dir / "drafts"
    export_drafts(result, drafts)
    return {
        "xlsx": export_xlsx(result, out_dir / "monthly_close.xlsx"),
        "csv": export_accounting_csv(result, out_dir / "accounting_import.csv"),
        "drafts": drafts,
        "html": export_html(result, out_dir / "report.html"),
    }
