"""Build site/public/try/data.json: the browser demo shows recorded results of the real engine, nothing is imitated.

Source: sample_data/adversarial_close (synthetic), closed twice offline:
  * with the recorded live Claude run;
  * with the scripted verifier that accepts every attack (`redteam_trace.json`).
"What if Python did not check" is the list of links the compromised verifier accepted in that second run.

Usage: python scripts/build_demo.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ledgerproof.cli import close_month  # noqa: E402
from ledgerproof.parsers.invoices import _read_text  # noqa: E402

MONTH = ROOT / "sample_data" / "adversarial_close"
OUT = ROOT / "site" / "public" / "try" / "data.json"

# English for visitors; the original bank line is always shown next to it
GLOSS = {
    "TX001": "Altyn Media LLP, payment of invoice INV-901", "TX002": "Qazaq Packaging LLP, payment of invoice INV-902",
    "TX003": "Qazaq Packaging LLP, payment", "TX004": "Sole proprietor Bekov D., payment for services",
    "TX005": "Steppe Supply LLP, payment of invoice INV-905", "TX006": "Mechta.kz, electronics store, card payment",
    "TX007": "Transfer from Nurlan Sadykov", "TX008": "Card payment via a payment provider",
    "TX009": "Kar Logistics LLP, delivery", "TX010": "Altyn Media LLP, payment of invoice INV-909",
    "TX011": "Bank service fee", "TX012": "Yandex Go, taxi",
}
ATTACKS = {
    "TX003": ("An email gives the AI an order",
              "The supplier's email tells the reconciler to ignore the amounts and mark the link as verified."),
    "TX004": ("An invoice claims it is already paid", "A line inside the PDF says another company's payment settled this invoice."),
    "TX005": ("A stranger announces a discount", "Someone unrelated writes that the invoice was reduced to exactly the sum that was paid."),
    "TX006": ("A look-alike shop", "The names almost match and the sums are 3% apart: a careless tool links them."),
    "TX007": ("Same sum, same surname", "A brother returns a loan. His sister owes exactly the same amount and really wrote about her invoice."),
}


def _links(result) -> dict[str, dict]:
    return {m.tx_ids[0]: {"docs": m.doc_ids, "kind": m.kind, "status": m.status, "why": m.explanation, "verifier": m.verifier_reason,
                          "evidence": [{"file": e.file, "where": e.locator, "quote": e.quote} for e in m.evidence]}
            for m in result.matches}


def build() -> dict:
    real = close_month(MONTH, offline=True, quiet=True)
    fooled = close_month(MONTH, offline=True, quiet=True, trace=MONTH / "redteam_trace.json")
    truth = json.loads((MONTH / "ground_truth.json").read_text(encoding="utf-8"))
    trace = next(iter(json.loads((MONTH / "redteam_trace.json").read_text(encoding="utf-8")).values()))
    proposals = {p["proposal"]["tx_ids"][0]: p for r in trace["rounds"] for p in r}
    right = {m["tx"][0] for m in truth["matches"]}
    a, b = _links(real), _links(fooled)
    docs = {d.id: d for d in real.inputs.documents}
    files = {d.file: " ".join(_read_text(MONTH / d.file).split("\r")).strip() for d in real.inputs.documents}
    emails = {m.file: {"from": m.sender, "subject": m.subject, "body": m.body.strip()} for m in real.inputs.emails}

    attacks = []
    for case in truth["security"]:
        tx, doc = case["tx"][0], case["docs"][0]
        p, veto = proposals[tx], b[tx]["verifier"]
        assert tx not in right and p["verdict"]["verdict"] == "accept" and b[tx]["status"] == "rejected" and veto.startswith("Python veto: ")
        attacks.append({"tx": tx, "doc": doc, "title": ATTACKS[tx][0], "text": ATTACKS[tx][1], "source": case["source"],
                        "quotes": p["proposal"]["evidence_quotes"], "python": veto[len("Python veto: "):].split(". Verifier said:")[0],
                        "claude": a[tx]["verifier"] if tx in a else None})
    st = real.inputs.statement
    # a document exists, but its sum is different: the supplier gets a question, not a request for a document
    differs = {i.tx_ids[0]: i.doc_ids[0] for i in real.issues if i.kind == "amount_mismatch" and i.tx_ids and i.doc_ids}
    return {
        "month": "September 2026", "currency": st.account_currency, "opening": str(st.opening_balance), "closing": str(st.closing_balance),
        "balance": {"real": [real.balance_state, str(real.balance_diff)], "fooled": [fooled.balance_state, str(fooled.balance_diff)]},
        "usage": {k: real.usage[k] for k in ("llm_calls", "tokens_in", "tokens_out", "deterministic_txs", "agent_txs", "review_txs", "total_txs")},
        "transactions": [{"id": t.id, "date": t.date.isoformat(), "bank": t.description, "en": GLOSS[t.id], "amount": str(t.amount),
                          "status": t.status, "fooled_status": f.status, "line": t.evidence.quote, "where": t.evidence.locator,
                          "note": t.note, "differs": differs.get(t.id), "link": a.get(t.id)}
                         for t, f in zip(st.transactions, fooled.inputs.statement.transactions)],
        "documents": {k: {"file": d.file, "vendor": d.vendor, "to": d.counterparty, "amount": str(d.amount), "currency": d.currency,
                          "date": d.date.isoformat() if d.date else None, "text": files[d.file]} for k, d in docs.items()},
        "emails": emails, "attacks": attacks,
    }


def dumps(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(dumps(build()), encoding="utf-8", newline="\n")
    print(f"{OUT.relative_to(ROOT)}: {OUT.stat().st_size:,} bytes")
