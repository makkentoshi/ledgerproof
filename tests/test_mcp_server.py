"""MCP server tools work end to end (called directly, offline) and the server lists them over stdio."""

import asyncio
import sys
from pathlib import Path

from ledgerproof import mcp_server

ROOT = Path(__file__).resolve().parents[1]


def test_tools_offline():
    res = mcp_server.close_month("", offline=True)
    assert "error" not in res
    assert res["transactions"] == 15
    assert res["balance_state"] in {"verified", "explained"}
    assert any(i["kind"] == "duplicate_charge" for i in res["issues"])
    assert Path(res["files"]["xlsx"]).exists()

    tx = mcp_server.explain_transaction("TX011")
    assert tx["status"] == "matched" and tx["matches"]
    assert mcp_server.list_issues("duplicate_charge")
    drafts = mcp_server.list_drafts()
    assert any("dispute" in d["file"] for d in drafts)


def test_stdio_lists_tools():
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def run():
        params = StdioServerParameters(command=sys.executable, args=["-m", "ledgerproof.mcp_server"], cwd=str(ROOT))
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                tools = {t.name for t in (await s.list_tools()).tools}
                assert {"close_month", "explain_transaction", "list_issues", "list_drafts"} <= tools
                out = await s.call_tool("close_month", {"folder": "", "offline": True})
                assert not out.isError

    asyncio.run(run())
