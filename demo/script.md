# LedgerProof — demo video script (≤ 2:00, 1920×1080, 30 fps)

Status: **skeleton cut**. The scenes, timings, camera moves and captions are fixed. Product screens are
**slots** (`video/src/shots.ts`) that show a dashed placeholder until a real screenshot is dropped in,
because the UI is still changing. Figures come from a real offline run with the recorded Claude trace
(`out/demo_video`, `python -m ledgerproof eval`, refreshed 15:45) and live in `video/src/data.ts`.

No voice-over. Captions are on screen for every beat.

| # | Time | Scene (`Root.tsx` id) | On screen | Camera | Caption | Screen slot |
|---|------|------|-----------|--------|---------|-------------|
| 1 | 0:00–0:12 | `hook` | Pill "Everyday track · Claude Code Build Day Astana"; remocn **SerifRise** "Closing the month / *by hand.*"; then "Every month, a freelancer matches three sources *line by line.*" + 3 cards (bank CSV, invoices, supplier emails) | static | "LedgerProof — a local month-end close agent for freelancers and sole proprietors." → "Hours of matching every month — and duplicate charges and missing receipts still slip through." | — |
| 2 | 0:12–0:30 | `mess` | Real file names of `sample_data/november_close` appear one by one: cp1251 CSV, struck-through bad row `2026-13-45`, 12 PDFs, `corrupted_scan.pdf 0 bytes`, 5 .eml (newsletter dimmed). Folder slides left, terminal types `python -m ledgerproof run …` and prints the real log lines | folder slides from centre to left | "A real month: a cp1251 bank export, 12 PDFs, a 0-byte scan, 6 emails — one is spam. One command." | `terminalRun` (faux terminal with real log text until set) |
| 3 | 0:30–0:48 | `engine` | "Python does the arithmetic. *Every tenge.*" + match cards: TX001↔INV-201 exact; TX005 AWS EMEA ↔ EUINKZ26-1187 fx 60.00 USD × 512.04 = 30 722.40; TX004 = INV-101 + INV-102, 1 450 000.00 = 900 000.00 + 550 000.00; TX006↔INV-104 adjusted 400 000 → 350 000 (quote from `serikov_discount.eml`); TX003 duplicate of TX002. Right: report.html scrolling | slow push 1.0 → 1.05 | "Exact, FX with the bank's rate, split payments, a discount found in an email — and a duplicate charge flagged." | `reportTop` |
| 4 | 0:48–1:02 | `agent` | Two columns: "Claude · proposer" (real trace: KARIMOVA AIGERIM P2P ↔ INV-202 via `karimov_payment.eml`; PAYONEER*UPWORK 500.00 USD ↔ INV-204 Acme Labs) and "Verifier · isolated" with accept + verbatim reasons (trace: 2 accepted, 0 rejected); then card "not a stub": delete `emails/karimov_payment.eml` → replay refuses (real log line) | push toward verifier 1.0 → 1.1 | "What the engine can't match, Claude links with evidence. A separate verifier sees only the link and raw snippets — and can say no." | data: `src/agent-trace.json` (fill from `cached_trace.json`), `agentTrace` |
| 5 | 1:02–1:09 | `invariant` | 2 450 000.00 + (−1 150 488.00) − 1 294 512.00 = **5 000.00**, "= quarantined line 10 · 2026-13-45;СБОЙ ЭКСПОРТА БАНКА;-5 000,00", tag "explained by quarantine · needs manual review" | breathe 0.97 → 1.03 | "The month must close to 0.00. It's off by 5 000.00 — LedgerProof traces it to the broken bank line it quarantined and flags it for review instead of hiding it." | — |
| 6a | 1:07–1:14 | `outputs` | "A spreadsheet that stays alive" | push into formula cell 1.0 → 1.35 | "monthly_close.xlsx — live =SUM / =COUNTIF formulas, so the accountant can change a line and watch the difference." | `xlsxSummary` |
| 6b | 1:14–1:22 | `outputs` | "Every number has a source" | pan left → right at 1.25 | "Evidence Audit Trail: file, line or page, and the quoted text behind every match." | `xlsxAudit` |
| 6c | 1:22–1:29 | `outputs` | "The email you'd write anyway" | push down 1.05 → 1.2 | "A ready dispute to the bank for the duplicate Figma charge — plus document requests and a summary for the accountant." | `emlDispute` |
| 6d | 1:29–1:36 | `outputs` | "Straight into the books" | drift 1.0 → 1.12 | "accounting_import.csv for the accounting system, and report.html to review it all in a browser." | `csvImport` |
| 7 | 1:36–1:49 | `proof` | Eval table (real rows), terminal slot, card "OFFLINE / CACHED TRACE — No API key? Same close, same proof." + KM-3391 trap | drift 1.0 → 1.03 | "15/15 statuses, 10/10 links, every check PASS against ground truth — and it works offline, with no API key, by replaying a verified Claude trace." | `evalRun` |
| 8 | 1:49–1:56 | `built` | "Built with *Claude Code.*" — Subagents / Isolated verifier / Eval-first | drift 1.0 → 1.04 | "Built in one day with Claude Code: subagents, an isolated verifier, eval-first." | `claudeCode` |
| 9 | 1:56–1:59 | `end` | SerifRise "Close the month. / *Prove every line.*" + LedgerProof · Everyday track · `Everyday/ledgerproof/README.md` | — | (end card text) | — |

Transitions: remocn `focusPull` (30 frames) between every scene. Total 3 593 frames = 1:59.8.

## To finish once the UI is frozen
0. Figures and agent trace are already current (15:45). Only screens remain.
1. `powershell -File demo\capture.ps1` (re-runs offline + eval, re-shoots report.html).
2. Paste the real numbers from `public/shots/run.txt` / `eval.txt` into `src/data.ts` (`RUN_LINES`, `EVAL_ROWS`).
3. Fill `src/agent-trace.json` from `sample_data/november_close/cached_trace.json` (steps: tx, bank, doc, docLabel, reasoning, verdict, reason). Use a real rejection if the trace has one.
4. Screenshot XLSX / .eml / CSV / Claude Code at 1420×700 into `public/shots/`, set keys in `src/shots.ts`.
5. `cd demo\video; npx remotion render LedgerProofDemo ..\out\ledgerproof-demo.mp4`
6. Hero still: `npx remotion still scene-engine ..\hero.png --frame=420`

## Third-party components and licences
- Remotion 4.0.548 (`remotion`, `@remotion/cli`, `@remotion/transitions`, `@remotion/google-fonts`) — Remotion License (free for individuals and teams of ≤ 3; check team size).
- remocn components copied via shadcn: `serif-rise`, `focus-pull`, `soft-blur-in` + helpers `glide`, `frame-rate`, `timeline` — MIT.
- Fonts via Google Fonts: Instrument Serif, Inter, JetBrains Mono, Bricolage Grotesque (inside SerifRise) — SIL Open Font License 1.1.
- React 18.3.1 — MIT.
- No Anthropic/Claude logos or brand assets are used; "Claude Code" appears only as text naming the tool.
