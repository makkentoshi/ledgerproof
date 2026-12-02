# LedgerProof — demo video (v2, motion-design cut)

`demo/out/ledgerproof-demo.mp4` (112 MB master) and `demo/out/ledgerproof-demo-web.mp4` (44 MB, x264 CRF 22, for upload) · 1920×1080 · 30 fps · 1:55.5 · no voice-over, captions on every beat. The earlier cream cut is kept as `ledgerproof-demo-v1-cream.mp4`.

## Art direction
Built from the three Pinterest references, downloaded with yt-dlp and studied frame by frame:
- **Ground:** a dark green radial glow with grain (gradients.sh via remocn `gsh`), one **lime** accent `#D6F35B`, warm off-white ink. Taken from the "Everything starts with a spark" clip.
- **Type:** Manrope with a directional motion blur on every word, one accent word per line. Taken from the "Designing buildings… Meet Synaps" clip.
- **UI language:** named cursors ("Claude", "Verifier", "team"), Figma-style selection boxes, guides with a measurement pill. Taken from the "Design together" clip.
- **Product surfaces** fly in on a tilted 3D plane with motion blur (from the email-template clip). Every surface is a real LedgerProof output (see `capture_shots.py`).
- **Logo:** an equals sign whose top bar turns into a tick — "it balances, and it's proven". It's in `demo/logo.svg` and on the Figma page "CLAUDE REMOTION" (frame "LedgerProof — logo & palette").

## Shot list
| # | Time | Scene id | What's on screen | remocn / kit | Caption |
|---|------|----------|------------------|--------------|---------|
| 1 | 0:00–0:07 | `open` | Track pill "Everyday track · Claude Code Build Day Astana"; "Every month, freelancers close the books **by hand.**" → "Hours of matching. Missed **duplicates.** Lost receipts." | KineticLine, TrackPill | Every month a freelancer matches a bank statement against invoices and emails — and still loses money on duplicates and missing receipts. |
| 2 | 0:07–0:12.5 | `looks` | "Month-end close starts with *this*." Thumbnail grows into the real cp1251 CSV opened as UTF-8 (mojibake) | **looks-like-this** | The bank export is cp1251. Open it as UTF-8 and half the descriptions are gone. |
| 3 | 0:12.5–0:17.5 | `meet` | "Meet" → the logo mark draws, letters fly in, "A local month-end close agent" | Logo, Streak | LedgerProof — runs on your laptop, reads the folder you already have. |
| 4 | 0:17.5–0:26 | `folder` | Shards of the real files (bank CSV, INV-101, karimov email, 0-byte scan, spam newsletter, AWS invoice) snap into a grid: "One folder. One command." | **shards-to-grid** | A real month: cp1251 bank CSV, 12 invoices, a 0-byte scan, 6 emails — one of them spam. |
| 5 | 0:26–0:32 | `command` | Real terminal output of `python -m ledgerproof run --offline` flies in on a 3D plane | Tilt | One command. Offline here: no API key, replaying a verified Claude trace. |
| 6 | 0:32–0:42 | `engine` | Camera tours the Reconciled sheet: duplicate TX003, split 1 450 000.00 = 900 000.00 + 550 000.00, fx 60.00 USD × 512.04 = 30 722.40, adjusted 400 000 → 350 000 | **screenshot-tour** | Step 1 — Python Decimal does the money: exact, FX, split payments, email discounts, duplicates. |
| 7 | 0:42–0:57 | `agent` | "**Claude** proposes. An isolated verifier disposes." Cursor "Claude" selects the bank line KARIMOVA AIGERIM P2P and the sentence in karimov_payment.eml; its real reasoning appears. Cursor "Verifier" lands; real verdict quote. Then PAYONEER*UPWORK ↔ INV-204 via acme_payment.eml | NamedCursor, SelectBox | Step 2 — Claude links what rules can't, with quotes as evidence. A separate verifier sees only the link and raw snippets. |
| 8 | 0:57–1:03.5 | `notstub` | "What if we delete the email?" → "Delete the email and the link is gone." next to the real refusal log | **shot-answers** | Remove karimov_payment.eml and the replay refuses: no evidence, no link. It is not a stub. |
| 9 | 1:03.5–1:10.5 | `balance` | 2 450 000.00 + (−1 150 488.00) − 1 294 512.00 = **5 000.00**; guides + pill "= quarantined line 10 · -5 000,00"; tag "explained · needs manual review" | KineticLine, Guides | The month should close to 0.00. It's off by 5 000.00 — traced to the broken bank line it quarantined, and flagged instead of hidden. |
| 10 | 1:10.5–1:17 | `formula` | Macro on `=SUM(Reconciled!D2:D16)`, pull back to the Summary sheet | **up-close** | Step 3 — monthly_close.xlsx keeps live formulas: change a line and the difference recalculates. |
| 11 | 1:17–1:23.5 | `beforeafter` | Bank export ↔ Reconciled sheet, "Same month. Reconciled." | **before-after** | Every line ends in exactly one status, with file, line and quote behind it. |
| 12 | 1:23.5–1:30.5 | `outputs` | Grid montage: report.html, Summary, dispute .eml, accounting_import.csv, Evidence Audit Trail, eval, Reconciled, emails, invoice | **grid-montage** | Ready to use: XLSX with an Evidence Audit Trail, a dispute email to the bank, accounting_import.csv, report.html. |
| 13 | 1:30.5–1:40.5 | `proof` | "Scored against **ground truth.**" 15/15 statuses · 10/10 links · 100% precision · 0 crashes; real eval terminal on a 3D plane | Tilt | python -m ledgerproof eval — every check PASS; the same result offline, with no API key. |
| 14 | 1:40.5–1:48.5 | `built` | "Built with Claude Code." with a selection box and cursor "team"; subagents / isolated verifier / eval-first / `/close-month` skill | SelectBox, NamedCursor | Built in one day with Claude Code: subagents, an isolated verifier, eval-first, and a /close-month skill. |
| 15 | 1:48.5–1:55.5 | `end` | Logo, "Close the month. Prove every **line.**", track + `Everyday/ledgerproof/README.md` | Logo | — |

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
- remocn (MIT), copied via shadcn: looks-like-this, shards-to-grid, screenshot-tour, shot-answers, up-close, before-after, grid-montage, plus helpers gsh, glide, frame-rate, timeline. Also installed but not used in v2: serif-rise, focus-pull, soft-blur-in, selection-snap, first-light, sheen-slide-in.
- Remotion 4.0.548 — Remotion License (free for individuals and companies of up to 3 people).
- Fonts: Manrope, JetBrains Mono (SIL OFL 1.1) via @remotion/google-fonts.
- yt-dlp (Unlicense) and imageio-ffmpeg, used only locally to study the reference clips. No reference footage is in the video.
- No Anthropic/Claude logos or brand assets. "Claude" appears only as text and as a cursor label.
