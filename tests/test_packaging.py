"""Installation and launch: one set of versions, local address only, everything the page needs is packed."""
import re
import socket
import tomllib
from pathlib import Path

from ledgerproof import launcher, paths

ROOT = Path(__file__).resolve().parents[1]
PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def test_versions_match_requirements():
    pins = set(re.findall(r"^[\w-]+==[\w.]+", (ROOT / "requirements.txt").read_text(encoding="utf-8"), re.M))
    assert set(PROJECT["project"]["dependencies"]) | set(PROJECT["dependency-groups"]["dev"]) == pins


def test_everything_the_page_reads_is_packed():
    packed = PROJECT["tool"]["hatch"]["build"]["targets"]["wheel"]["force-include"]
    assert all((ROOT / p).exists() for p in packed)
    used = set(re.findall(r'ASSETS / "([^"]+)"', (ROOT / "app.py").read_text(encoding="utf-8")))
    assert used and {f"assets/{u}" for u in used} <= set(packed)


def test_source_folder_keeps_its_places():
    assert paths.IS_SOURCE and paths.OUT == ROOT / "out" and paths.APP == ROOT / "app.py" and paths.ENV_FILE == ROOT / ".env"


def test_server_is_local_and_silent():
    flags = launcher.streamlit_flags(8600)
    assert {"--server.address=localhost", "--server.port=8600", "--server.headless=true", "--browser.gatherUsageStats=false"} <= set(flags)


def test_busy_port_is_skipped():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen()
        busy = s.getsockname()[1]
        assert launcher.free_port(busy, 20) != busy


def test_windows_launcher_has_windows_line_ends():
    data = (ROOT / "LedgerProof.cmd").read_bytes()
    assert b"\r\n" in data and b"\n" not in data.replace(b"\r\n", b"")
