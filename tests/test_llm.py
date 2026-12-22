"""Model choice, effort, unusable answers and the benchmark script. Never touches the network."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import anthropic
import httpx
import pytest
from pydantic import ValidationError

from ledgerproof import agent, llm
from ledgerproof.agent import Proposal, Proposals, Verdict
from ledgerproof.cli import close_month

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "sample_data" / "november_close"
LINK = next(p["proposal"] for e in json.loads((SAMPLE / "cached_trace.json").read_text(encoding="utf-8")).values()
            for r in e["rounds"] for p in r)
RETENTION = "In order to access this model, your organization or workspace must have data retention enabled."


def bad_json():
    try:
        Verdict.model_validate_json('{"verdict": "acc')
    except ValidationError as ex:
        return ex


class Fake:
    """`answers` replaces the first answers of a step: a stop reason or an exception; then everything is accepted."""

    def __init__(self, proposer=(), verifier=()):
        self.queue, self.requests, self.messages, self.done = {Proposals: list(proposer), Verdict: list(verifier)}, [], self, False

    def parse(self, **request):
        self.requests.append(request)
        schema = request["output_format"]
        odd = self.queue[schema].pop(0) if self.queue[schema] else None
        if isinstance(odd, Exception):
            raise odd
        if schema is Verdict:
            out = Verdict(verdict="accept", reason="ok")
        else:
            out = Proposals(proposals=[] if self.done or odd else [Proposal(**LINK)])
            self.done = self.done or not odd
        return SimpleNamespace(parsed_output=out, stop_reason=odd or "end_turn", usage=None)


@pytest.fixture
def close(monkeypatch, tmp_path):
    for name in ("LEDGERPROOF_MODEL", "LEDGERPROOF_EFFORT", "LEDGERPROOF_OFFLINE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")

    def run(fake):
        monkeypatch.setattr(agent.ClaudeStage, "client", property(lambda self: fake))
        return close_month(SAMPLE, quiet=True, trace=tmp_path / "none.json")
    return run


def linked(result):
    return [m for m in result.matches if m.kind == "agent" and m.status == "verified"]


def log(result):
    return " ".join(x["message"] for x in result.agent_log)


@pytest.mark.parametrize("model,verifier", [(None, "high"), ("claude-opus-5-5", "high"), ("claude-opus-5-6", "medium"), ("claude-sonnet-5-6", "medium")])
def test_model_and_effort_reach_the_request(close, monkeypatch, model, verifier):
    if model:
        monkeypatch.setenv("LEDGERPROOF_MODEL", model)
    fake = Fake()
    assert linked(close(fake))
    assert {r["model"] for r in fake.requests} == {model or "claude-opus-5-5"}
    assert [r["output_config"]["effort"] for r in fake.requests[:2]] == ["medium", verifier]
    assert all(("field by field" in r["system"]) == bool(model and model.endswith("5-6")) for r in fake.requests)
    assert not {"thinking", "temperature", "tool_choice"} & set().union(*fake.requests)


def test_effort_can_be_set(close, monkeypatch):
    monkeypatch.setenv("LEDGERPROOF_EFFORT", "low")
    fake = Fake()
    close(fake)
    assert {r["output_config"]["effort"] for r in fake.requests} == {"low"}


@pytest.mark.parametrize("name,value", [("LEDGERPROOF_MODEL", "gpt"), ("LEDGERPROOF_EFFORT", "huge")])
def test_wrong_setting_sends_nothing_and_says_why(close, monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    fake = Fake()
    result = close(fake)
    assert not fake.requests and name in log(result) and result.balance_state == "explained"


def test_missing_data_retention_is_explained(close, monkeypatch):
    monkeypatch.setenv("LEDGERPROOF_MODEL", "claude-opus-5-6")
    response = httpx.Response(400, request=httpx.Request("POST", "https://api.anthropic.com"))
    result = close(Fake(proposer=[anthropic.BadRequestError(RETENTION, response=response, body=None)]))
    assert "30-day data retention" in log(result) and "claude-opus-5-5 or claude-sonnet-5-6" in log(result)
    assert result.balance_state == "explained" and not linked(result)


@pytest.mark.parametrize("odd", ["schema_enforcement_failed", bad_json()])
def test_broken_structure_is_asked_for_once_more(close, odd):
    assert linked(close(Fake(proposer=[odd], verifier=[odd])))


@pytest.mark.parametrize("odd", ["schema_enforcement_failed", bad_json(), "max_tokens", "refusal"])
@pytest.mark.parametrize("step", ["proposer", "verifier"])
def test_an_unusable_answer_never_becomes_a_link_or_a_crash(close, step, odd):
    result = close(Fake(**{step: [odd] * 9}))
    assert not linked(result) and result.balance_state == "explained"


def test_benchmark_in_mock_mode(capsys, monkeypatch):
    spec = importlib.util.spec_from_file_location("benchmark_models", ROOT / "scripts" / "benchmark_models.py")
    bench = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bench)
    monkeypatch.setattr(anthropic, "Anthropic", lambda **_kw: pytest.fail("the mock run must not create a client"))
    monkeypatch.setattr(bench, "eval_folders", lambda: [SAMPLE, ROOT / "sample_data" / "adversarial_close"])
    assert bench.main(["--models", "claude-sonnet-5-6"]) == 0
    out = capsys.readouterr().out
    assert "MOCK" in out and "| claude-sonnet-5-6 | 2/2 | 100.0% | 100.0% |" in out
    assert set(bench.PRICES) == set(llm.MODELS)
    with pytest.raises(SystemExit):
        bench.main(["--live"])
