# LedgerProof — project rules

Local month-end close agent for sole proprietors / freelancers / micro-business:
bank statement CSV + invoice/receipt PDFs + supplier emails (.eml) -> reconciled month,
discrepancies, missing documents, ready-to-use output files.

## Hard rules
- **No money arithmetic in the LLM.** All amounts are `decimal.Decimal`; sums, FX, splits and the
  balance invariant are computed in Python (`ledgerproof/engine.py`).
- **Balance invariant must hold:** `opening + sum(transactions) == closing` and every transaction ends
  in exactly one status. Report diff `0.00` or fail loudly.
- **Every conclusion carries evidence** (`Evidence(file, locator, quote)`): file name + line/page + quoted text.
- **Claude proposes, an isolated verifier disposes.** The verifier sees only the proposed link and raw
  source snippets, never the proposer's reasoning. Rejected links go back as feedback (max 3 rounds).
- **Works without an API key.** No `ANTHROPIC_API_KEY` -> deterministic engine + replay of the cached,
  verified agent trace (`sample_data/*/cached_trace.json`), clearly labelled `[OFFLINE / CACHED TRACE]`.
- **Dirty input never crashes the run.** Bad rows/files go to the quarantine log with a reason.
- Inputs are never modified; outputs go to a new run folder.
- Model: `claude-opus-5-5` by default (proposer), verifier the same model in a separate request; model and effort are set only in `ledgerproof/llm.py`. Python 3.11+.

## Layout
- `ledgerproof/models.py` — dataclasses shared by every module (do not change field names casually).
- `ledgerproof/parsers/` — `bank_csv.py`, `invoices.py` (PDF/TXT), `emails.py` (.eml).
- `ledgerproof/engine.py` — deterministic matching + invariant.
- `ledgerproof/agent.py` — Claude proposer + verifier + offline replay.
- `ledgerproof/exporters/` — XLSX (live formulas), accounting CSV, .eml drafts, HTML report.
- `ledgerproof/cli.py` — `python -m ledgerproof run|eval`.
- `scripts/generate_samples.py` — builds `sample_data/` with `ground_truth.json`.
- `tests/` — pytest; `python -m ledgerproof eval` scores against ground truth.
