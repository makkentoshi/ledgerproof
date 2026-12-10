# Third-party notices

The team's own code in this repository is under the [MIT License](LICENSE). It depends on or includes:

| Component | Where | Licence |
|---|---|---|
| anthropic, pydantic, openpyxl, mcp, pytest | LedgerProof `requirements.txt` | MIT |
| pypdf | LedgerProof | BSD-3-Clause |
| streamlit | both projects | Apache-2.0 |
| fpdf2 (sample generation only) | LedgerProof `scripts/` | LGPL-3.0 |
| Remotion | `demo/video/` (demo videos only) | Remotion License (free for individuals and small teams) |
| remocn components (copied via shadcn registry) | `demo/video/src/components/remocn`, `demo/video/src/lib/remocn` | MIT |
| Demo narration | `demo/ledgerproof-demo.mp4` (script lines in `demo/vo_lines.tsv`) | AI-synthesized voice: OpenAI gpt-audio ("onyx") via OpenRouter; sound effects generated locally by `demo/make_sfx.py` |
| Google Fonts (Inter, Manrope, Instrument Serif, JetBrains Mono, …) | demo videos, landing pages | SIL Open Font License 1.1 |

Bank and merchant names and logo marks shown in the UI, landing page and sample data (e.g. Kaspi, Halyk, Freedom,
Payoneer, Upwork, Figma, AWS) are trademarks of their respective owners, used only to identify where a statement or
payment comes from; no affiliation or endorsement is implied. All sample statements, invoices, emails and photos
are synthetic or generated for this project and contain no real personal data.
