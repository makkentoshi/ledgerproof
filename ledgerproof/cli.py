"""python -m ledgerproof run <folder> [--out DIR] [--offline] [--send-scans] [--record]
python -m ledgerproof eval [<folder> | --all] [--live]
python -m ledgerproof ui"""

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
from .paths import ENV_FILE, OUT, SAMPLES
from .privacy import NAMES_FILE

DEFAULT_SAMPLE = SAMPLES / "november_close"


def close_month(folder: Path, offline: bool = False, record: bool = False, quiet: bool = False,
                trace: Path | None = None, send_scans: bool = False, trust_recordings: bool = False) -> CloseResult:
    """trust_recordings: replay recorded answers that were not shipped with LedgerProof (labelled as unsigned).
    send_scans: allow unmasked pictures of scanned documents to go to Claude vision (text is always masked)."""
    import os
    prev = {k: os.environ.get(k) for k in ("LEDGERPROOF_OFFLINE", "LEDGERPROOF_SEND_SCANS", "LEDGERPROOF_TRUST_RECORDINGS")}
    if offline:   # OCR of scans must not call the API either: cache hit or honest quarantine
        os.environ["LEDGERPROOF_OFFLINE"] = "1"
    if send_scans:
        os.environ["LEDGERPROOF_SEND_SCANS"] = "1"
    if trust_recordings:
        os.environ["LEDGERPROOF_TRUST_RECORDINGS"] = "1"
    try:
        inputs = load_inputs(folder)
        e = run_deterministic(inputs)
        stage = ClaudeStage(e, Path(trace) if trace else folder / "cached_trace.json", force_offline=offline, record=record,
                            names_file=folder / NAMES_FILE)
        stage.outcome = stage.run()
    finally:   # long-lived UI/MCP processes: one offline run must not make later live runs offline
        for k, v in prev.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    result = build_result(e, "offline" if stage.offline else "live")
    result.usage = usage_of(result, stage)
    _add_ocr_tokens(result, folder)
    if not quiet:
        for entry in result.agent_log:
            mark = {"verified": "✔", "rejected": "✘"}.get(entry.get("status"), "·")
            print(f"  {mark} [{entry['actor']:>8}] {entry['message']}")
    return result


def usage_of(result: CloseResult, stage: ClaudeStage) -> dict:
    """Token economics, counted honestly: 'deterministic' = transactions Python itself resolved (matched,
    duplicate, internal) at 0 tokens; items left open go to human review and are NOT counted as resolved."""
    txs = result.inputs.statement.transactions if result.inputs.statement else []
    agent_tx = {t for m in result.matches if m.kind == "agent" and m.status == "verified" for t in m.tx_ids}
    total = len(txs)
    det = sum(1 for t in txs if t.status in ("matched", "duplicate", "internal") and t.id not in agent_tx)
    review = sum(1 for t in txs if t.status in ("missing_document", "unmatched_income"))
    return {"total_txs": total, "deterministic_txs": det, "agent_txs": len(agent_tx), "review_txs": review,
            "deterministic_pct": round(100 * det / total, 1) if total else 0.0,
            "agent_stage": getattr(stage, "outcome", ""), **_with_ocr(stage.stats, result)}


def _with_ocr(stats: dict, result: CloseResult) -> dict:
    out = dict(stats)
    out["ocr_documents"] = sum(1 for d in result.inputs.documents if "OCR" in (d.evidence.locator or ""))
    return out


def _add_ocr_tokens(result: CloseResult, folder: Path) -> None:
    """Tokens spent transcribing scans (recorded in <month>/ocr_cache.json) count toward the month's Claude usage."""
    if not result.usage.get("ocr_documents"):
        return
    try:
        from .parsers import ocr
        u = ocr.ocr_usage(ocr.cache_path_for(Path(folder)))
        result.usage["tokens_in"] += u.get("tokens_in", 0)
        result.usage["tokens_out"] += u.get("tokens_out", 0)
    except Exception:  # noqa: BLE001 - reporting only
        pass


def cmd_preview(a) -> int:
    """Print the masked data Claude would receive first. No network call, scans are not transcribed."""
    import os
    folder = Path(a.folder)
    if not folder.is_dir():
        print(f"Folder not found: {folder}", file=sys.stderr)
        return 2
    os.environ["LEDGERPROOF_OFFLINE"] = "1"
    stage = ClaudeStage(run_deterministic(load_inputs(folder)), None, force_offline=True, names_file=folder / NAMES_FILE)
    print(stage.preview())
    hidden = ", ".join(f"{n} {k}" for k, n in sorted(stage.masker.stats.items())) or "nothing"
    print(f"\nNothing was sent. Hidden: {hidden}. A name is still readable? Add it to {folder / NAMES_FILE}", file=sys.stderr)
    return 0


def cmd_run(a) -> int:
    folder = Path(a.folder)
    if not folder.is_dir():
        print(f"Folder not found: {folder}", file=sys.stderr)
        return 2
    out = Path(a.out) if a.out else OUT / f"close_{datetime.now():%Y%m%d_%H%M%S}"
    if out.exists() and any(out.iterdir()):
        print(f"Output folder is not empty, choose another: {out}", file=sys.stderr)
        return 2
    mode = "OFFLINE / CACHED TRACE" if (a.offline or not has_credentials()) else "LIVE (Claude)"
    print(f"LedgerProof · mode: {mode}\n")
    result = close_month(folder, a.offline, a.record, trace=Path(folder, a.trace) if a.trace else None,
                         send_scans=a.send_scans, trust_recordings=a.trust_recordings)
    paths = export_all(result, out)
    label = {"verified": "VERIFIED", "explained": "GAP EXPLAINED BY QUARANTINED ROWS — human review needed",
             "not_checkable": "NOT CHECKABLE (statement has no opening/closing balance)", "fail": "FAIL"}[result.balance_state]
    print(f"\nBalance: diff {result.balance_diff} → {label}")
    sts = result.inputs.statements or []
    if len(sts) > 1:
        for x in sts:
            print(f"  account {x.file} ({x.account_currency}): {x.opening_balance} + transactions − "
                  f"{x.closing_balance} = {x.balance_diff} → {x.balance_state}")
    u = result.usage
    if u.get("agent_stage") == "offline-no-trace":
        print("Agent stage: OFFLINE — NO MATCHING TRACE for these inputs; open items left for human review")
    if u.get("agent_stage") == "privacy-stop":
        print("Agent stage: STOPPED — a request could not be masked; nothing further was sent")
    if not u["total_txs"]:
        print("No transactions could be read from the statement — see the quarantine list; nothing was reconciled.")
    print(f"Python resolved {u['deterministic_txs']}/{u['total_txs']} transactions at 0 tokens "
          f"({u['deterministic_pct'] if u['total_txs'] else 'n/a'}%); {u['review_txs']} left for human review; Claude: {u['agent_txs']} linked, {u['verifier_accepts']} accepted, "
          f"{u['verifier_rejects']} rejected, {u['python_vetoes']} Python vetoes; "
          f"{u['llm_calls']} LLM calls, {u['tokens_in'] + u['tokens_out']} tokens")
    if result.coverage:
        n = lambda *st: sum(len(r.tx_ids) for r in result.coverage if r.state in st)  # noqa: E731
        print(f"ESF / AVR: {n('closed', 'covered', 'receipt')} payments documented, {n('missing', 'partial')} need a document, "
              f"{n('unsigned')} waiting for a signature, {sum(r.state == 'unpaid' for r in result.coverage)} documents without a payment here")
    for k, p in paths.items():
        print(f"  {k:>6}: {p}")
    if not (result.inputs.statement and result.inputs.statement.transactions):
        print("NO DATA — no readable bank transactions in this folder; nothing was reconciled (see quarantine).")
        return 2
    # exit 1 only when the books provably do not balance; "not checkable" / "explained" need a human, not a failure
    return 1 if result.balance_state == "fail" else 0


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


def _edge_cases() -> tuple[int, int]:
    edge = SAMPLES / "edge_cases"
    if not edge.is_dir():
        return 0, 0
    from .parsers.bank_csv import parse_statement
    files, crashes = sorted(edge.iterdir()), 0
    for f in files:
        try:
            if f.suffix == ".csv":
                parse_statement(f)
            elif f.suffix == ".pdf":
                from .parsers.invoices import parse_documents
                parse_documents(edge)
        except Exception as ex:  # the whole point: there should be none
            crashes += 1
            print(f"  CRASH {f.name}: {ex}")
    return len(files), crashes


def eval_folder(folder: Path, live: bool = False, trace: Path | None = None) -> tuple[bool, dict, CloseResult]:
    truth = json.loads((folder / "ground_truth.json").read_text(encoding="utf-8"))
    result = close_month(folder, offline=not live, quiet=True, trace=trace)   # offline by default: reproducible
    s = score(result, truth)
    sec = truth.get("security", [])
    if sec:
        bad = [c for c in sec if any(m.status == "verified" and set(c.get("tx", [])) & set(m.tx_ids)
                                     and set(c.get("docs", [])) & {d.split("#")[0] for d in m.doc_ids}
                                     for m in result.matches)]
        s["attacks_blocked"] = f"{'PASS' if not bad else 'FAIL'} ({len(sec) - len(bad)}/{len(sec)})"
    ok = (s["balance_invariant"].startswith("PASS") and s["match_precision"] == "100%"
          and s["match_recall"].startswith("100%")
          and s["tx_status_accuracy"].split("/")[0] == s["tx_status_accuracy"].split("/")[1]
          and all(not str(s.get(k, "")).startswith("FAIL") for k in
                  ("duplicate_charge_caught", "unpaid_or_mismatched_never_matched", "dirty_input_quarantined",
                   "attacks_blocked")))
    return ok, s, result


def eval_folders() -> list[Path]:
    base = SAMPLES
    months = sorted(p for p in base.iterdir() if p.is_dir() and (p / "ground_truth.json").exists())
    cases = sorted(p for p in (base / "cases").iterdir() if (p / "ground_truth.json").exists()) if (base / "cases").is_dir() else []
    return months + cases


def cmd_eval(a) -> int:
    if not a.all:
        folder = Path(a.folder) if a.folder else DEFAULT_SAMPLE
        ok, s, result = eval_folder(folder, a.live)
        print(f"LedgerProof eval · {folder.name} · mode {result.mode}")
        for k, v in s.items():
            if v:
                print(f"  {k:<34} {v}")
        n, crashes = _edge_cases()
        if n:
            print(f"  {'dirty_input_edge_cases':<34} {'PASS' if not crashes else 'FAIL'} ({n} files, {crashes} crashes)")
        return 0 if ok and not crashes else 1
    rows, all_ok = [], True
    tot = {"tx": 0, "det": 0, "tok": 0, "rej": 0, "veto": 0, "agent": 0, "review": 0}
    runs = [(f, f.name, None) for f in eval_folders()]
    runs += [(f, f"{f.name} · red-team trace", f / "redteam_trace.json")
             for f in eval_folders() if (f / "redteam_trace.json").exists() and not a.live]
    for folder, label, trace in runs:
        ok, s, r = eval_folder(folder, a.live, trace)
        all_ok &= ok
        u = r.usage
        if trace is None:   # red-team replay re-scores the same month: keep it out of the totals
            tot["tx"] += u["total_txs"]; tot["det"] += u["deterministic_txs"]
            tot["agent"] += u["agent_txs"]; tot["review"] += u["review_txs"]
            tot["tok"] += u["tokens_in"] + u["tokens_out"]; tot["rej"] += u["verifier_rejects"]; tot["veto"] += u["python_vetoes"]
        rows.append([label, "PASS" if ok else "FAIL", r.balance_state, s["tx_status_accuracy"],
                     s["match_precision"], s["match_recall"].split(" ")[0], s.get("attacks_blocked", "-").split(" ")[-1].strip("()"),
                     str(u["verifier_rejects"] + u["python_vetoes"]), f"{u['deterministic_pct']:.0f}%",
                     f"{u['tokens_in'] + u['tokens_out']:,}"])
        if not ok:
            for k in ("missed", "wrong"):
                if s.get(k):
                    print(f"  {label} {k}: {s[k]}")
    head = ["dataset", "result", "balance", "tx status", "precision", "recall", "attacks blocked",
            "rejects+vetoes", "Python-resolved", "Claude tokens"]
    w = [max(len(str(x[i])) for x in rows + [head]) for i in range(len(head))]
    line = lambda xs: "  " + "  ".join(str(x).ljust(w[i]) for i, x in enumerate(xs))
    print(f"LedgerProof eval --all · mode {'live' if a.live else 'offline (cached verified traces)'}\n")
    print(line(head)); print("  " + "  ".join("-" * x for x in w))
    for r_ in rows:
        print(line(r_))
    n, crashes = _edge_cases()
    pct = 100 * tot["det"] / tot["tx"] if tot["tx"] else 100
    print(f"\n  {len([x for x in runs if x[2] is None])} datasets · {tot['tx']} transactions · Python resolved {tot['det']} ({pct:.0f}%) at 0 tokens · "
          f"Claude linked {tot['agent']} ({tot['tok']:,} tokens) · {tot['review']} routed to human review · "
          f"{tot['rej']} verifier rejects + {tot['veto']} Python vetoes")
    print(f"  dirty_input_edge_cases: {'PASS' if not crashes else 'FAIL'} ({n} files, {crashes} crashes)")
    print(f"\n  OVERALL: {'PASS' if all_ok and not crashes else 'FAIL'}")
    return 0 if all_ok and not crashes else 1


def load_dotenv(path: Path = ENV_FILE) -> None:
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
    import logging
    logging.getLogger("pypdf").setLevel(logging.ERROR)   # broken PDFs are quarantined; no stderr noise
    ap = argparse.ArgumentParser(prog="ledgerproof", description="Local month-end close agent")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="close a month from a folder")
    r.add_argument("folder", nargs="?", default=str(DEFAULT_SAMPLE))
    r.add_argument("--out")
    r.add_argument("--offline", action="store_true", help="never call Claude; replay cached trace")
    r.add_argument("--send-scans", action="store_true",
                   help="allow sending scanned pictures to Claude for OCR; pictures cannot be masked (text always is)")
    r.add_argument("--record", action="store_true", help="live mode: save the verified trace for offline replay")
    r.add_argument("--trust-recordings", action="store_true",
                   help="offline: replay answers you recorded yourself; never use it on a folder from someone else")
    r.add_argument("--trace", help="replay another trace file in the folder, e.g. redteam_trace.json")
    pv = sub.add_parser("preview", help="print the masked data Claude would receive, without sending anything")
    pv.add_argument("folder", nargs="?", default=str(DEFAULT_SAMPLE))
    ui = sub.add_parser("ui", help="open the web page in the browser (local only)")
    ui.add_argument("--port", type=int)
    ui.add_argument("--no-browser", action="store_true")
    ev = sub.add_parser("eval", help="score against ground_truth.json")
    ev.add_argument("folder", nargs="?")
    ev.add_argument("--all", action="store_true", help="every month in sample_data/ plus sample_data/cases/, one table")
    ev.add_argument("--live", action="store_true", help="call Claude instead of replaying the cached trace (costs tokens)")
    a = ap.parse_args(argv)
    if a.cmd == "ui":
        from .launcher import run_ui
        return run_ui(a.port, not a.no_browser)
    return {"run": cmd_run, "preview": cmd_preview, "eval": cmd_eval}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
