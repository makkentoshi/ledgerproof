"""Build the Claude plugin (plugin/) and the MCP bundle (dist/*.mcpb) from the main source.

People who install the plugin get only the plugin folder, so it has to hold a copy of the engine. The copy is generated
here and compared by tests/test_plugin.py; never edit plugin/ledgerproof by hand.

Usage:
  python scripts/build_plugin.py            copy the engine, the sample and the versions into plugin/
  python scripts/build_plugin.py --bundle   also pack dist/ledgerproof-<version>.mcpb and write server.json with its SHA-256
After changing a dependency: uv lock --project plugin
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugin"
PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
VERSION = PROJECT["version"]
NAME = "io.github.makkentoshi/ledgerproof"
REPO = "https://github.com/makkentoshi/ledgerproof"

# the web page is not part of the plugin, and without `anthropic` it cannot call the API even by mistake
SKIP_MODULES = {"launcher.py", "ui_i18n.py", "ui_visuals.py", "__main__.py"}
SKIP_DEPENDENCIES = ("anthropic", "streamlit")
SAMPLE = "sample_data/november_close"
TEXT = {".py", ".csv", ".eml", ".json", ".md", ".toml", ".lock", ""}


def content(p: Path) -> bytes:
    """Text with Unix line ends, whatever git did to it on this computer."""
    data = p.read_bytes()
    return data.replace(b"\r\n", b"\n") if p.suffix in TEXT else data


def pyproject() -> bytes:
    deps = [d for d in PROJECT["dependencies"] if not d.startswith(SKIP_DEPENDENCIES)]
    lines = "".join(f'    "{d}",\n' for d in deps)
    return (f'[project]\nname = "ledgerproof-plugin"\nversion = "{VERSION}"\n'
            f'requires-python = "{PROJECT["requires-python"]}"\ndependencies = [\n{lines}]\n').encode()


def generated() -> dict[str, bytes]:
    """Relative path in plugin/ -> content, for everything that is not written by hand."""
    out = {"pyproject.toml": pyproject(), "LICENSE": content(ROOT / "LICENSE")}
    for p in sorted((ROOT / "ledgerproof").rglob("*.py")):
        if p.name not in SKIP_MODULES:
            out[p.relative_to(ROOT).as_posix()] = content(p)
    for p in sorted((ROOT / SAMPLE).rglob("*")):
        if p.is_file() and p.name != "ground_truth.json":
            out["ledgerproof/_data/" + p.relative_to(ROOT).as_posix()] = content(p)
    return out


def sync() -> None:
    files = generated()
    for old in (PLUGIN / "ledgerproof").rglob("*"):
        if old.is_file() and old.relative_to(PLUGIN).as_posix() not in files:
            old.unlink()
    for rel, data in files.items():
        dst = PLUGIN / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
    manifest = PLUGIN / ".claude-plugin" / "plugin.json"
    text = content(manifest).decode("utf-8")
    manifest.write_text(re.sub(r'"version": "[^"]+"', f'"version": "{VERSION}"', text), encoding="utf-8", newline="\n")


def bundle_manifest() -> dict:
    plugin = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    return {
        "manifest_version": "0.4", "name": plugin["name"], "display_name": "LedgerProof", "version": VERSION,
        "description": plugin["description"], "author": plugin["author"], "homepage": plugin["homepage"],
        "repository": {"type": "git", "url": REPO}, "support": f"{REPO}/issues", "license": "MIT",
        "keywords": plugin["keywords"],
        "server": {"type": "uv", "entry_point": "server.py",
                   "mcp_config": {"command": "uv", "args": ["run", "--directory", "${__dirname}", "--frozen", "--no-dev", "server.py"]}},
        "tools": [
            {"name": "close_month", "description": "Reconcile a month folder and save the results"},
            {"name": "explain_transaction", "description": "Why one payment has its status, with quotes"},
            {"name": "list_issues", "description": "Duplicates, missing documents, unpaid invoices, unreadable rows"},
            {"name": "list_drafts", "description": "Prepared emails; nothing is sent"},
        ],
        "compatibility": {"platforms": ["win32", "darwin", "linux"], "runtimes": {"python": PROJECT["requires-python"]}},
    }


def bundle() -> Path:
    files = {**generated(), "server.py": content(PLUGIN / "server.py"), "README.md": content(PLUGIN / "README.md"),
             "uv.lock": content(PLUGIN / "uv.lock"),
             "manifest.json": json.dumps(bundle_manifest(), ensure_ascii=False, indent=2).encode("utf-8")}
    dst = ROOT / "dist" / f"ledgerproof-{VERSION}.mcpb"
    dst.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in sorted(files):
            z.writestr(zipfile.ZipInfo(rel, (2026, 1, 1, 0, 0, 0)), files[rel], zipfile.ZIP_DEFLATED)
    return dst


def server_json(mcpb: Path) -> dict:
    return {
        "$schema": "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json",
        "name": NAME, "title": "LedgerProof",
        "description": "Match a bank statement with invoices and emails locally; evidence for every line.",
        "version": VERSION, "websiteUrl": "https://ledgerproof.clicki.workers.dev",
        "repository": {"url": REPO, "source": "github"},
        "packages": [{"registryType": "mcpb", "identifier": f"{REPO}/releases/download/v{VERSION}/{mcpb.name}",
                      "fileSha256": hashlib.sha256(mcpb.read_bytes()).hexdigest(), "transport": {"type": "stdio"}}],
    }


if __name__ == "__main__":
    sync()
    print(f"plugin/ is up to date, version {VERSION}")
    if "--bundle" in sys.argv[1:]:
        out = bundle()
        (ROOT / "server.json").write_text(json.dumps(server_json(out), indent=2) + "\n", encoding="utf-8", newline="\n")
        print(f"{out} ({out.stat().st_size // 1024} KB), server.json updated")
