"""Formula injection is neutralised in exported spreadsheets; zip bombs are refused."""
import io
import zipfile

import pytest

from ledgerproof.exporters._common import safe_cell


def test_safe_cell():
    assert safe_cell('=HYPERLINK("http://evil","x")').startswith("'=")
    assert safe_cell("@SUM(A1)").startswith("'@")
    assert safe_cell("FIGMA INC") == "FIGMA INC"
    assert safe_cell(12.5) == 12.5


def test_zip_bomb_refused():
    import app

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("statement.csv", b"0" * (60 * 1024 * 1024))   # 60 MB of zeros compresses ~1000x

    class Up:
        name = "bomb.zip"

        def getvalue(self):
            return buf.getvalue()

    with pytest.raises(zipfile.BadZipFile):
        app.build_folder_from_uploads([Up()])
