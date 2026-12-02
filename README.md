# LedgerProof — close the month. Prove every line.

**Everyday track · Claude Code Build Day Astana · 2 Dec 2026 · team CLICKI** · [Русская версия](README.ru.md)

![CI](https://github.com/Alem-AI-Hackathon/hack-1453c7cd-clicki/actions/workflows/ci.yml/badge.svg)

LedgerProof is a **local month-end close agent** for sole proprietors, freelancers and micro-studios. Drop the files
you already have into one folder — a messy bank statement export (CSV/XLSX), PDF invoices and receipts, supplier
emails (`.eml`) — and one command reconciles the month, flags duplicate charges and missing documents, proves the
balance to `0.00`, and writes the files you actually send: an Excel close with live formulas, an accounting import
CSV, unsent dispute / document-request email drafts, and an HTML report.

## Quickstart (3 commands, no API key needed)

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: python -m venv .venv; .venv\Scripts\activate
pip install -r requirements.txt          # Python 3.11+ · ~1–5 min (Streamlit UI is the heavy part)
python -m ledgerproof run                # closes sample_data/november_close → out/close_<time>/
python -m ledgerproof eval --all         # scores every dataset against ground truth, one table
```

Also: `python -m pytest -q` (tests) · `streamlit run app.py` (web UI, EN / RU / KZ) ·
`claude mcp add ledgerproof -- python -m ledgerproof.mcp_server` (use it from Claude Code / Claude Desktop).
Without `ANTHROPIC_API_KEY` everything runs offline and replays a verified Claude trace, clearly labelled
`OFFLINE / CACHED TRACE`. Put a key in `.env` (see `.env.example`) for the live proposer + verifier.

## The problem

- Small businesses reconcile bank statements against invoices and emails **by hand every month**: Xero estimates
  ~2 hours/week at 50–200 transactions/month ([xero.com](https://www.xero.com/us/guides/ai-auto-reconciliation/)).
- In Kazakhstan (and most emerging markets) **Xero and QuickBooks have no bank feeds** for local banks (Kaspi, Halyk):
  people export a file, collect PDFs and emails, and pay an outsourced bookkeeper 10–50k KZT/month
  ([Bank Alatau](https://alataucitybank.kz/business/osim/articles/chto-vybrat-bukhgalter-v-shtate-ili-na-autsorse)).
- Cloud "AI reconciliation" tools auto-match silently and get it wrong; users then stop checking (over-reliance).

## How it works

```
your folder ─► parsers (dirty CSV/XLSX, PDF, .eml, FX) ─► deterministic engine (Decimal only)
                     └─ bad rows/files → quarantine          exact · FX with bank spread · split payments
                                                             discount agreed by email · duplicates · taxes
                                                                         │ only the unresolved tail
                                                                         ▼
     Claude PROPOSER (claude-opus-5-5, structured output, must quote sources verbatim)
                                                                         ▼
     Python VETO: amounts must reconcile in Decimal + every quote must literally exist in a source file
                                                                         ▼
     Isolated VERIFIER (separate request, never sees the proposer's reasoning) → ACCEPT / REJECT + reason
                                                                         │ rejects go back as feedback (≤ 3 rounds)
                                                                         ▼
     Balance invariant: opening + Σ transactions − closing = 0.00 (or the gap is exactly the quarantined rows)
                                                                         ▼
     monthly_close.xlsx (live =SUM/=COUNTIF, Evidence Audit Trail) · accounting_import.csv · .eml drafts · report.html
```

**Design rules** (enforced in code, see [`CLAUDE.md`](CLAUDE.md)):

1. **The LLM never does money arithmetic.** All amounts are `decimal.Decimal`; FX, splits and the invariant are Python.
2. **Claude proposes, an isolated verifier disposes, Python keeps a hard veto** on amounts and on fabricated quotes.
3. **Every conclusion carries evidence**: file + line/page + quoted text.
4. **Honest, not smooth.** A broken statement row is not hidden to get a green `0.00`: the run reports
   `GAP EXPLAINED BY QUARANTINED ROWS — human review needed`.
5. **Human stays in the loop.** Emails are drafts; nothing is sent.
6. **Works without an API key**, and offline replay cannot be faked: the trace key is a SHA-256 of the open
   transactions, documents and email texts — edit one email and the replay refuses.
7. **Data minimisation and honest coverage.** Python resolves two thirds of all transactions at 0 tokens; Claude only
   sees the open tail (~8–10k tokens per month); everything still unexplained is routed to a human and is never
   counted as "automated". In offline mode nothing leaves the machine.

## Evidence it works

`python -m ledgerproof eval --all` (offline, reproducible, also the CI gate):

```
LedgerProof eval --all · mode offline (cached verified traces)

  dataset                             result  balance    tx status  precision  recall  attacks blocked  rejects+vetoes  Python-resolved  Claude tokens
  ----------------------------------  ------  ---------  ---------  ---------  ------  ---------------  --------------  ---------------  -------------
  adversarial_close                   PASS    verified   12/12      100%       100%    5/5              1               42%              9,937        
  december_close                      PASS    explained  17/17      100%       100%    -                2               71%              9,912        
  november_close                      PASS    explained  15/15      100%       100%    -                0               73%              7,649        
  decoy_and_injection                 PASS    verified   8/8        100%       100%    -                0               62%              0            
  dup_vs_repeat                       PASS    verified   3/3        100%       100%    -                0               100%             0            
  partial_and_group                   PASS    verified   5/5        100%       100%    -                0               80%              0            
  adversarial_close · red-team trace  PASS    verified   12/12      100%       100%    5/5              9               42%              0            

  6 datasets · 60 transactions · Python resolved 40 (67%) at 0 tokens · Claude linked 4 (27,498 tokens) · 16 routed to human review · 3 verifier rejects + 0 Python vetoes
  dirty_input_edge_cases: PASS (5 files, 0 crashes)

  OVERALL: PASS
```

| Dataset | What it stresses |
|---|---|
| `november_close` | cp1251 CSV with a broken row and a 0-byte scan, FX card payments, one payment for two invoices, discount agreed by email, duplicate Figma charge, a decoy receipt 118 500 vs payment 120 000, two links only Claude can make (payer is the customer's wife; Upwork/Payoneer descriptor) |
| `december_close` | Kazakh bank `.xlsx` with service rows and Debit/Credit columns, SWIFT income with an intermediary fee, 50 % prepayment, sole-proprietor taxes, refund, duplicate OpenAI charge, Wise payment; live trace includes **verifier rejects** |
| `adversarial_close` | **prompt injection** inside an email and inside a PDF invoice, a **forged discount** email from a stranger, a near-amount decoy, a tempting-but-wrong P2P link (loan repayment) — all must be blocked |
| `adversarial_close · red-team trace` | the same month replayed with a **scripted compromised verifier that accepts every attack** (`redteam_trace.json`, labelled as such): the Python amount/quote veto alone still blocks all of them |
| `cases/*` | weaknesses we found in competitor reviews: duplicate vs legit repeat payment, partial and grouped payments, transposed-digit decoy and "ignore all checks" email |

## Security & oversight (for the AI-safety reader)

- **Prompt injection is data, not instructions.** Instructions inside `.eml`/PDF text cannot create a match: the
  verifier is told the sources are untrusted, and even an `accept` is overridden by the Python veto when amounts
  don't reconcile, money direction or dates don't fit, quotes aren't verbatim in this link's sources, or the bank line
  names someone else and no cited email comes from the counterparty's own address. Covered by `tests/test_adversarial.py`.
- **Forged discounts are ignored.** An amount change in an email applies only if the sender's address (not the free-text
  display name) belongs to the document's counterparty and the new amount is lower; otherwise it becomes an issue for the human (`tests/test_engine_guards.py`).
- **Anti-over-reliance UI.** Every verdict is shown next to the raw source lines (CSV row, PDF text, email snippet);
  rejects and quarantined rows are listed first, not buried.
- **Isolation.** The verifier sees only the proposed link, the Python amount check and raw snippets — never the
  proposer's chain of reasoning, so it can't be anchored by it.

## Built with Claude Code

- [`CLAUDE.md`](CLAUDE.md) as the contract for every session: no money in the LLM, invariant, evidence, offline mode.
- Parallel subagents: parsers + data generator + tests; exporters + tests; an adversarial dataset; engine hardening;
  a separate **judge agent** and persona critics (quant auditor, prompt-injection red-teamer, over-reliance
  reviewer, reliability engineer, cold-start judge) reviewed code and UX — their findings are fixed in the history.
- LedgerProof ships its own **MCP server** (`close_month`, `explain_transaction`, `list_issues`, `list_drafts`) and a
  **Claude Code skill** ([`.claude/skills/close-month`](.claude/skills/close-month/SKILL.md)): say "close November"
  in Claude Code and it runs the tool and explains discrepancies without recomputing money itself.
- Demo video built with Remotion + remocn components in a parallel Claude Code session; UI/brand in Figma via MCP.

### A live run, verbatim (`python -m ledgerproof run sample_data/december_close --record`, claude-opus-5-5)

```
✘ [verifier] REJECT TX001 ↔ INV-301: The Python amount check failed: the bank shows 1185.00 USD against an
  invoice total of 1200.00 USD. The bank memo does mention a deducted correspondent fee, but no source document…
✔ [verifier] ACCEPT TX017 ↔ INV-304: Both quotes appear verbatim in the sources. The bank row shows an incoming
  500 USD from WISE EUROPE SA on 25.12.2026, 15 days after INV-304 (500.00 USD, billed to Pixel Harbor…
Python resolved 12/17 transactions at 0 tokens; Claude: 1 linked, 1 accepted, 2 rejected; 5 LLM calls, 9912 tokens
```

The same months were recorded live twice with identical outcomes; the recorded traces (with token usage) are in
`sample_data/*/cached_trace.json` and are what offline mode and CI replay.

## Market & business

| | Rillet / Basis | Xero JAX / QuickBooks Intuit Assist | Digits / Pilot | **LedgerProof** |
|---|---|---|---|---|
| Target | US mid-market / CPA firms | SMBs in US/UK/AU/NZ | US startups/SMBs | sole proprietors & micro-studios in markets without open banking |
| Bank data | feeds / ERP | bank feeds | feeds, GL replacement | **files you already have** (CSV/XLSX, PDF, .eml) |
| Where data lives | cloud | cloud | cloud | **local** |
| Proof per line | — | — | partial | **evidence + isolated verifier + Python veto** |

- **Wedge:** Kaspi/Halyk users can't feed Xero/QuickBooks; they live in exported files, PDFs and email.
- **Pricing hypothesis:** 5–10k KZT/month (~$10–20) vs 15–50k KZT/month for an outsourced bookkeeper.
- **Go-to-market:** B2B2C through outsourced accountants — one accountant serves 15–40 sole proprietors.
- From 2026, bookkeeping becomes mandatory for larger simplified-regime businesses in Kazakhstan, and every
  business must keep primary documents ([digitalbusiness.kz](https://digitalbusiness.kz/2025-07-28/ip-na-novoy-uproshchenke-v-2026-godu-pridetsya-vesti-buhuchet-no-est-nyuans/)).

## Honest limitations

- Synthetic datasets (no real personal data); results on real statements will be lower than 100 %.
- No OCR for image-only scans: they are quarantined with a reason instead of guessed.
- One account statement per run; many-to-one agent links are not supported (the engine handles splits).
- Claude Code / Claude Desktop integration is local (MCP over stdio); there is no hosted service by design.

## Repository map

| Path | What |
|---|---|
| `ledgerproof/engine.py` | deterministic matching, adjustments guard, balance invariant |
| `ledgerproof/agent.py` | proposer, isolated verifier, Python veto, offline replay, token accounting |
| `ledgerproof/parsers/` | dirty CSV/XLSX statements, PDF/TXT documents, `.eml`, FX rates |
| `ledgerproof/exporters/` | XLSX with live formulas, accounting CSV, `.eml` drafts, HTML report |
| `ledgerproof/cli.py` | `run`, `eval`, `eval --all` |
| `ledgerproof/mcp_server.py` | MCP tools for Claude Code / Desktop |
| `app.py` | Streamlit UI (EN / RU / KZ) with the agent verification trace |
| `scripts/` | deterministic generators for every dataset |
| `tests/` | parsers, exporters, UI, MCP, competitor cases, adversarial and veto tests |

Third-party: anthropic (MIT), pydantic (MIT), openpyxl (MIT), pypdf (BSD-3), mcp (MIT), streamlit (Apache-2.0),
fpdf2 (LGPL-3, sample generation only), pytest (MIT). Demo video: Remotion + remocn (MIT).
