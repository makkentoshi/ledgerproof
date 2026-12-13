---
name: close-month
description: Close a month for a sole proprietor / small studio with LedgerProof — reconcile the bank statement against invoices, receipts and supplier emails, then explain discrepancies and prepare the follow-up. Use when the user says "закрой месяц", "сверь выписку", "close November", or drops a folder with a bank CSV, invoices/ and emails/.
---

# Close month with LedgerProof

## When to use
The user has a folder with a bank statement (`*.csv`, `*.xlsx` or a 1C exchange `*.txt`), `invoices/` (PDF/TXT) and `emails/` (`.eml`), and wants the month reconciled.

## How it works
1. Run `python -m ledgerproof run <folder> --out out/<month>` from the LedgerProof repo (add `--offline` if there is no API key).
2. Read the console log and `out/<month>/report.html`. Never recompute money yourself: the engine's Decimal results and the balance state are the source of truth.
3. Explain to the user, in plain language:
   - the balance state (VERIFIED / gap explained by quarantined rows / NOT CHECKABLE / FAIL);
   - each issue: duplicate charges, missing documents, unpaid documents, quarantined rows — with the evidence (file + line);
   - which links Claude proposed and why the verifier accepted or rejected them.
4. Offer the prepared follow-ups in `out/<month>/drafts/` (bank dispute, document requests, summary for the accountant). Do not send anything; the user opens and sends the drafts.
5. If the user adds a missing receipt or email, re-run into a new `--out` folder and show what changed.

## Examples
- "Закрой ноябрь по папке sample_data/november_close" → run, then summarise: balance, 1 duplicate Figma charge (dispute draft ready), 2 payments without documents, 1 receipt (Komus) not found in the statement.
- "Почему платёж KARIMOVA AIGERIM привязан к INV-202?" → quote the verifier's reason and the email `karimov_payment.eml`.
