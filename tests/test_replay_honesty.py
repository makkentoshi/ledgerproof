"""Offline replay must refuse when any evidence changes, and the token/coverage numbers must stay honest."""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ledgerproof.cli import close_month  # noqa: E402


def test_edited_email_breaks_replay_and_numbers_stay_honest(tmp_path):
    src = ROOT / "sample_data" / "november_close"
    dst = tmp_path / "nov"
    shutil.copytree(src, dst)
    eml = dst / "emails" / "acme_payment.eml"
    eml.write_bytes(eml.read_bytes().replace(b"INV-204", b"INV-205", 1))
    res = close_month(dst, offline=True, quiet=True)
    u = res.usage
    assert u["agent_stage"] == "offline-no-trace"
    assert u["agent_txs"] == 0 and u["llm_calls"] == 0 and u["tokens_in"] == 0
    assert not any(m.kind == "agent" and m.status == "verified" for m in res.matches)
    # items Claude would have linked are routed to a human, never counted as resolved by Python
    assert u["review_txs"] >= 2
    assert u["deterministic_txs"] + u["agent_txs"] + u["review_txs"] <= u["total_txs"]
    assert u["deterministic_pct"] < 100


def test_untouched_month_replays_with_recorded_tokens():
    res = close_month(ROOT / "sample_data" / "november_close", offline=True, quiet=True)
    u = res.usage
    assert u["agent_stage"] == "offline-replay"
    assert u["agent_txs"] == 2 and u["tokens_in"] > 0 and u["llm_calls"] > 0
