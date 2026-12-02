"""The web UI must accept every input the CLI accepts: .xlsx statements, several statements, OCR cache, traces."""
import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import app  # noqa: E402
from ledgerproof.cli import close_month  # noqa: E402


class _Upload(io.BytesIO):
    def __init__(self, name, data):
        super().__init__(data)
        self.name = name
        self.size = len(data)


def _zip_of(folder: Path) -> _Upload:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for p in folder.rglob("*"):
            if p.is_file():
                z.write(p, p.relative_to(folder).as_posix())
    return _Upload(folder.name + ".zip", buf.getvalue())


def test_xlsx_statement_folder_is_valid():
    assert app.validate_folder(ROOT / "sample_data" / "december_close") is None


def test_multi_account_zip_keeps_every_statement():
    root, seen = app.build_folder_from_uploads([_zip_of(ROOT / "sample_data" / "multi_account_close")])
    assert len(seen.get("statements", [])) == 3
    res = close_month(root, offline=True, quiet=True)
    assert len(res.inputs.statement.transactions) == 14


def test_scanned_zip_brings_its_ocr_cache():
    root, _ = app.build_folder_from_uploads([_zip_of(ROOT / "sample_data" / "scanned_close")])
    assert (root / "ocr_cache.json").exists()
    res = close_month(root, offline=True, quiet=True)
    assert sum(1 for d in res.inputs.documents if "OCR" in d.evidence.locator) >= 3
