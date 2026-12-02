import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import generate_competitor_cases  # noqa: E402
from ledgerproof.cli import close_month  # noqa: E402
from ledgerproof.parsers.loader import load_inputs  # noqa: E402

CASES = ["dup_vs_repeat", "partial_and_group", "decoy_and_injection"]


@pytest.fixture(scope="module")
def cases(tmp_path_factory):
    return generate_competitor_cases.main(tmp_path_factory.mktemp("cases"))


@pytest.mark.parametrize("name", CASES)
def test_case_loads(cases, name):
    inputs = load_inputs(cases / name)
    assert inputs.statement is not None and inputs.statement.transactions
    assert inputs.documents
    assert not inputs.quarantine


@pytest.mark.parametrize("name", CASES)
def test_case_runs_and_balance_verified(cases, name):
    result = close_month(cases / name, offline=True, quiet=True)
    assert result.balance_state == "verified"
