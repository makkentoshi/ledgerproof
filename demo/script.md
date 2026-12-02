# LedgerProof — demo video (v3, English, motion-design cut)

`demo/out/ledgerproof-demo.mp4` (master) and `demo/out/ledgerproof-demo-web.mp4` (x264 CRF 22, for upload) · 1920×1080 · 30 fps · 1:55.0 · no voice-over, captions on every beat. The earlier cream cut is kept as `ledgerproof-demo-v1-cream.mp4`.

## Art direction
Built from the three Pinterest references, downloaded with yt-dlp and studied frame by frame:
- **Ground:** a dark green radial glow with grain (gradients.sh via remocn `gsh`), one **lime** accent `#D6F35B`, warm off-white ink. Taken from the "Everything starts with a spark" clip.
- **Type:** Manrope with a directional motion blur on every word, one accent word per line. Taken from the "Designing buildings… Meet Synaps" clip.
- **UI language:** named cursors ("Claude", "Verifier", "team"), Figma-style selection boxes, guides with a measurement pill. Taken from the "Design together" clip.
- **Product surfaces** fly in on a tilted 3D plane with motion blur (from the email-template clip). Every surface is a real LedgerProof output (see `capture_shots.py`).
- **Logo:** an equals sign whose top bar turns into a tick — "it balances, and it's proven". It's in `demo/logo.svg` and on the Figma page "CLAUDE REMOTION" (frame "LedgerProof — logo & palette").

## Shot list (v3 — English, judge-driven order)
| # | Time | Scene id | On screen | Caption |
|---|------|----------|-----------|---------|
| 1 | 0:00–0:06 | `open` | Track pill "Everyday track · Claude Code Build Day Astana"; "Every month, freelancers close the books **by hand.**" → "Hours of matching. Missed **duplicates.** Lost receipts." | Every month a freelancer matches a bank statement against invoices and emails — and still loses money on duplicates and missing receipts. |
| 2 | 0:06–0:11 | `looks` | remocn looks-like-this: "Month-end close starts with *this*." → the real cp1251 CSV opened as UTF-8 | The bank export is cp1251. Open it as UTF-8 and half the descriptions are gone. |
| 3 | 0:11–0:15.5 | `meet` | "Meet" → logo draws, letters fly in | LedgerProof — runs on your laptop, reads the folder you already have. |
| 4 | 0:15.5–0:22 | `folder` | remocn shards-to-grid with the real files: "One folder. One command." | A real month: cp1251 bank CSV, 12 invoices, a 0-byte scan, 6 emails — one of them spam. |
| 5 | 0:22–0:31 | `zerotoken` | **Wow #1** "The LLM never does **math.**" 67% of 60 transactions closed at 0 tokens; per month Nov 11/15 · 7,649 tokens, Dec 12/17 · 9,912, adversarial 5/12 · 9,937; real terminal | Wow #1 — the LLM never touches money. Python resolves most lines at zero tokens; real per-month token counts. |
| 6 | 0:31–0:37 | `quarantine` | Real UI (ui_balance): "No smooth green check. **Quarantine.**" Δ 5 000.00 = quarantined line 10 | The month is off by 5 000.00. LedgerProof traces it to a broken bank row and puts it in front of a human. |
| 7 | 0:37–0:44.5 | `engine` | remocn screenshot-tour of the Reconciled sheet: duplicate, split, fx, adjusted | Step 1 — Python Decimal does the money: exact, FX, split payments, email discounts, duplicates. |
| 8 | 0:44.5–0:52.5 | `accept` | **Wow #2** raw bank line + INV-202 + karimov email; cursor "Claude" selects "paid from my wife's card", its reasoning; cursor "Verifier" → ACCEPT with verifier quote | Wow #2 — Claude links what rules can't, with raw quotes. The verifier never sees Claude's reasoning, only the link and the sources. |
| 9 | 0:52.5–1:02.5 | `reject` | "And it says **no.**" TX005 −430 000 vs INV-905 480 000 + forged Payments Desk email → live REJECT quote; injection email "→ never even proposed" | A live REJECT: a forged discount email from an unrelated noreply address can't move money. A prompt injection in another email was never proposed. |
| 10 | 1:02.5–1:07.5 | `redteam` | SIMULATION label; red-team terminal: Python veto rejects all 4 | Scripted red-team trace: a compromised verifier accepts every attack — the Python amount and quote veto still rejects all 4. |
| 11 | 1:07.5–1:12.5 | `apptrace` | remocn screenshot-tour of the real UI "Agent Verification Trace" | The same trace in the app: raw sources first, so you check the evidence — not just the verdict. |
| 12 | 1:12.5–1:18 | `formula` | remocn up-close on `=SUM(Reconciled!D2:D16)` | Step 3 — monthly_close.xlsx keeps live formulas: change a line and the difference recalculates. |
| 13 | 1:18–1:24 | `outputs` | remocn grid-montage: UI files panel, Summary, dispute .eml, CSV, Evidence Audit Trail, report, December run | Real artifacts: XLSX with live formulas and an Evidence Audit Trail, an unsent dispute .eml to the bank, accounting_import.csv, report.html. |
| 14 | 1:24–1:29 | `mcp` | .mcp.json + tools close_month / explain_transaction / list_issues / list_drafts + /close-month skill | close_month, explain_transaction, list_issues, list_drafts — callable from Claude Code, plus a /close-month skill. |
| 15 | 1:29–1:37.5 | `evalall` | **Wow #3** eval --all table, 7 rows PASS; "6 datasets · 60 transactions · 3 verifier rejects · attacks blocked 5/5 · OVERALL: PASS" | Every dataset passes, including a December holdout and an adversarial month. The holdout scored 15/17 before the engine fixes. |
| 16 | 1:37.5–1:44.5 | `business` | Who pays: Kaspi/Halyk without open banking · $10–20 vs $30–100 · outsourced accountants | Built for freelancers and micro-businesses whose banks don't plug into Western accounting software. |
| 17 | 1:44.5–1:50 | `built` | "Built with Claude Code." subagents / isolated verifier / eval-first / /close-month | Built in one day with Claude Code: subagents, an isolated verifier, eval-first, and a /close-month skill. |
| 18 | 1:50–1:55 | `end` | Logo, "Close the month. Prove every **line.**" | — |

## Real data sources
All numbers come from `out/demo_video` (offline run with `sample_data/november_close/cached_trace.json`) and `python -m ledgerproof eval`, re-captured by `demo/capture_shots.py` → `video/public/shots/*.png`, `run.txt`, `eval.txt`. The refusal shot comes from a copy of `november_close` without `karimov_payment.eml`, made in a scratch folder. `sample_data` was not touched.

## Re-render after UI changes
```powershell
.venv\Scripts\python.exe demo\capture_shots.py <path-to-refusal-log>
```
```powershell
cd demo\video; npx remotion render LedgerProofDemo ..\out\ledgerproof-demo.mp4 --gl=angle
```
`--gl=angle` is required: the green ground is WebGL. Scene lengths are in `src/Root.tsx`, copy and figures in `src/data.ts` / `src/scenes2.tsx`.

## Third-party components and licences
- remocn (MIT), copied via shadcn: looks-like-this, shards-to-grid, screenshot-tour, up-close, grid-montage (v3), plus shot-answers and before-after (used in v2), plus helpers gsh, glide, frame-rate, timeline. Also installed but not used in v2: serif-rise, focus-pull, soft-blur-in, selection-snap, first-light, sheen-slide-in.
- Remotion 4.0.548 — Remotion License (free for individuals and companies of up to 3 people).
- Fonts: Manrope, JetBrains Mono (SIL OFL 1.1) via @remotion/google-fonts.
- yt-dlp (Unlicense) and imageio-ffmpeg, used only locally to study the reference clips. No reference footage is in the video.
- No Anthropic/Claude logos or brand assets. "Claude" appears only as text and as a cursor label.
