"""The upload path (files and ZIP) builds a valid input folder and closes the month."""

import io
import zipfile
from pathlib import Path

import app
from ledgerproof.cli import close_month

SAMPLE = Path(__file__).resolve().parents[1] / "sample_data" / "november_close"


class FakeUpload:
    def __init__(self, path: Path):
        self.name = path.name
        self._data = path.read_bytes()

    def getvalue(self) -> bytes:
        return self._data

    def read(self) -> bytes:
        return self._data


def _sample_files():
    return [p for p in SAMPLE.rglob("*") if p.is_file() and p.name not in {"ground_truth.json", "cached_trace.json"}]


def _check(folder: Path):
    assert app.validate_folder(folder) is None
    result = close_month(folder, offline=True, quiet=True)
    assert len(result.inputs.statement.transactions) == 15
    assert result.balance_state in {"verified", "explained"}


def test_individual_uploads():
    folder, _ = app.build_folder_from_uploads([FakeUpload(p) for p in _sample_files()])
    _check(folder)


def test_zip_upload(tmp_path):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for p in _sample_files():
            z.write(p, p.relative_to(SAMPLE).as_posix())
    zp = tmp_path / "november.zip"
    zp.write_bytes(buf.getvalue())
    folder, _ = app.build_folder_from_uploads([FakeUpload(zp)])
    _check(folder)
