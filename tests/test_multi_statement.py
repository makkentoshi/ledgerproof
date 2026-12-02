"""Several bank statements (Kaspi CSV + Halyk XLSX + USD CSV) closed in one run."""

import json
import shutil
import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import generate_multi_account as gen  # noqa: E402
from ledgerproof.agent import _open_state, state_key  # noqa: E402
from ledgerproof.cli import close_month, score  # noqa: E402
from ledgerproof.engine import run_deterministic  # noqa: E402
from ledgerproof.exporters import export_all  # noqa: E402
from ledgerproof.parsers.loader import load_inputs  # noqa: E402

SAMPLES = ROOT / "sample_data"


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    return gen.main(tmp_path_factory.mktemp("multi"))


@pytest.fixture(scope="module")
def result(folder):
    return close_month(folder, offline=True, quiet=True)


def test_all_statements_loaded(folder):
    inp = load_inputs(folder)
    assert [s.file for s in inp.statements] == [gen.KASPI_FILE, gen.HALYK_FILE, gen.USD_FILE]
    assert not any("extra statement" in q.reason for q in inp.quarantine)
    assert inp.quarantine == []
    ids = [t.id for t in inp.statement.transactions]
    assert len(ids) == 14 and len(set(ids)) == 14                    # merged view, unique ids
    assert ids[0] == "TX001" and "S2-TX001" in ids and "S3-TX004" in ids
    assert {s.account_currency for s in inp.statements} == {"KZT", "USD"}
    assert [s.bank for s in inp.statements] == ["Kaspi", "Halyk", "Freedom"]


def test_per_account_invariant(result):
    assert result.balance_state == "verified" and result.invariant_ok and result.balance_diff == 0
    for st in result.inputs.statements:
        total = sum((t.amount for t in st.transactions), Decimal("0"))
        assert st.opening_balance + total - st.closing_balance == 0, st.file
        assert st.balance_diff == 0 and st.balance_state == "verified"
    txs = result.inputs.statement.transactions
    assert all(t.status for t in txs)                                    # exactly one status each


def test_transfer_matched_on_both_sides(result):
    txs = {t.id: t for t in result.inputs.statement.transactions}
    assert txs["TX003"].status == txs["S2-TX001"].status == "internal"
    m = next(m for m in result.matches if set(m.tx_ids) == {"TX003", "S2-TX001"})
    assert m.status == "verified" and m.kind == "exact" and m.doc_ids == []
    assert {e.file for e in m.evidence} == {gen.KASPI_FILE, gen.HALYK_FILE}


def test_documents_used_once_and_currency_per_account(result):
    used = [d for m in result.matches if m.status == "verified" for d in m.doc_ids]
    assert len(used) == len(set(used))
    by_tx = {tuple(m.tx_ids): m for m in result.matches}
    assert by_tx[("S3-TX002",)].kind == "exact"                          # USD receipt from USD account: no FX
    assert by_tx[("S3-TX001",)].doc_ids == ["INV-502"]


def test_scores_full_marks(folder, result):
    truth = json.loads((folder / "ground_truth.json").read_text(encoding="utf-8"))
    s = score(result, truth)
    assert s["tx_status_accuracy"] == "14/14" and s["match_precision"] == "100%"
    assert s["match_recall"].startswith("100%") and s["balance_invariant"].startswith("PASS")
    issue = next(i for i in result.issues if i.kind == "missing_document")
    assert gen.KASPI_FILE in issue.message                                 # issues name the statement file


def test_broken_account_fails_month_and_names_file(folder, tmp_path):
    bad = tmp_path / "bad"
    shutil.copytree(folder, bad)
    p = bad / gen.USD_FILE
    p.write_text(p.read_text(encoding="utf-8").replace("2 390,00", "2 400,00"), encoding="utf-8")
    r = close_month(bad, offline=True, quiet=True)
    states = {s.file: s.balance_state for s in r.inputs.statements}
    assert states == {gen.KASPI_FILE: "verified", gen.HALYK_FILE: "verified", gen.USD_FILE: "fail"}
    assert r.balance_state == "fail" and not r.invariant_ok
    assert any(i.kind == "amount_mismatch" and gen.USD_FILE in i.message for i in r.issues)


def test_one_sided_transfer_unchanged(folder, tmp_path):
    one = tmp_path / "one"
    shutil.copytree(folder, one)
    for f in (gen.HALYK_FILE, gen.USD_FILE):
        (one / f).unlink()
    r = close_month(one, offline=True, quiet=True)
    assert r.inputs.statements == [r.inputs.statement]
    tx3 = next(t for t in r.inputs.statement.transactions if t.id == "TX003")
    assert tx3.status == "missing_document"          # one-sided: no pairing, same as before multi-statement
    assert not any(len(m.tx_ids) == 2 and not m.doc_ids for m in r.matches)


def test_exports_show_accounts(result, tmp_path):
    from openpyxl import load_workbook
    paths = export_all(result, tmp_path / "out")
    wb = load_workbook(paths["xlsx"])
    vals = [c.value for row in wb["Summary"].iter_rows() for c in row]
    assert gen.HALYK_FILE in vals and "Account (statement file)" in vals
    assert wb["Reconciled"]["L1"].value == "Account"
    html = Path(paths["html"]).read_text(encoding="utf-8")
    assert html.count("class='acct'") == 3 and gen.USD_FILE in html


@pytest.mark.parametrize("name", ["november_close", "december_close", "adversarial_close"])
def test_single_statement_unchanged(name):
    """Single-statement folders: ids/statuses as in ground truth, and the agent state hash still replays."""
    folder = SAMPLES / name
    inp = load_inputs(folder)
    assert inp.statements == [inp.statement] and inp.statements[0] is inp.statement
    e = run_deterministic(inp)
    trace = json.loads((folder / "cached_trace.json").read_text(encoding="utf-8"))
    assert state_key(_open_state(e)) in trace                              # recorded Claude trace still applies
    r = close_month(folder, offline=True, quiet=True)
    truth = json.loads((folder / "ground_truth.json").read_text(encoding="utf-8"))
    got = {t.id: t.status for t in r.inputs.statement.transactions}
    assert got == truth["tx"]
    assert not any(t.id.startswith("S") for t in r.inputs.statement.transactions)
