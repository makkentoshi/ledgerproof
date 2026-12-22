# AGENTS.md — guide for an AI agent reviewing LedgerProof

No network or API key is needed. Project rules: [`CLAUDE.md`](CLAUDE.md).

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt                         # ~5–7 min (Streamlit is the heavy part)
python -m ledgerproof run          # November sample; ends "Balance: diff 5000.00 → GAP EXPLAINED BY QUARANTINED ROWS"
                                   # and "Python resolved 11/15 transactions at 0 tokens ... Claude: 2 linked, 2 accepted"
python -m ledgerproof eval --all   # one table over 8 datasets + red-team replay row, ends "OVERALL: PASS" (exit 0)
python -m pytest -q                # 383 tests
streamlit run app.py               # web UI (EN / RU / KZ)
python -m ledgerproof.mcp_server   # MCP tools: close_month, explain_transaction, list_issues, list_drafts
```

- Without `ANTHROPIC_API_KEY` the Claude stage replays recorded, verified traces (`sample_data/*/cached_trace.json`)
  and OCR transcriptions (`sample_data/scanned_close/ocr_cache.json`); edit an input the agent relied on and the
  replay refuses honestly. All Python checks (amounts, direction, dates, quotes, sender) re-run on every replay.
- `plugin/ledgerproof` is a generated copy for the Claude plugin: edit `ledgerproof/`, then run `python scripts/build_plugin.py`.
- Key code: `ledgerproof/engine.py` (Decimal matching, balance invariant), `ledgerproof/agent.py` (proposer +
  isolated verifier + Python veto), `ledgerproof/privacy.py` (local masking before any request), `ledgerproof/parsers/` (dirty CSV/XLSX/PDF/OCR/EML), `ledgerproof/exporters/`.
- Datasets: `november_close`, `december_close` (XLSX holdout), `adversarial_close` (prompt injection, forged
  discount; plus `redteam_trace.json`), `scanned_close` (OCR), `multi_account_close` (3 statements), `cases/*`.
