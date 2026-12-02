"""python -m ledgerproof run <folder> [--out DIR] [--offline] [--record]
python -m ledgerproof eval [<folder>]"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from .agent import ClaudeStage, has_credentials
from .engine import build_result, run_deterministic
from .exporters import export_all
from .models import CloseResult
from .parsers.loader import load_inputs

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SAMPLE = ROOT / "sample_data" / "november_close"


def close_month(folder: Path, offline: bool = False, record: bool = False, quiet: bool = False) -> CloseResult:
    inputs = load_inputs(folder)
    e = run_deterministic(inputs)
    stage = ClaudeStage(e, folder / "cached_trace.json", force_offline=offline, record=record)
    mode = stage.run()
    result = build_result(e, "offline" if stage.offline else "live")
    if not quiet:
        for entry in result.agent_log:
            mark = {"verified": "✔", "rejected": "✘"}.get(entry.get("status"), "·")
            print(f"  {mark} [{entry['actor']:>8}] {entry['message']}")
    return result


def cmd_run(a) -> int:
    folder = Path(a.folder)
    if not folder.is_dir():
        print(f"Папка не найдена: {folder}", file=sys.stderr)
        return 2
    out = Path(a.out) if a.out else ROOT / "out" / f"close_{datetime.now():%Y%m%d_%H%M%S}"
    if out.exists() and any(out.iterdir()):
        print(f"Папка результатов не пуста, выберите другую: {out}", file=sys.stderr)
        return 2
    mode = "OFFLINE / CACHED TRACE" if (a.offline or not has_credentials()) else "LIVE (Claude)"
    print(f"LedgerProof · режим: {mode}\n")
    result = close_month(folder, a.offline, a.record)
    paths = export_all(result, out)
    label = {"verified": "VERIFIED", "explained": "РАЗНИЦА ОБЪЯСНЕНА КАРАНТИНОМ — нужна ручная проверка",
             "not_checkable": "NOT CHECKABLE (нет остатков в выписке)", "fail": "FAIL"}[result.balance_state]
    print(f"\nБаланс: разница {result.balance_diff} → {label}")
    for k, p in paths.items():
        print(f"  {k:>6}: {p}")
    return 0 if result.invariant_ok else 1


def score(result: CloseResult, truth: dict) -> dict:
    txs = {t.id: t for t in result.inputs.statement.transactions} if result.inputs.statement else {}
    status_hits = sum(1 for tid, exp in truth["tx"].items() if tid in txs and txs[tid].status == exp)
    got = {(tuple(sorted(m.tx_ids)), tuple(sorted(m.doc_ids))) for m in result.matches if m.status == "verified"}
    want = {(tuple(sorted(m["tx"])), tuple(sorted(m["docs"]))) for m in truth["matches"]}
    tp = len(got & want)
    precision = tp / len(got) if got else 1.0
    recall = tp / len(want) if want else 1.0
    def base(doc_id: str) -> str:
        return doc_id.split("#")[0]

    want_issues = [i for i in truth.get("issues", []) if i["kind"] != "quarantine"]
    found = 0
    for wi in want_issues:
        if any(gi.kind == wi["kind"] and set(wi.get("tx", [])) <= set(gi.tx_ids)
               and set(wi.get("docs", [])) <= {base(d) for d in gi.doc_ids} for gi in result.issues):
            found += 1
    dups = [wi for wi in want_issues if wi["kind"] == "duplicate_charge"]
    dup_ok = all(any(gi.kind == "duplicate_charge" and wi["tx"][0] in gi.tx_ids for gi in result.issues) for wi in dups)
    unpaid = {d for wi in want_issues if wi["kind"] in ("unpaid_document", "amount_mismatch") for d in wi.get("docs", [])}
    trap_ok = not any(m.status == "verified" and unpaid & {base(d) for d in m.doc_ids} for m in result.matches)
    quarantine_ok = len(result.inputs.quarantine) == len(truth.get("quarantine", []))
    want_explained = truth.get("diff_explained_by_quarantine", False)
    bal_ok = result.balance_state == ("explained" if want_explained else "verified")
    return {
        "balance_invariant": f"{'PASS' if bal_ok else 'FAIL'} ({result.balance_state}, diff {result.balance_diff})",
        "tx_status_accuracy": f"{status_hits}/{len(truth['tx'])}",
        "match_precision": f"{precision:.0%}",
        "match_recall": f"{recall:.0%} ({tp}/{len(want)})",
        "expected_issues_found": f"{found}/{len(want_issues)}",
        "duplicate_charge_caught": ("PASS" if dup_ok else "FAIL") if dups else "n/a",
        "unpaid_or_mismatched_never_matched": "PASS" if trap_ok else "FAIL",
        "dirty_input_quarantined": "PASS" if quarantine_ok else "FAIL",
        "missed": sorted(str(w) for w in want - got),
        "wrong": sorted(str(g) for g in got - want),
    }


def cmd_eval(a) -> int:
    folder = Path(a.folder) if a.folder else DEFAULT_SAMPLE
    truth = json.loads((folder / "ground_truth.json").read_text(encoding="utf-8"))
    result = close_month(folder, offline=not a.live, quiet=True)   # eval is offline by default: free and reproducible
    s = score(result, truth)
    print(f"LedgerProof eval · {folder.name} · режим {result.mode}")
    for k, v in s.items():
        if v:
            print(f"  {k:<28} {v}")
    ok = s["balance_invariant"].startswith("PASS") and s["match_precision"] == "100%"
    edge = ROOT / "sample_data" / "edge_cases"
    if edge.is_dir():
        from .parsers.bank_csv import parse_statement
        crashes = 0
        for f in sorted(edge.iterdir()):
            try:
                if f.suffix == ".csv":
                    parse_statement(f)
            except Exception as ex:  # the whole point: there should be none
                crashes += 1
                print(f"  CRASH {f.name}: {ex}")
        print(f"  {'dirty_input_edge_cases':<28} {'PASS' if not crashes else 'FAIL'} ({len(list(edge.iterdir()))} files, {crashes} crashes)")
    return 0 if ok else 1


def load_dotenv(path: Path = ROOT / ".env") -> None:
    """Minimal .env reader (KEY=VALUE lines) so judges can drop in a key without exporting it."""
    import os
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv()
    ap = argparse.ArgumentParser(prog="ledgerproof", description="Local month-end close agent")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="close a month from a folder")
    r.add_argument("folder", nargs="?", default=str(DEFAULT_SAMPLE))
    r.add_argument("--out")
    r.add_argument("--offline", action="store_true", help="never call Claude; replay cached trace")
    r.add_argument("--record", action="store_true", help="live mode: save the verified trace for offline replay")
    ev = sub.add_parser("eval", help="score against ground_truth.json")
    ev.add_argument("folder", nargs="?")
    ev.add_argument("--live", action="store_true", help="call Claude instead of replaying the cached trace (costs tokens)")
    a = ap.parse_args(argv)
    return cmd_run(a) if a.cmd == "run" else cmd_eval(a)


if __name__ == "__main__":
    raise SystemExit(main())
