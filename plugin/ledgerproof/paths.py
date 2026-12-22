"""Where things live: in a source folder (git clone or an unpacked ZIP) or in an installed package.

Source folder: samples, `.env` and results stay next to the code, as before.
Installed (`uvx`, `pip`): samples and the web page travel inside the package, results and `.env` go to
`~/LedgerProof`, because nobody should have to look for their reports in site-packages.
"""

from __future__ import annotations

from pathlib import Path

_PACKAGE = Path(__file__).resolve().parent
_SOURCE = _PACKAGE.parent
IS_SOURCE = (_SOURCE / "app.py").is_file() and (_SOURCE / "sample_data").is_dir()

DATA = _SOURCE if IS_SOURCE else _PACKAGE / "_data"          # app.py, sample_data/, .streamlit/
HOME = _SOURCE if IS_SOURCE else Path.home() / "LedgerProof"  # out/, .env
APP = DATA / "app.py"
SAMPLES = DATA / "sample_data"
OUT = HOME / "out"
ENV_FILE = HOME / ".env"
