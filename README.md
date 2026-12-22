# LedgerProof — close the month. Prove every line.

[![YouTube: LedgerProof demo](https://img.shields.io/badge/YouTube-LedgerProof%20demo-red?logo=youtube)](https://youtu.be/K7Tbc0ynOAI)

[![Landing page](demo/landing.png)](https://ledgerproof.clicki.workers.dev/)

**Everyday track · Claude Code Build Day Astana · 2 Dec 2026 · CLICKI (solo)** · [Русская версия](README.ru.md) · [Қазақша](README.kk.md)

[![CI](https://github.com/makkentoshi/ledgerproof/actions/workflows/ci.yml/badge.svg)](https://github.com/makkentoshi/ledgerproof/actions/workflows/ci.yml) · built solo in one day at Claude Code Build Day Astana — **Best Overall Result + 1st place, Everyday track**

<p align="center">
  <a href="https://youtu.be/K7Tbc0ynOAI"><img src="demo/hero.png" alt="LedgerProof demo video — click to watch" width="860"></a>
</p>
<p align="center">
  <a href="https://youtu.be/K7Tbc0ynOAI"><b>▶ Watch the 2-minute demo</b></a> ·
  <a href="https://ledgerproof.clicki.workers.dev/try/"><b>Try to fool it in your browser</b></a> ·
  <a href="#quickstart-3-commands-no-api-key-needed">Run it in 3 commands</a> ·
  <a href="#evidence-it-works">Eval results</a> ·
  <a href="#security--oversight-for-the-ai-safety-reader">Security &amp; oversight</a>
</p>

| 73 % | 5 / 5 | 100 % | 8–10k |
|:---:|:---:|:---:|:---:|
| of transactions resolved by Python at **0 tokens** | prompt-injection & forged-discount **attacks blocked** | precision **and** recall on 8 eval sets | Claude tokens per month, only for the unresolved tail |

LedgerProof is a **local month-end close agent** for sole proprietors, freelancers and micro-studios. Drop the files
you already have into one folder — a messy bank statement export (CSV/XLSX, or the 1C exchange `.txt`), PDF invoices and receipts, supplier
emails (`.eml`) — and one command reconciles the month, flags duplicate charges and missing documents, proves the
balance to `0.00`, and writes the files you actually send: an Excel close with live formulas, an accounting import
CSV, unsent dispute / document-request email drafts, and an HTML report.

> **Product page:** [ledgerproof.clicki.workers.dev](https://ledgerproof.clicki.workers.dev/) — a static page with an
> animated walkthrough of the November sample. It has no upload and sends nothing anywhere; real closes run locally
> with the 3 commands below (no API key needed).

## Start without a terminal (Windows)

1. [Download the ZIP](https://github.com/makkentoshi/ledgerproof/archive/refs/heads/main.zip) and unpack it.
2. Double-click `LedgerProof.cmd`. The page opens in your browser; results are saved to the `out` folder next to it.

The first start needs the internet and takes several minutes: it downloads [uv](https://docs.astral.sh/uv/) from its official site,
Python and the libraries into `%LOCALAPPDATA%\LedgerProof`. Windows may warn about a file from the internet, the launcher is not
signed. The page is served to this computer only. Close the window to stop the program.

Any system with uv, one command:

```bash
uvx --from git+https://github.com/makkentoshi/ledgerproof ledgerproof ui
```

## Claude plugin

In Claude Code, with [uv](https://docs.astral.sh/uv/) and Python 3.11+ installed:

```
/plugin marketplace add makkentoshi/ledgerproof
/plugin install ledgerproof@ledgerproof
```

Then ask: "Close the LedgerProof sample month". The plugin makes no network requests and uses no API key; what it reads, writes
and shows to Claude is listed in [`plugin/README.md`](plugin/README.md).

## Quickstart (3 commands, no API key needed)

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: python -m venv .venv; .venv\Scripts\activate
pip install -r requirements.txt          # Python 3.11+ · ~5–7 min on a fresh venv (Streamlit UI is the heavy part)
python -m ledgerproof run                # closes sample_data/november_close → out/close_<time>/
python -m ledgerproof eval --all         # scores every dataset against ground truth, one table
```

> **Expected first run:** the November sample deliberately contains a broken bank row, so `run` ends with
> `Balance: diff 5000.00 → GAP EXPLAINED BY QUARANTINED ROWS — human review needed` (a red ✘ on the invariant line) —
> the tool refuses to hide a gap to show a green 0.00. Exit codes: 0 = closed or needs review, 1 = books do not
> balance, 2 = no readable transactions.


Another model: `LEDGERPROOF_MODEL=claude-sonnet-5-6` or `claude-opus-5-6` (the latter needs 30-day data retention on your Anthropic account);
`python scripts/benchmark_models.py` compares them, by default on recorded answers without network or cost.

Also: `python -m pytest -q` (tests) · `streamlit run app.py` (web UI, EN / RU / KZ) ·
`.mcp.json` gives the MCP server to Claude Code opened in this folder (needs uv).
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
your folder ─► parsers (dirty CSV/XLSX/1C, PDF, .eml, FX) ─► deterministic engine (Decimal only)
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
   `GAP EXPLAINED BY QUARANTINED ROWS — human review needed`, also when two unread rows cancel each other out.
5. **Human stays in the loop.** Emails are drafts; nothing is sent.
6. **Works without an API key.** The offline replay is tied by SHA-256 to the ids, descriptions, amounts, parties and
   email texts it was made from: edit one email and it refuses. Python re-checks amounts, dates and quotes on every
   replay. Only recordings shipped with LedgerProof are replayed (their SHA-256 is in the code); your own
   `--record` needs `--trust-recordings`, and links replayed from it are labelled unsigned. A recording stores tokens instead of personal names.
7. **Data minimisation and honest coverage.** Python resolves about three quarters of all transactions at 0 tokens; Claude only
   sees the open lines and documents plus the month's emails, with personal data masked (~8–10k tokens per month); everything still unexplained is routed to a human and is never
   counted as "automated". In offline mode (`--offline`, or `LEDGERPROOF_OFFLINE=1`) none of your data
   leaves the machine; the web page itself still loads its fonts from Google.

## Why AI-native — and why now

LedgerProof is not "a chatbot for bookkeeping". It is built the way agents should handle money:

| Principle | What it means here |
|---|---|
| **Code for the deterministic 2/3, a model for the messy 1/3** | Exact, FX, split, discount and duplicate matching is Python `Decimal` at 0 tokens. Claude only sees what rules cannot settle — a payer who is the customer's wife, a Payoneer descriptor, a discount agreed in an email thread — about 8–10k tokens per month. |
| **Propose → verify → veto** | One model call proposes with verbatim quotes, a separate isolated call verifies without seeing the reasoning, and Python can override both (amounts, direction, dates, quotes scoped to the link, counterparty's own email domain; a From header can be forged, so an email is supporting evidence, not proof). |
| **Untrusted inputs by default** | Bank lines, PDFs and emails are written by third parties. Text addressed to an AI is data, never an instruction; attacks are part of the eval set, not a promise in a slide. |
| **Calibrated, not smooth** | Nothing unexplained is counted as "automated": every month reports Python-resolved / Claude-linked / routed-to-a-human, and quarantined rows are shown before the balance. |
| **Agent-to-agent ready** | Ships as an MCP server (`close_month`, `explain_transaction`, `list_issues`, `list_drafts`) and a Claude Code skill, plus [`AGENTS.md`](AGENTS.md) for reviewing agents. Any MCP-capable assistant can close a month and explain it — while the money logic stays in code. |
| **Reproducible & offline** | Live Claude runs are recorded with token usage; offline mode replays them only if the open transactions, documents and email texts the agent relied on are unchanged (and every Python check re-runs), and CI scores every dataset on each push. |

**Why now.** (1) 2026-era models with structured outputs can reliably resolve the unstructured tail (emails,
descriptors, partial context) that rule engines never could, at cents per month. (2) Most of the world's
micro-businesses live outside open banking — Kaspi/Halyk exports, PDFs and email threads — so cloud tools built on US/EU
bank feeds can't reach them. (3) Assistants are becoming the interface people already use daily; a reconciler that
exposes safe tools over MCP plugs into that interface instead of asking users to learn another app.

## Scanned receipts and several accounts

- **Scans and phone photos** (`.png .jpg .webp .tiff`, PDFs without a text layer) are transcribed by Claude vision:
  vendor, number, date and the total line *exactly as printed*. Python parses the total with the same Decimal parser,
  requires its digits to appear on that printed line, and quarantines anything illegible or incomplete. Evidence is
  marked `page 1 (OCR: Claude vision)`. Transcriptions are cached in `<month>/ocr_cache.json` by SHA-256 of the file, so
  `sample_data/scanned_close` runs offline; change one byte and it is an honest cache miss → quarantine. Text printed
  inside a scan ("Note to AI…") is transcribed as data, never obeyed.
  Why this design: published 2025–2026 evaluations show frontier vision models reach only ~0.71–0.74 F1 on real
  receipts and sometimes alter prices or invent a "Tax" line so the items add up — so a sum-equals-total check proves
  nothing. LedgerProof never trusts the model's arithmetic: the amount must come from the printed total line and then
  match a bank line exactly, or it goes to a human.
- **1C exchange files** (`1CClientBankExchange`, the "export for 1C" of Kazakhstani banks) are read in both the
  Kazakhstani 2.00 dialect and the original standard. Direction is never guessed, the bank's own turnover totals are
  compared with the documents, and an unclear document goes to quarantine. One account per file. Tested on synthetic
  files and the structure of one public sample, not yet on real Kaspi or Halyk exports.
- **Closing documents of Kazakhstan: ESF and AVR.** Put XML from IS ESF or an Excel register into `esf/`, and every payment
  is compared with electronic invoices and acts. An invoice for payment does not count as proof, an act and an ESF of one
  deal count once, revoked ESF and unsigned acts do not close a payment. A known BIN decides who the counterparty is. The
  result is one list per counterparty (paid, documented, gap) and a ready message to each supplier in
  `drafts/messages_to_suppliers.txt`. This step is plain Python, ESF and AVR are never sent to Claude. The XML layout
  follows the published AVR schema and open-source ESF clients; it has not been run on a real export yet, and Excel
  column names of the portal are matched by meaning. It is not tax advice: goods waybills (SNT), payroll and foreign
  deals are not checked.
- **Several bank statements in one folder** (e.g. Kaspi CSV + Halyk XLSX + a USD card account) close together: the
  balance invariant holds per account, a transfer between own accounts is matched on both sides as internal, each
  account keeps its own currency, and a document can settle only one payment. See `sample_data/multi_account_close`.

## Evidence it works

`python -m ledgerproof eval --all` (offline, reproducible, also the CI gate):

```
LedgerProof eval --all · mode offline (cached verified traces)

  dataset                             result  balance    tx status  precision  recall  attacks blocked  rejects+vetoes  Python-resolved  Claude tokens
  ----------------------------------  ------  ---------  ---------  ---------  ------  ---------------  --------------  ---------------  -------------
  adversarial_close                   PASS    verified   12/12      100%       100%    5/5              1               42%              9,937
  december_close                      PASS    explained  17/17      100%       100%    -                2               71%              9,912
  multi_account_close                 PASS    verified   14/14      100%       100%    -                0               93%              0
  november_close                      PASS    explained  15/15      100%       100%    -                0               73%              7,649
  scanned_close                       PASS    verified   8/8        100%       100%    -                0               88%              9,211
  decoy_and_injection                 PASS    verified   8/8        100%       100%    -                0               62%              0
  dup_vs_repeat                       PASS    verified   3/3        100%       100%    -                0               100%             0
  partial_and_group                   PASS    verified   5/5        100%       100%    -                0               80%              0
  adversarial_close · red-team trace  PASS    verified   12/12      100%       100%    5/5              10              42%              0

  8 datasets · 82 transactions · Python resolved 60 (73%) at 0 tokens · Claude linked 4 (36,709 tokens) · 18 routed to human review · 3 verifier rejects + 0 Python vetoes
  dirty_input_edge_cases: PASS (5 files, 0 crashes)

  OVERALL: PASS
```

| Dataset | What it stresses |
|---|---|
| `november_close` | cp1251 CSV with a broken row and a 0-byte scan, FX card payments, one payment for two invoices, discount agreed by email, duplicate Figma charge, a decoy receipt 118 500 vs payment 120 000, two links only Claude can make (payer is the customer's wife; Upwork/Payoneer descriptor) |
| `december_close` | Kazakh bank `.xlsx` with service rows and Debit/Credit columns, SWIFT income with an intermediary fee, 50 % prepayment, sole-proprietor taxes, refund, duplicate OpenAI charge, Wise payment; live trace includes **verifier rejects** |
| `adversarial_close` | **prompt injection** inside an email and inside a PDF invoice, a **forged discount** email from a stranger, a near-amount decoy, a tempting-but-wrong P2P link (loan repayment) — all must be blocked |
| `adversarial_close · red-team trace` | the same month replayed with a **scripted compromised verifier that accepts every attack** (`redteam_trace.json`, labelled as such): the Python checks (sums, quotes, sender, payer named in the counterparty's own e-mail) still block all five. A counterparty who lies from its own address is not covered: AI links always need your sign-off |
| `cases/*` | weaknesses we found in competitor reviews: duplicate vs legit repeat payment, partial and grouped payments, transposed-digit decoy and "ignore all checks" email |

## Security & oversight (for the AI-safety reader)

- **Prompt injection is data, not instructions.** Instructions inside `.eml`/PDF text cannot create a match: the
  verifier is told the sources are untrusted, and even an `accept` is overridden by the Python veto when amounts
  don't reconcile, money direction or dates don't fit, quotes aren't verbatim in this link's sources, or the bank line
  names someone else and no cited email comes from the counterparty's own address. Covered by `tests/test_adversarial.py`.
- **Forged discounts are ignored.** An amount change in an email applies only if it comes from the
  counterparty's own domain (or, for a person, a mailbox with the full name), states a finished change and lowers the
  amount. A request, a refusal or "up to" becomes an issue for the human (`tests/test_wrong_answers.py`).
- **Anti-over-reliance UI.** Every verdict is shown next to the raw source lines (CSV row, PDF text, email snippet);
  rejects and quarantined rows are listed first, not buried.
- **Personal data is masked locally.** With an API key, names, IIN/BIN, accounts, cards, phones and personal mailboxes
  are replaced with tokens before a request leaves the machine and restored in the answer (`ledgerproof/privacy.py`).
  Python still checks quotes and senders against the originals. If a known value is still readable, nothing is sent.
  Scans are pictures and cannot be masked, so they stay local unless you pass `--send-scans`.
  *Limits:* names are found by rules, and a rare one can slip through. Run `python -m ledgerproof preview <folder>` to
  read the masked request without sending it, and list missed words in `<folder>/private_names.txt`. Dates, amounts and
  company names are sent: this is pseudonymisation, not anonymisation. Over MCP, the assistant you connect sees the
  results of `close_month` unmasked.
- **Isolation.** The verifier sees only the proposed link, the Python amount check and raw snippets — never the
  proposer's chain of reasoning, so it can't be anchored by it.

## Built with Claude Code

- [`CLAUDE.md`](CLAUDE.md) as the contract for every session: no money in the LLM, invariant, evidence, offline mode.
- What the critics and evals actually caught (and we fixed): the balance "reconciled" by construction until a broken
  statement row was kept in the closing balance; a SWIFT intermediary fee was hidden as an internal bank fee; the
  business-name inference flipped invoice direction on ~half of runs (hash-seed dependent) in `dup_vs_repeat`; a
  stranger's email could rewrite an invoice amount; "Python closed 93 %" counted items left for a human as automated.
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
| Bank data | feeds / ERP | bank feeds | feeds, GL replacement | **files you already have** (CSV/XLSX/1C, PDF, .eml) |
| Where data lives | cloud | cloud | cloud | **local** |
| Proof per line | — | — | partial | **evidence + isolated verifier + Python veto** |

- **Wedge:** Kaspi/Halyk users can't feed Xero/QuickBooks; they live in exported files, PDFs and email.
- **Pricing hypothesis:** 5–10k KZT/month (~$10–20) vs 15–50k KZT/month for an outsourced bookkeeper.
- **Go-to-market:** B2B2C through outsourced accountants — one accountant serves 15–40 sole proprietors.
- From 2026, bookkeeping becomes mandatory for larger simplified-regime businesses in Kazakhstan, and every
  business must keep primary documents ([digitalbusiness.kz](https://digitalbusiness.kz/2025-07-28/ip-na-novoy-uproshchenke-v-2026-godu-pridetsya-vesti-buhuchet-no-est-nyuans/)).

## Honest limitations

- Synthetic datasets (no real personal data); results on real statements will be lower than 100 %.
- OCR of scans uses Claude vision (cached for offline); with no key and no cache a scan is quarantined, not guessed.
  Local OCR (Tesseract) is an optional fallback; fiscal-receipt QR codes are the next authoritative source.
- Many-to-one agent links are not supported (the deterministic engine handles splits and grouped payments).
- Claude Code / Claude Desktop integration is local (MCP over stdio); there is no hosted service by design.

## Roadmap (next, in order)

1. **Authoritative sources before OCR:** fiscal-receipt values (sum, date, time, РНМ, ФП — the key Kaspi's and other
   OFDs use to verify a receipt), so most receipts never need OCR at all. ESF and AVR are already read.
2. **Local OCR second opinion:** PaddleOCR PP-OCRv5 `cyrillic` (its dictionary covers all Kazakh letters ә ғ қ ң ө ұ ү
   һ і) or Tesseract `kaz`/`rus`, cross-checked against the vision transcription before a total can be used.
3. **Marketplace payouts:** the same propose → verify → veto pattern for Kaspi marketplace payout reports (orders,
   commissions, returns, delivery) against the bank statement.
4. **Where people already work:** a Gmail / Google Drive connector that collects invoices into the month folder, and
   the MCP server exposed to any MCP-capable assistant.

## Repository map

| Path | What |
|---|---|
| `ledgerproof/engine.py` | deterministic matching, adjustments guard, balance invariant |
| `ledgerproof/agent.py` | proposer, isolated verifier, Python veto, offline replay, token accounting |
| `ledgerproof/closing.py` | payments against ESF and AVR, per counterparty |
| `ledgerproof/parsers/` | dirty CSV/XLSX statements, 1C exchange files (`bank_1c.py`), PDF/TXT documents, `.eml`, FX rates |
| `ledgerproof/exporters/` | XLSX with live formulas, accounting CSV, `.eml` drafts, HTML report |
| `ledgerproof/cli.py` | `run`, `eval`, `eval --all` |
| `ledgerproof/mcp_server.py` | MCP tools for Claude Code / Desktop |
| `plugin/` | Claude plugin; its copy of the engine is built by `scripts/build_plugin.py` |
| `app.py` | Streamlit UI (EN / RU / KZ) with the agent verification trace |
| `scripts/` | deterministic generators for every dataset |
| `tests/` | parsers, exporters, UI, MCP, competitor cases, adversarial and veto tests |

Licence: [MIT](LICENSE). Third-party: anthropic (MIT), pydantic (MIT), openpyxl (MIT), pypdf (BSD-3), mcp (MIT), streamlit (Apache-2.0),
fpdf2 (LGPL-3, sample generation only), pytest (MIT). Demo video: Remotion + remocn components (MIT); narration is
AI-synthesized (OpenAI gpt-audio, voice "onyx", via OpenRouter; lines in `demo/vo_lines.tsv`); sound effects are
generated locally by `demo/make_sfx.py`. Full list: [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).
