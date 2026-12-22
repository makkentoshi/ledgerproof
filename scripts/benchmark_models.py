"""Compare Claude models on every evaluation month and print one Markdown table.

    python scripts/benchmark_models.py                              mock, no network, no cost: checks this script only
    python scripts/benchmark_models.py --live --max-usd 5           real requests, stops when the budget is reached
    python scripts/benchmark_models.py --models claude-sonnet-5-6 --out bench.md

Mock mode sends the recorded answers through the same code path as live mode, so all models get the same numbers:
it proves the harness, it says nothing about the models. Live mode masks personal data as usual, never records traces
and never falls back to them: a month whose request failed is reported as failed, not scored.
"""
import argparse
import json
import os
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ledgerproof import agent, llm  # noqa: E402
from ledgerproof.cli import eval_folder, eval_folders, load_dotenv  # noqa: E402

# USD per million tokens, input and output (Anthropic price list, December 2026; no caching is used)
PRICES = {"claude-opus-5-5": (4.0, 20.0), "claude-opus-5-6": (4.0, 20.0), "claude-sonnet-5-6": (2.0, 10.0)}
COLUMNS = ("model", "months", "precision", "recall", "python_veto_count", "verifier_reject_count", "total_tokens",
           "est_cost_usd", "latency_sec")


class RecordedClaude:
    """Answers the live code path from a month's cached_trace.json, in the recorded order."""

    def __init__(self, folder: Path):
        path = folder / "cached_trace.json"
        entries = list(json.loads(path.read_text(encoding="utf-8")).values()) if path.exists() else []
        rounds = entries[0]["rounds"] if entries else []
        self.usage = entries[0].get("usage", {}) if entries else {}
        self.calls = max(1, self.usage.get("llm_calls", 1))
        self.rounds = iter([[agent.Proposal(**p["proposal"]) for p in r] for r in rounds])
        self.verdicts = iter([agent.Verdict(**p["verdict"]) for r in rounds for p in r])
        self.messages = self

    def parse(self, *, output_format, **_request):
        out = (agent.Proposals(proposals=next(self.rounds, [])) if output_format is agent.Proposals
               else next(self.verdicts, agent.Verdict(verdict="reject", reason="not recorded")))
        used = SimpleNamespace(input_tokens=self.usage.get("tokens_in", 0) // self.calls,
                               output_tokens=self.usage.get("tokens_out", 0) // self.calls)
        return SimpleNamespace(parsed_output=out, stop_reason="end_turn", usage=used)


@contextmanager
def settings(client=None, **env):
    """Environment and client for one run, always restored."""
    before, original = {k: os.environ.get(k) for k in env}, agent.ClaudeStage.client
    os.environ.update(env)
    if client:
        agent.ClaudeStage.client = property(lambda _self: client)
    try:
        yield
    finally:
        agent.ClaudeStage.client = original
        for k, v in before.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)


def cost(model: str, tokens_in: int, tokens_out: int) -> float:
    return (tokens_in * PRICES[model][0] + tokens_out * PRICES[model][1]) / 1_000_000


def run_model(model: str, folders: list[Path], live: bool, budget: float) -> dict:
    row = {"model": model, "months": 0, "failed": [], "tp": 0, "got": 0, "want": 0, "veto": 0, "reject": 0, "in": 0, "out": 0,
           "sec": 0.0, "usd": 0.0, "skipped": 0}
    for n, folder in enumerate(folders):
        if live and row["usd"] >= budget:
            row["skipped"] = len(folders) - n
            break
        env = {"LEDGERPROOF_MODEL": model} | ({} if live else {"ANTHROPIC_API_KEY": "mock-no-network", "LEDGERPROOF_SEND_SCANS": ""})
        no_trace = Path(tempfile.gettempdir()) / "ledgerproof-benchmark-has-no-trace.json"
        start = time.perf_counter()
        with settings(None if live else RecordedClaude(folder), **env):
            _ok, _score, result = eval_folder(folder, live=True, trace=no_trace)
        row["sec"] += time.perf_counter() - start
        used = result.usage
        ocr_in, ocr_out = ocr_tokens(folder) if used["ocr_documents"] else (0, 0)     # recorded earlier, not spent now
        row["in"] += used["tokens_in"] - ocr_in
        row["out"] += used["tokens_out"] - ocr_out
        row["usd"] = cost(model, row["in"], row["out"])
        if used["agent_stage"] not in ("live", "skipped"):
            why = [x["message"] for x in result.agent_log if x.get("status") == "rejected" and x["actor"] == "system"]
            row["failed"].append(f"{folder.name}: {why[0] if why else used['agent_stage']}")
            continue
        truth = json.loads((folder / "ground_truth.json").read_text(encoding="utf-8"))
        got = {(tuple(sorted(m.tx_ids)), tuple(sorted(m.doc_ids))) for m in result.matches if m.status == "verified"}
        want = {(tuple(sorted(m["tx"])), tuple(sorted(m["docs"]))) for m in truth["matches"]}
        row["months"] += 1
        row["tp"] += len(got & want)
        row["got"] += len(got)
        row["want"] += len(want)
        row["veto"] += used["python_vetoes"]
        row["reject"] += used["verifier_rejects"]
    return row


def ocr_tokens(folder: Path) -> tuple[int, int]:
    from ledgerproof.parsers import ocr
    used = ocr.ocr_usage(ocr.cache_path_for(folder))
    return used.get("tokens_in", 0), used.get("tokens_out", 0)


def table(rows: list[dict], total: int, live: bool) -> str:
    share = lambda a, b: f"{100 * a / b:.1f}%" if b else "n/a"  # noqa: E731
    lines = ["Live run." if live else "MOCK run: recorded answers, no network. Equal rows are expected, this is not a comparison of models.",
             "", "| " + " | ".join(COLUMNS) + " |", "|" + "---|" * len(COLUMNS)]
    for r in rows:
        lines.append("| " + " | ".join([r["model"], f"{r['months']}/{total}", share(r["tp"], r["got"]), share(r["tp"], r["want"]),
                                        str(r["veto"]), str(r["reject"]), f"{r['in'] + r['out']:,}", f"{r['usd']:.4f}", f"{r['sec']:.1f}"]) + " |")
    for r in rows:
        lines += [f"\n- {r['model']}, not scored: {x}" for x in r["failed"]]
        if r["skipped"]:
            lines.append(f"\n- {r['model']}: budget reached, {r['skipped']} months were not run")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--models", nargs="+", default=list(llm.MODELS), choices=list(llm.MODELS))
    p.add_argument("--live", action="store_true", help="send real, billed requests (needs --max-usd)")
    p.add_argument("--max-usd", type=float, help="stop starting new months once this much is spent, for all models together")
    p.add_argument("--out", type=Path, help="also write the table to this file")
    a = p.parse_args(argv)
    if a.live:
        load_dotenv()
        if not a.max_usd or a.max_usd <= 0:
            p.error("--live spends money: add a budget, for example --max-usd 5")
        if not agent.has_credentials():
            p.error("--live needs ANTHROPIC_API_KEY")
    folders, rows, left = eval_folders(), [], a.max_usd or 0.0
    for model in a.models:
        rows.append(run_model(model, folders, a.live, left))
        left -= rows[-1]["usd"]
    text = table(rows, len(folders), a.live)
    print(text)
    if a.out:
        a.out.write_text(text, encoding="utf-8")
    return 1 if any(r["failed"] or r["skipped"] for r in rows) else 0


if __name__ == "__main__":
    raise SystemExit(main())
