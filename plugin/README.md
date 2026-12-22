# LedgerProof for Claude

Closes a month for a freelancer, a small business or their accountant. Give it a folder with a bank statement, invoices,
receipts and supplier emails. It matches payments with documents, finds duplicate charges and payments nobody has a
document for, checks that the balance adds up to the cent, and shows the file and line behind every conclusion.

All sums are calculated by ordinary code, not by the AI. Claude explains the result.

## Try it

After installing, ask Claude: **"Close the LedgerProof sample month"**. The sample is made up and needs no files of yours.

Then use your own folder:

- **"Close the month in D:\Books\November"**
- **"Which payments have no document, and who should I ask?"**
- **"Why is payment TX011 matched to that invoice?"**

| In the folder | What it is |
|---|---|
| `*.csv`, `*.xlsx` or 1C exchange `*.txt` | bank statement, required |
| `invoices/` | invoices and receipts, PDF with text or TXT |
| `emails/` | supplier emails saved as `.eml` |
| `fx_rates.csv` | exchange rates, if there are payments in other currencies |
| `esf/` | Kazakhstan e-invoices (ESF) and acts (AVR), XML or an Excel register |

## Requirements

[uv](https://docs.astral.sh/uv/getting-started/installation/) and Python 3.11 or newer. On the first start uv downloads the
libraries listed in `uv.lock` (with checksums) from PyPI. Nothing else is downloaded.

The first start can take half a minute or more. If Claude Code reports that the server did not connect, type `/mcp` and choose
reconnect: the libraries are already there the second time.

## What it runs, reads and writes

- **Runs** one local server, `server.py`. Its source is in the `ledgerproof` folder of this plugin.
- **Reads** the folder you name. Your files are never changed.
- **Writes** a new folder with an Excel file, a CSV, an HTML report and unsent email drafts to `LedgerProof/out` in your home
  folder. They stay there until you delete them.
- **Sends** nothing. The server makes no network requests and uses no API key. There is no telemetry.
- **Claude sees the results.** The tools return names, amounts and quotes from your documents to the Claude app you use, and
  they become part of that conversation like any text you paste. Do not use it with documents you may not show to Claude.

## Tools

| Tool | What it does |
|---|---|
| `close_month` | reconciles the folder and saves the results |
| `explain_transaction` | why one payment has its status, with quotes |
| `list_issues` | duplicates, missing documents, unpaid invoices, unreadable rows |
| `list_drafts` | prepared emails; the plugin cannot send them |

## Limits

- Scans and photos without a text layer are set aside for you to check, not guessed.
- Payments that only an email explains are left for a person. The full
  [LedgerProof program](https://github.com/makkentoshi/ledgerproof) can ask Claude to link them, with an independent check.
- Claude can misread or misstate a result. Before you pay, file or send anything, a person should check it against the saved
  report, where every conclusion points to its source line.
- It checks documents. It does not give tax advice.

## Privacy Policy

The plugin has no server of its own: the authors receive no data from it. What Claude does with the conversation is described in
[Anthropic's privacy policy](https://www.anthropic.com/legal/privacy).

Questions and bugs: [GitHub issues](https://github.com/makkentoshi/ledgerproof/issues). License: MIT.
