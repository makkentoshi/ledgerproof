import csv
import email
from datetime import date
from decimal import Decimal as D

from openpyxl import load_workbook

from ledgerproof.exporters import export_all
from ledgerproof.models import (CloseResult, Document, Evidence, Inputs, Issue, Match,
                                QuarantineItem, Statement, Transaction)


def ev(q="x"):
    return Evidence("bank.csv", "line 2", q)


def build() -> CloseResult:
    txs = [
        Transaction("TX001", date(2026, 3, 1), "Acme LLC", D("-1000.00"), "KZT", ev("Acme"), status="matched"),
        Transaction("TX002", date(2026, 3, 2), "Cloud Co", D("-500.00"), "KZT", ev("Cloud"), status="matched"),
        Transaction("TX003", date(2026, 3, 3), "Cloud Co", D("-500.00"), "KZT", ev("Cloud"), status="duplicate"),
        Transaction("TX004", date(2026, 3, 4), "Taxi <&>", D("-200.00"), "KZT", ev("Taxi"), status="missing_document"),
        Transaction("TX005", date(2026, 3, 5), "Own transfer", D("300.00"), "KZT", ev("own"), status="internal"),
    ]
    st = Statement("bank.csv", "KZT", D("5000.00"), D("3100.00"), txs)
    docs = [Document("INV-1", "invoice", "Acme LLC", "1", date(2026, 3, 1), D("1000"), "KZT", ev(), "a.pdf"),
            Document("INV-2", "invoice", "Cloud Co", "2", date(2026, 3, 2), D("500"), "KZT", ev(), "b.pdf")]
    matches = [
        Match(["TX001"], ["INV-1"], "exact", "same amount", [ev()], status="verified", verifier_reason="ok"),
        Match(["TX004"], ["INV-2"], "fuzzy", "guess", [ev()], status="rejected",
              verifier_reason="amounts differ"),
        Match(["TX002"], ["INV-2"], "exact", "same", [ev()], status="verified"),
    ]
    issues = [
        Issue("duplicate_charge", ["TX002", "TX003"], ["INV-2"], "Duplicate", [ev()], D("500")),
        Issue("missing_document", ["TX004"], [], "No doc", [ev()], D("200")),
    ]
    inp = Inputs(st, docs, [], [], {}, [QuarantineItem("bank.csv", "line 9", "bad date", "??")])
    log = [{"step": 1, "actor": "proposer", "message": "propose"},
           {"step": 2, "actor": "verifier", "message": "reject", "status": "rejected", "reason": "amounts differ"},
           {"step": 3, "actor": "verifier", "message": "accept", "status": "verified"}]
    return CloseResult(inp, matches, issues, D("0.00"), True, "offline", log)


def test_export_all(tmp_path):
    out = export_all(build(), tmp_path / "run")
    for p in out.values():
        assert p.exists()

    wb = load_workbook(out["xlsx"])
    assert {"Summary", "Reconciled", "Discrepancies", "Missing Docs", "Evidence Audit Trail",
            "Quarantine"} <= set(wb.sheetnames)
    s = wb["Summary"]
    assert s["B3"].value == "=SUM(Reconciled!D2:D6)"
    assert s["B4"].value == "=B2+B3" and s["B6"].value == "=B4-B5"
    assert wb["Reconciled"].max_row == 6

    drafts = sorted(out["drafts"].glob("*.eml"))
    names = {d.name for d in drafts}
    assert {"dispute_duplicate_TX003.eml", "request_document_TX004.eml", "summary_for_accountant.eml"} <= names
    for d in drafts:
        m = email.message_from_bytes(d.read_bytes())
        assert m["X-Unsent"] == "1"
    m = email.message_from_bytes((out["drafts"] / "dispute_duplicate_TX003.eml").read_bytes())
    assert m["To"] == "support@bank.example.kz"
    assert "TX003" in m.get_payload(decode=True).decode("utf-8")

    raw = out["csv"].read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    rows = list(csv.reader(raw.decode("utf-8-sig").splitlines(), delimiter=";"))
    assert rows[0][0] == "date" and len(rows) == 4  # header + 2 matched + 1 internal

    html = out["html"].read_text(encoding="utf-8")
    assert "Баланс сходится: разница 0.00" in html
    assert "OFFLINE CACHED TRACE" in html and "amounts differ" in html
    assert "Taxi &lt;&amp;&gt;" in html
    assert "http://" not in html and "https://" not in html
