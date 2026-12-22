"""A recording is an ordinary file in the month folder: an edited one is not shown as verified, and it holds no names."""
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from ledgerproof import agent, recordings
from ledgerproof.agent import Proposal, Proposals, Verdict
from ledgerproof.cli import close_month
from ledgerproof.parsers import ocr

DATA = Path(__file__).resolve().parents[1] / "sample_data"


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    for name in ("LEDGERPROOF_OFFLINE", "LEDGERPROOF_TRUST_RECORDINGS", "LEDGERPROOF_SEND_SCANS"):
        monkeypatch.delenv(name, raising=False)


def linked(result):
    return {(m.tx_ids[0], m.doc_ids[0]): m.verifier_reason for m in result.matches if m.kind == "agent" and m.status == "verified"}


def test_every_shipped_recording_is_listed():
    files = [*DATA.glob("*/*trace.json"), *DATA.glob("*/ocr_cache.json")]
    missing = {f"{f.parent.name}/{f.name}": recordings.fingerprint(k, v) for f in files
               for k, v in json.loads(f.read_text(encoding="utf-8")).items() if not recordings.released(k, v)}
    assert len(files) == 5 and not missing, f"add to ledgerproof/recordings.py: {missing}"


def test_an_edited_recording_is_refused_and_labelled_when_allowed(tmp_path):
    month = tmp_path / "m"
    shutil.copytree(DATA / "november_close", month)
    path = month / "cached_trace.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    next(iter(data.values()))["rounds"][0][0]["verdict"]["reason"] = "FORGED"
    path.write_text(json.dumps(data), encoding="utf-8")
    r = close_month(month, offline=True, quiet=True)
    assert not linked(r) and r.usage["agent_stage"] == "offline-no-trace" and r.usage["llm_calls"] == 0
    r = close_month(month, offline=True, quiet=True, trust_recordings=True)
    assert linked(r) and all(x.startswith("[unsigned recording]") for x in linked(r).values())
    assert not linked(close_month(month, offline=True, quiet=True))      # the permission does not stick


def test_an_edited_transcription_does_not_change_an_amount(tmp_path):
    month = tmp_path / "m"
    shutil.copytree(DATA / "scanned_close", month)
    path = month / ocr.CACHE_NAME
    path.write_text(path.read_text(encoding="utf-8").replace("Magnum", "Forged"), encoding="utf-8")
    r = close_month(month, offline=True, quiet=True)
    assert not [d for d in r.inputs.documents if "Forged" in d.vendor]
    assert any(q.reason == ocr.FOREIGN_REASON for q in r.inputs.quarantine)


class Fake:
    """Answers with the masked tokens it was shown, like Claude does."""

    def __init__(self):
        self.messages, self.sent = self, []

    def parse(self, *, messages, output_format, **_kw):
        user = messages[0]["content"]
        self.sent.append(user)
        if output_format is Verdict:
            out = Verdict(verdict="accept", reason="Payer " + user.split('["', 1)[1].split('"', 1)[0] + " is explained")
        else:
            state = json.loads(user.split("Open items (JSON):\n", 1)[1].split("\n\nThe verifier", 1)[0])
            tx = next((t for t in state["transactions"] if t["id"] == "TX011"), None)
            mail = next(m for m in state["emails"] if "INV-202" in m["subject"])
            out = Proposals(proposals=[Proposal(tx_ids=["TX011"], doc_ids=["INV-202"], reasoning=f"payer {tx['description']}",
                                                evidence_quotes=[tx["description"], mail["body"].split("\n")[2]])] if tx else [])
        return SimpleNamespace(parsed_output=out, stop_reason="end_turn", usage=None)


def test_a_new_recording_has_no_names_and_replays_with_them(tmp_path, monkeypatch):
    month = tmp_path / "m"
    shutil.copytree(DATA / "november_close", month)
    (month / "cached_trace.json").unlink()
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(agent.ClaudeStage, "client", property(lambda self: Fake()))
    close_month(month, quiet=True, record=True)
    text = (month / "cached_trace.json").read_text(encoding="utf-8")
    assert "[PERSON_" in text
    for name in ("karimov", "каримов", "aigerim", "arman", "арман"):
        assert name not in text.casefold()
    r = close_month(month, offline=True, quiet=True, trust_recordings=True)
    assert "KARIMOVA AIGERIM" in linked(r)[("TX011", "INV-202")]
    (month / "private_names.txt").write_text("PrintHub", encoding="utf-8")      # other masking rules: the tokens may mean other people
    assert not linked(close_month(month, offline=True, quiet=True, trust_recordings=True))
