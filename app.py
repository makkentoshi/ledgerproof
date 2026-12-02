"""LedgerProof web UI: close a month without the terminal.  Run: streamlit run app.py"""

from __future__ import annotations

import io
import shutil
import sys
import tempfile
import zipfile
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ledgerproof.agent import has_credentials  # noqa: E402
from ledgerproof.cli import close_month, load_dotenv  # noqa: E402
from ledgerproof.exporters import export_all  # noqa: E402
from ledgerproof.ui_i18n import LANGS, tr  # noqa: E402

SAMPLE_DIR = ROOT / "sample_data" / "november_close"
OUT_DIR = ROOT / "out"
ACCENT = "#0F766E"

st.set_page_config(page_title="LedgerProof", page_icon="🧾", layout="wide")
load_dotenv()

CSS = f"""
<style>
.block-container {{ padding-top: 2rem; max-width: 1100px; }}
.lp-card {{ border-radius: 14px; padding: 1.2rem 1.5rem; margin: 0.5rem 0 1.2rem; border: 1px solid; }}
.lp-card h3 {{ margin: 0 0 .7rem; font-size: 1.35rem; }}
.lp-ok {{ background:#ECFDF5; border-color:#A7F3D0; color:#065F46; }}
.lp-warn {{ background:#FFFBEB; border-color:#FDE68A; color:#92400E; }}
.lp-bad {{ background:#FEF2F2; border-color:#FECACA; color:#991B1B; }}
.lp-neutral {{ background:#F4F6F8; border-color:#D9DEE3; color:#1F2933; }}
.lp-nums {{ display:flex; gap:2.2rem; flex-wrap:wrap; }}
.lp-nums div span {{ display:block; font-size:.8rem; opacity:.75; }}
.lp-nums div b {{ font-size:1.15rem; }}
.lp-pill {{ display:inline-block; padding:.2rem .8rem; border-radius:999px; font-weight:600; font-size:.85rem; }}
.lp-live {{ background:{ACCENT}; color:#fff; }}
.lp-off {{ background:#E5E7EB; color:#374151; }}
.lp-entry {{ border-left:4px solid; padding:.5rem .9rem; margin:.45rem 0; border-radius:0 8px 8px 0; background:#F9FAFB; }}
.lp-entry.acc {{ border-color:#10B981; }} .lp-entry.rej {{ border-color:#EF4444; }} .lp-entry.inf {{ border-color:#9CA3AF; }}
.lp-entry small {{ color:#6B7280; display:block; }}
div[data-testid="stMetric"] {{ background:#F4F6F8; border-radius:12px; padding:.8rem 1rem; }}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

st.session_state.setdefault("lang", "ru")
st.session_state.setdefault("folder", "")


def money(x: Decimal | None) -> str:
    return "—" if x is None else f"{x:,.2f}".replace(",", " ")


def _use_sample() -> None:
    st.session_state["folder"] = str(SAMPLE_DIR)


# ----------------------------------------------------------------- input handling
def _classify_into(src_name: str, data: bytes, root: Path, seen: dict) -> None:
    """Place one uploaded file into the canonical layout under `root`."""
    low = src_name.lower()
    base = Path(src_name).name
    if not base or base.startswith(".") or "__MACOSX" in src_name:
        return
    if low.endswith(".csv"):
        if base.lower().startswith("fx_rates"):
            (root / "fx_rates.csv").write_bytes(data)
        elif "statement" not in seen:
            seen["statement"] = base
            (root / "statement.csv").write_bytes(data)
        else:
            seen.setdefault("extra_csv", []).append(base)
    elif low.endswith((".pdf", ".txt")):
        (root / "invoices").mkdir(exist_ok=True)
        (root / "invoices" / base).write_bytes(data)
    elif low.endswith(".eml"):
        (root / "emails").mkdir(exist_ok=True)
        (root / "emails" / base).write_bytes(data)


def build_folder_from_uploads(files) -> tuple[Path, dict]:
    root = Path(tempfile.mkdtemp(prefix="ledgerproof_"))
    seen: dict = {}
    for f in files:
        data = f.getvalue()
        if f.name.lower().endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(data)) as z:  # BadZipFile handled by caller
                for info in z.infolist():
                    if not info.is_dir():
                        _classify_into(info.filename, z.read(info), root, seen)
        else:
            _classify_into(f.name, data, root, seen)
    return root, seen


def validate_folder(folder: Path) -> str | None:
    """Return an i18n error key, or None if the folder looks usable."""
    if not folder.is_dir():
        return "err_no_folder"
    if not any(p.suffix.lower() == ".csv" and p.name.lower() != "fx_rates.csv" for p in folder.glob("*.csv")):
        return "err_no_csv"
    return None


# ----------------------------------------------------------------- pipeline
def run_pipeline(lang: str, folder_text: str, uploads, force_offline: bool) -> None:
    st.session_state.pop("run", None)
    st.session_state.pop("run_error", None)
    st.session_state.pop("run_warn", None)
    tmp_root: Path | None = None
    try:
        with st.status(tr(lang, "running"), expanded=True) as status:
            st.write(tr(lang, "st_prepare"))
            if uploads:
                try:
                    tmp_root, seen = build_folder_from_uploads(uploads)
                except zipfile.BadZipFile:
                    st.session_state["run_error"] = tr(lang, "err_bad_zip")
                    status.update(label=tr(lang, "err_bad_zip"), state="error")
                    return
                folder = tmp_root
                if seen.get("extra_csv"):
                    st.session_state["run_warn"] = tr(lang, "warn_extra_csv", name=seen.get("statement", ""))
            else:
                folder = Path(folder_text.strip().strip('"')) if folder_text.strip() else Path("")
                if not folder_text.strip():
                    folder = Path("\0nonexistent")
            err = validate_folder(folder)
            if err:
                st.session_state["run_error"] = tr(lang, err)
                status.update(label=tr(lang, err), state="error")
                return
            st.write(tr(lang, "st_process"))
            result = close_month(folder, offline=force_offline, quiet=True)
            if result.inputs.statement is None:
                st.session_state["run_error"] = tr(lang, "err_no_csv")
                status.update(label=tr(lang, "err_no_csv"), state="error")
                return
            if not result.inputs.statement.transactions:
                st.session_state["run_error"] = tr(lang, "err_no_statement")
                status.update(label=tr(lang, "err_no_statement"), state="error")
                return
            st.write(tr(lang, "st_export"))
            run_dir = OUT_DIR / f"ui_{datetime.now():%Y%m%d_%H%M%S}"
            paths = export_all(result, run_dir)
            files = {
                "xlsx": Path(paths["xlsx"]).read_bytes(),
                "csv": Path(paths["csv"]).read_bytes(),
                "html": Path(paths["html"]).read_bytes(),
            }
            drafts: dict[str, bytes] = {}
            dfolder = Path(paths["drafts"])
            if dfolder.is_dir():
                for p in sorted(dfolder.glob("*.eml")):
                    drafts[p.name] = p.read_bytes()
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                for name, data in drafts.items():
                    z.writestr(name, data)
            st.session_state["run"] = {
                "result": result, "run_dir": str(run_dir), "files": files,
                "drafts": drafts, "drafts_zip": buf.getvalue(), "forced_offline": force_offline,
            }
            status.update(label=tr(lang, "st_done"), state="complete", expanded=False)
    except Exception:  # noqa: BLE001 - never show a traceback to the user
        st.session_state["run_error"] = tr(lang, "err_generic")
    finally:
        if tmp_root is not None:
            shutil.rmtree(tmp_root, ignore_errors=True)


# ----------------------------------------------------------------- rendering
def render_balance(lang: str, result) -> None:
    s = result.inputs.statement
    total = sum((t.amount for t in s.transactions), Decimal("0"))
    cur = s.account_currency
    diff = money(abs(result.balance_diff))
    state = result.balance_state
    cls, title = {
        "verified": ("lp-ok", tr(lang, "balance_ok")),
        "explained": ("lp-warn", tr(lang, "balance_explained", diff=diff)),
        "not_checkable": ("lp-neutral", tr(lang, "balance_nocheck")),
    }.get(state, ("lp-bad", tr(lang, "balance_fail", diff=diff)))
    icon = {"lp-ok": "✅", "lp-warn": "⚠️", "lp-bad": "⛔"}.get(cls, "ℹ️")
    st.markdown(
        f"""<div class="lp-card {cls}"><h3>{icon} {title}</h3><div class="lp-nums">
        <div><span>{tr(lang, 'opening')}</span><b>{money(s.opening_balance)} {cur}</b></div>
        <div><span>{tr(lang, 'sum_tx')}</span><b>{money(total)} {cur}</b></div>
        <div><span>{tr(lang, 'closing')}</span><b>{money(s.closing_balance)} {cur}</b></div>
        <div><span>{tr(lang, 'diff')}</span><b>{money(result.balance_diff)} {cur}</b></div>
        </div></div>""",
        unsafe_allow_html=True,
    )


def render_kpis(lang: str, result) -> None:
    txs = result.inputs.statement.transactions
    count = lambda s: sum(1 for t in txs if t.status == s)  # noqa: E731
    items = [
        ("kpi_ops", len(txs)), ("kpi_matched", count("matched")), ("kpi_dups", count("duplicate")),
        ("kpi_missing", count("missing_document")),
        ("kpi_unpaid", sum(1 for i in result.issues if i.kind == "unpaid_document")),
        ("kpi_quarantine", len(result.inputs.quarantine)),
    ]
    # two rows of three so labels are never truncated on laptop widths
    for row in (items[:3], items[3:]):
        for col, (key, val) in zip(st.columns(3), row):
            col.metric(tr(lang, key), val)


def _ev_line(lang: str, ev_list) -> str:
    if not ev_list:
        return ""
    parts = [f"`{e.file}` · {e.locator}" + (f" — «{e.quote}»" if e.quote else "") for e in ev_list[:2]]
    return f"{tr(lang, 'evidence_prefix')}: " + "; ".join(parts)


def render_actions(lang: str, run: dict) -> None:
    result = run["result"]
    txs = {t.id: t for t in result.inputs.statement.transactions}
    order = {"duplicate_charge": 0, "missing_document": 1, "unpaid_document": 2, "quarantine": 3}
    issues = sorted(result.issues, key=lambda i: order.get(i.kind, 4))
    st.subheader(tr(lang, "todo_title"))
    shown = 0
    for n, i in enumerate(issues):
        if i.kind == "amount_mismatch":
            continue  # already expressed by the balance card
        shown += 1
        t = txs.get(i.tx_ids[0]) if i.tx_ids else None
        cur = t.currency if t else ""
        with st.container(border=True):
            if i.kind == "duplicate_charge" and t:
                orig = i.tx_ids[1] if len(i.tx_ids) > 1 else "—"
                st.markdown("🔁 " + tr(lang, "todo_dup", desc=t.description, amount=money(abs(t.amount)),
                                      cur=cur, date=f"{t.date:%d.%m}", orig=orig))
                for name, data in run["drafts"].items():
                    if name.startswith("dispute_duplicate_") and any(x in name for x in i.tx_ids):
                        st.download_button(tr(lang, "todo_dup_btn"), data, file_name=name,
                                           mime="message/rfc822", key=f"dl_dispute_{n}")
                        break
            elif i.kind == "missing_document" and t:
                st.markdown("📄 " + tr(lang, "todo_missing", desc=t.description, amount=money(abs(t.amount)),
                                      cur=cur, date=f"{t.date:%d.%m}"))
            elif i.kind == "unpaid_document":
                st.markdown("💸 " + tr(lang, "todo_unpaid", doc=", ".join(i.doc_ids), amount=money(i.amount),
                                      cur=next((d.currency for d in result.inputs.documents if d.id in i.doc_ids), "")))
            elif i.kind == "quarantine":
                ev = i.evidence[0] if i.evidence else None
                where = f"{ev.file}, {ev.locator}" if ev else "—"
                reason = i.message.split("—", 1)[-1].strip()
                st.markdown("🚧 " + tr(lang, "todo_quarantine", where=where, reason=reason))
            else:
                st.markdown("• " + tr(lang, "todo_other", msg=i.message))
            line = _ev_line(lang, i.evidence)
            if line:
                st.caption(line)
    if not shown:
        st.success(tr(lang, "todo_empty"))


def _verdict(lang: str, m) -> str:
    if m is None:
        return tr(lang, "verdict_none")
    if m.status == "rejected":
        return "❌ " + tr(lang, "verdict_rejected")
    if m.kind == "agent":
        return "✅ " + tr(lang, "verdict_accepted")
    return tr(lang, "verdict_rule")


def render_ops(lang: str, result) -> None:
    txs = result.inputs.statement.transactions
    by_tx: dict[str, object] = {}
    for m in result.matches:
        for tid in m.tx_ids:
            if tid not in by_tx or m.status != "rejected":
                by_tx[tid] = m
    chips = {"matched": "🟢", "duplicate": "🔴", "missing_document": "🟠", "unmatched_income": "🟡", "internal": "⚪"}
    statuses = ["matched", "duplicate", "missing_document", "unmatched_income", "internal"]
    label = {s: tr(lang, f"st_{s}") for s in statuses}
    chosen = st.multiselect(tr(lang, "filter_status"), statuses, format_func=lambda s: f"{chips[s]} {label[s]}",
                            key="status_filter", placeholder=tr(lang, "filter_all"))
    rows = []
    for t in txs:
        if chosen and t.status not in chosen:
            continue
        m = by_tx.get(t.id)
        rows.append({
            tr(lang, "col_id"): t.id,
            tr(lang, "col_date"): f"{t.date:%d.%m.%Y}",
            tr(lang, "col_desc"): t.description,
            tr(lang, "col_amount"): f"{money(t.amount)} {t.currency}",
            tr(lang, "col_status"): f"{chips.get(t.status, '')} {label.get(t.status, t.status or '')}",
            tr(lang, "col_docs"): ", ".join(m.doc_ids) if m and m.status != "rejected" else "",
            tr(lang, "col_kind"): tr(lang, f"kind_{m.kind}") if m and m.status != "rejected" else "",
            tr(lang, "col_verdict"): _verdict(lang, m),
        })
    st.dataframe(rows, use_container_width=True, hide_index=True)


def render_agent(lang: str, result) -> None:
    entries = [e for e in result.agent_log if e.get("actor") in ("proposer", "verifier", "system")]
    if not entries:
        st.info(tr(lang, "agent_empty"))
        return
    for e in entries:
        status = e.get("status")
        cls = "acc" if status == "verified" else "rej" if status == "rejected" else "inf"
        mark = {"acc": "✅ " + tr(lang, "accepted"), "rej": "❌ " + tr(lang, "rejected")}.get(cls, "")
        actor = tr(lang, f"actor_{e['actor']}")
        msg = str(e.get("message", "")).replace("<", "&lt;").replace(">", "&gt;")
        st.markdown(f'<div class="lp-entry {cls}"><small>#{e.get("step", "")} · {actor} {mark}</small>{msg}</div>',
                    unsafe_allow_html=True)


def render_evidence(lang: str, result) -> None:
    if not result.matches:
        st.info(tr(lang, "evidence_empty"))
        return
    for m in result.matches:
        icon = "❌" if m.status == "rejected" else "✅"
        head = f"{icon} {', '.join(m.tx_ids)} ↔ {', '.join(m.doc_ids)} · {tr(lang, f'kind_{m.kind}')}"
        with st.expander(head, expanded=False):
            st.write(m.explanation)
            if m.verifier_reason:
                st.caption(f"{tr(lang, 'reason')}: {m.verifier_reason}")
            for ev in m.evidence:
                st.markdown(f"- `{ev.file}` · {ev.locator}: «{ev.quote}»")


def render_downloads(lang: str, run: dict) -> None:
    f = run["files"]
    c = st.columns(4)
    c[0].download_button(tr(lang, "dl_xlsx"), f["xlsx"], "monthly_close.xlsx",
                         "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="dl_xlsx")
    c[1].download_button(tr(lang, "dl_csv"), f["csv"], "accounting_import.csv", "text/csv", key="dl_csv")
    c[2].download_button(tr(lang, "dl_drafts"), run["drafts_zip"], "drafts.zip", "application/zip", key="dl_drafts",
                         disabled=not run["drafts"])
    c[3].download_button(tr(lang, "dl_html"), f["html"], "report.html", "text/html", key="dl_html")
    st.caption(tr(lang, "dl_where", path=run["run_dir"]))


# ----------------------------------------------------------------- page
with st.sidebar:
    st.radio("Язык / Тіл", list(LANGS), format_func=LANGS.get, key="lang", horizontal=True)
lang = st.session_state["lang"]

live_available = has_credentials()
head_l, head_r = st.columns([3, 1])
head_l.title("🧾 " + tr(lang, "app_title"))
head_l.write(tr(lang, "tagline"))
force_offline = head_r.checkbox(tr(lang, "force_offline"), key="force_offline", help=tr(lang, "force_offline_help"))
is_live = live_available and not force_offline
head_r.markdown(
    f'<span class="lp-pill {"lp-live" if is_live else "lp-off"}">{tr(lang, "mode_live" if is_live else "mode_offline")}</span>',
    unsafe_allow_html=True,
)

st.subheader(tr(lang, "step_input"))
c1, c2 = st.columns([4, 1], vertical_alignment="bottom")
c1.text_input(tr(lang, "folder_label"), key="folder", help=tr(lang, "folder_help"))
c2.button(tr(lang, "sample_btn"), key="btn_sample", on_click=_use_sample, use_container_width=True)
st.caption(tr(lang, "or_upload"))
uploads = st.file_uploader(tr(lang, "upload_label"), accept_multiple_files=True,
                           type=["csv", "pdf", "txt", "eml", "zip"], key="uploads")

if st.button(tr(lang, "run_btn"), key="btn_run", type="primary"):
    run_pipeline(lang, st.session_state["folder"], uploads, force_offline)

if st.session_state.get("run_error"):
    st.error(st.session_state["run_error"])
if st.session_state.get("run_warn"):
    st.warning(st.session_state["run_warn"])

run = st.session_state.get("run")
if not run:
    if not st.session_state.get("run_error"):
        st.info(tr(lang, "hint_start"))
else:
    res = run["result"]
    st.divider()
    render_balance(lang, res)
    render_kpis(lang, res)
    st.write("")
    render_actions(lang, run)
    st.write("")
    tabs = st.tabs([tr(lang, "tab_ops"), tr(lang, "tab_agent"), tr(lang, "tab_evidence"), tr(lang, "tab_downloads")])
    with tabs[0]:
        render_ops(lang, res)
    with tabs[1]:
        render_agent(lang, res)
    with tabs[2]:
        render_evidence(lang, res)
    with tabs[3]:
        render_downloads(lang, run)
