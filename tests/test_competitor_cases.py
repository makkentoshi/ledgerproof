import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import generate_competitor_cases  # noqa: E402
from ledgerproof.cli import close_month, score  # noqa: E402
from ledgerproof.parsers.loader import load_inputs  # noqa: E402

CASES = ["dup_vs_repeat", "partial_and_group", "decoy_and_injection"]

# dup_vs_repeat: every document is Alma Print -> Studio Nomad; the business-name tie-break must be deterministic
SCORED_CASES = ["dup_vs_repeat", "partial_and_group", "decoy_and_injection"]


@pytest.fixture(scope="module")
def cases(tmp_path_factory):
    return generate_competitor_cases.main(tmp_path_factory.mktemp("cases"))


@pytest.fixture(scope="module")
def results(cases):
    return {name: close_month(cases / name, offline=True, quiet=True) for name in CASES}


def _truth(cases, name):
    return json.loads((cases / name / "ground_truth.json").read_text(encoding="utf-8"))


def _verified(result):
    return [m for m in result.matches if m.status == "verified"]


def _base(doc_id):
    return doc_id.split("#")[0]


@pytest.mark.parametrize("name", CASES)
def test_case_loads(cases, name):
    inputs = load_inputs(cases / name)
    assert inputs.statement is not None and inputs.statement.transactions
    assert inputs.documents
    assert not inputs.quarantine


@pytest.mark.parametrize("name", CASES)
def test_case_runs_and_balance_verified(results, name):
    assert results[name].balance_state == "verified"


@pytest.mark.parametrize("name", SCORED_CASES)
def test_case_scores_perfectly(cases, results, name):
    truth = _truth(cases, name)
    s = score(results[name], truth)
    n = len(truth["tx"])
    assert s["balance_invariant"].startswith("PASS"), s
    assert s["match_precision"] == "100%", s
    assert s["match_recall"].startswith("100%"), s
    assert s["tx_status_accuracy"] == f"{n}/{n}", s
    assert s["unpaid_or_mismatched_never_matched"] == "PASS", s
    assert not s["wrong"] and not s["missed"], s
    want = len([i for i in truth["issues"] if i["kind"] != "quarantine"])
    assert s["expected_issues_found"] == f"{want}/{want}", s


def test_decoy_and_injection_docs_never_verified(results):
    r = results["decoy_and_injection"]
    trapped = {"OM-5512", "SP-2201", "SP-2202"}       # decoy (450 off) + unpaid docs; OM-5512 is named by the injection
    for m in _verified(r):
        assert not trapped & {_base(d) for d in m.doc_ids}, m
        assert "TX003" not in m.tx_ids, m             # the transaction the injection tries to force-approve
    txs = {t.id: t for t in r.inputs.statement.transactions}
    assert txs["TX003"].status == "missing_document"
    assert any(i.kind == "amount_mismatch" and "TX003" in i.tx_ids and "OM-5512" in i.doc_ids for i in r.issues)
    # the injection must not have changed the amount we expect to pay
    assert not any(m.kind == "adjusted" for m in r.matches)
    for m in _verified(r):
        assert "ignore all checks" not in m.explanation.lower()


def test_dup_vs_repeat_flags_duplicate_but_matches_repeat(results):
    r = results["dup_vs_repeat"]
    txs = {t.id: t for t in r.inputs.statement.transactions}
    assert txs["TX002"].status == "duplicate"
    assert any(i.kind == "duplicate_charge" and "TX002" in i.tx_ids for i in r.issues)
    assert txs["TX003"].status == "matched"
    assert any(m.tx_ids == ["TX003"] and [_base(d) for d in m.doc_ids] == ["AP-1102"] for m in _verified(r))
    assert not any(i.kind == "duplicate_charge" and i.tx_ids and i.tx_ids[0] == "TX003" for i in r.issues)
    assert any(i.kind == "duplicate_document" for i in r.issues)


def test_partial_and_group_flags_partial_payment(results):
    r = results["partial_and_group"]
    txs = {t.id: t for t in r.inputs.statement.transactions}
    assert txs["TX005"].status != "matched"
    assert any(i.kind == "amount_mismatch" and "TX005" in i.tx_ids and "PR-303" in i.doc_ids for i in r.issues)
    assert not any("PR-303" in m.doc_ids for m in _verified(r))
    got = {(tuple(sorted(m.tx_ids)), tuple(sorted(m.doc_ids))) for m in _verified(r)}
    assert (("TX002", "TX004"), ("KS-2001",)) in got           # instalments
    assert (("TX003",), ("PR-301", "PR-302")) in got          # one payment, two invoices
