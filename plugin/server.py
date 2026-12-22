"""LedgerProof for Claude: starts the local MCP server. No API key is used and no network request is made."""
import os

os.environ["LEDGERPROOF_LOCAL"] = "1"   # must be set before the server module is imported

from ledgerproof.mcp_server import main  # noqa: E402

if __name__ == "__main__":
    main()
