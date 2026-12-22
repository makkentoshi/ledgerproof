"""The plugin folder is a faithful copy of the engine, follows the directory rules and cannot reach the network."""
import asyncio
import json
import os
import re
import sys
import tomllib
from pathlib import Path

import ledgerproof

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugin"
sys.path.insert(0, str(ROOT / "scripts"))

import build_plugin  # noqa: E402


def _json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def test_copy_is_up_to_date():
    """Failed? Run: python scripts/build_plugin.py"""
    want = build_plugin.generated()
    have = {p.relative_to(PLUGIN).as_posix() for p in (PLUGIN / "ledgerproof").rglob("*")
            if p.is_file() and "__pycache__" not in p.parts}
    assert have == {k for k in want if k.startswith("ledgerproof/")}
    assert [k for k, v in want.items() if build_plugin.content(PLUGIN / k) != v] == []


def test_one_version_everywhere():
    server = _json("server.json")
    v = build_plugin.VERSION
    assert ledgerproof.__version__ == v == _json("plugin/.claude-plugin/plugin.json")["version"] == server["version"]
    assert f"/v{v}/ledgerproof-{v}.mcpb" in server["packages"][0]["identifier"]
    assert len(server["description"]) <= 100


def test_lockfile_pins_what_the_plugin_declares():
    lock = tomllib.loads((PLUGIN / "uv.lock").read_text(encoding="utf-8"))
    pinned = {f"{p['name']}=={p['version']}" for p in lock["package"]}
    project = tomllib.loads((PLUGIN / "pyproject.toml").read_text(encoding="utf-8"))
    assert set(project["project"]["dependencies"]) <= pinned
    assert not {"anthropic", "streamlit"} & {p["name"] for p in lock["package"]}
    assert set(project) == {"project"}   # the directory refuses [tool] and [build-system]


def test_directory_file_rules():
    files = [p for p in PLUGIN.rglob("*") if p.is_file() and not {"__pycache__", ".venv"} & set(p.parts)]
    assert len(files) < 512 and all(p.stat().st_size < 256 * 1024 for p in files)
    assert all(p.name.isascii() for p in files)
    readme = re.sub(r"```.*?```", "", (PLUGIN / "README.md").read_text(encoding="utf-8"), flags=re.S)
    assert len(readme.split()) > 40 and "## Privacy Policy" in readme


def test_server_is_local_even_with_a_key(tmp_path):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    # any import of the API client or outgoing connection would fail the run
    (tmp_path / "sitecustomize.py").write_text(
        "import sys, socket\nsys.modules['anthropic'] = None\n"
        "def _no(self, addr):\n    if addr[0] not in ('127.0.0.1', '::1'): raise SystemExit('network call')\n"
        "    return _real(self, addr)\n_real = socket.socket.connect\nsocket.socket.connect = _no\n", encoding="utf-8")
    env = {**os.environ, "ANTHROPIC_API_KEY": "fake", "HOME": str(tmp_path), "USERPROFILE": str(tmp_path),
           "PYTHONPATH": str(tmp_path), "CLAUDE_PROJECT_DIR": str(ROOT / "sample_data")}

    async def run():
        params = StdioServerParameters(command=sys.executable, args=[str(PLUGIN / "server.py")], cwd=str(tmp_path), env=env)
        async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
            info = await s.initialize()
            assert info.serverInfo.version == ledgerproof.__version__
            tools = {t.name: t for t in (await s.list_tools()).tools}
            assert set(tools["close_month"].inputSchema["properties"]) == {"folder"}
            assert all(t.title and t.annotations.openWorldHint is False for t in tools.values())
            assert [n for n, t in tools.items() if not t.annotations.readOnlyHint] == ["close_month"]
            sample = json.loads((await s.call_tool("close_month", {})).content[0].text)
            assert sample["mode"] == "offline" and sample["transactions"] == 15
            assert Path(sample["files"]["xlsx"]).is_relative_to(tmp_path / "LedgerProof")
            # a relative path is taken from the user's project; this month has payments no trace explains
            own = json.loads((await s.call_tool("close_month", {"folder": "cases/dup_vs_repeat"})).content[0].text)
            assert own["mode"] == "offline" and own["transactions"] > 0
            assert (await s.call_tool("list_drafts", {})).isError is False

    asyncio.run(run())
