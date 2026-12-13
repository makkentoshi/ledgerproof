"""`ledgerproof ui`: start the web page on this computer and open it in the browser.

Streamlit is started with our own settings whatever folder the user is in: local address only, no usage statistics.
The browser is opened here, not by Streamlit, because its first start would otherwise stop and ask for an e-mail.
"""

from __future__ import annotations

import socket
import subprocess
import sys
import threading
import time
import tomllib
import urllib.request
import webbrowser

from .paths import APP, DATA, OUT

HOST = "localhost"
FIRST_PORT = 8501


def free_port(first: int = FIRST_PORT, tries: int = 50) -> int:
    for port in range(first, first + tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.3)
            if s.connect_ex(("127.0.0.1", port)) == 0:
                continue                      # somebody answers there, perhaps another LedgerProof
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise OSError(f"no free port between {first} and {first + tries - 1}")


def streamlit_flags(port: int) -> list[str]:
    """Our .streamlit/config.toml as command-line flags; the local-only address can never be lost."""
    settings = tomllib.loads((DATA / ".streamlit" / "config.toml").read_text(encoding="utf-8"))
    settings.setdefault("server", {}).update(headless=True, address=HOST, port=port)
    settings.setdefault("browser", {})["gatherUsageStats"] = False
    return [f"--{section}.{key}={str(v).lower() if isinstance(v, bool) else v}" for section, kv in settings.items() for key, v in kv.items()]


def _open_when_ready(url: str, process: subprocess.Popen, timeout: float = 120) -> None:
    end = time.monotonic() + timeout
    while time.monotonic() < end and process.poll() is None:
        try:
            with urllib.request.urlopen(f"{url}/_stcore/health", timeout=1) as r:
                if r.status == 200:
                    print(f"\n  LedgerProof открыт в браузере: {url}\n  Результаты сохраняются в папку: {OUT}\n"
                          "  Чтобы выключить программу, закройте это окно.\n", flush=True)
                    webbrowser.open(url)
                    return
        except OSError:
            time.sleep(0.4)


def run_ui(port: int | None = None, open_browser: bool = True) -> int:
    port = port or free_port()
    print("  Запускаю LedgerProof, это займёт несколько секунд...", flush=True)
    process = subprocess.Popen([sys.executable, "-m", "streamlit", "run", str(APP), *streamlit_flags(port)])
    if open_browser:
        threading.Thread(target=_open_when_ready, args=(f"http://{HOST}:{port}", process), daemon=True).start()
    try:
        return process.wait()
    except KeyboardInterrupt:
        process.terminate()
        return 0
