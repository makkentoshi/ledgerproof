"""LedgerProof web UI: close a month without the terminal.  Run: streamlit run app.py"""

from __future__ import annotations

import html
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
if (ROOT / "ledgerproof").is_dir() and str(ROOT) not in sys.path:      # a source folder; an installed package is found anyway
    sys.path.insert(0, str(ROOT))

from ledgerproof.agent import has_credentials  # noqa: E402
from ledgerproof.privacy import NAMES_FILE  # noqa: E402
from ledgerproof.cli import close_month, load_dotenv  # noqa: E402
from ledgerproof.exporters import export_all  # noqa: E402
from ledgerproof.exporters._common import COVERAGE_LABELS  # noqa: E402
from ledgerproof.exporters.eml_drafter import request_text  # noqa: E402
from ledgerproof.parsers.bank_1c import is_1c_bytes  # noqa: E402
from ledgerproof.parsers.closing_docs import is_register_bytes  # noqa: E402
from ledgerproof.parsers.loader import is_statement_file  # noqa: E402
from ledgerproof.paths import OUT  # noqa: E402
from ledgerproof.ui_i18n import DEFAULT_LANG, LANGS, tr  # noqa: E402
from ledgerproof.ui_visuals import ISSUE_STYLE, avatar, cur_chip, icon, is_ocr, src_icon, tile  # noqa: E402

SAMPLE_DIR = ROOT / "sample_data" / "november_close"
OUT_DIR = OUT
ASSETS = ROOT / "assets"

# Brand tokens (Figma "LedgerProof — Brand & UI"): sky gradient, white cards, ink pills, lime highlight.
C = {"ink": "#0B0F14", "blue": "#1F7AE0", "lime": "#D6F35B", "ok": "#15803D", "bad": "#DC2626", "warn": "#B45309"}
MARK_SVG = (  # video logo: an equals sign whose top bar turns into a tick — "it balances, and it's proven"
    '<svg width="34" height="26" viewBox="4 10 57 37" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<path d="M9 26 H37 L43.5 32.5 L56 15" stroke="#D6F35B" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>'
    '<path d="M9 42 H55" stroke="#D6F35B" stroke-width="7" stroke-linecap="round"/></svg>'
)

_icon = ASSETS / "logo-mark.png"
_HERO = ASSETS / "landing-hero.jpg"
HERO_URI = ("data:image/jpeg;base64," + __import__("base64").b64encode(_HERO.read_bytes()).decode()) if _HERO.exists() else ""
st.set_page_config(page_title="LedgerProof — Close the month. Prove every line.",
                   page_icon=str(_icon) if _icon.exists() else "🧾", layout="wide")
load_dotenv()

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=Inter:wght@400;500;600;700&family=Manrope:wght@700&family=JetBrains+Mono:wght@400;500&display=swap');
:root {
  --ink:#0B0F14; --ink2:#1F2937; --mut:#6B7280; --line:rgba(15,23,42,.08); --card:#FFFFFF; --soft:#F3F6FA;
  --blue:#1F7AE0; --lime:#D6F35B; --lime-ink:#3D5200;
  --ok:#15803D; --ok-bg:#DCFCE7; --bad:#DC2626; --bad-bg:#FEE2E2; --warn:#B45309; --warn-bg:#FEF3C7;
  --sans:'Inter', system-ui, sans-serif; --serif:'Instrument Serif', Georgia, serif; --mono:'JetBrains Mono', ui-monospace, monospace;
  --shadow: 0 1px 2px rgba(15,23,42,.04), 0 12px 32px -12px rgba(15,23,42,.18);
}
html, body, .stApp, .stMarkdown, p, label, li, button, input, textarea { font-family: var(--sans); }
.stApp { background:#fff; }
[data-testid="stMain"] { background-attachment: local !important; background:
  radial-gradient(900px 420px at 72% 8%, rgba(255,255,255,.35), transparent 70%),
  linear-gradient(180deg, #3E9BF0 0px, #7FC0F7 380px, #CFE7FC 680px, #F4F9FE 980px, #FFFFFF 1300px); }
header[data-testid="stHeader"] { background: transparent; height: 0; }
div[data-testid="stToolbar"], div[data-testid="stDecoration"] { display:none; }
.block-container { padding-top: 1.1rem; padding-bottom: 4rem; max-width: 1160px; }
code { font-family: var(--mono) !important; background: var(--soft) !important; color: var(--ink) !important; font-size:.8em !important; border-radius:5px; }

/* nav pill */
.lp-nav { display:flex; align-items:center; justify-content:space-between; gap:1rem; padding:.55rem .6rem .55rem 1rem;
  background: linear-gradient(180deg,#1A1F27,#0B0F14); border-radius: 999px; box-shadow: 0 10px 30px -10px rgba(11,15,20,.55); }
.lp-brand { display:flex; align-items:center; gap:.65rem; color:#EEF1E8; font-family:'Manrope', var(--sans); font-weight:700; font-size:1.15rem; letter-spacing:-.04em; }
.lp-mode { display:inline-flex; align-items:center; gap:.45rem; padding:.42rem .9rem; border-radius:999px; font-size:.78rem; font-weight:500;
  background: rgba(255,255,255,.08); color:#D1D5DB; border:1px solid rgba(255,255,255,.12); white-space:nowrap; }
.lp-mode .dot { width:7px; height:7px; border-radius:50%; background:#9CA3AF; }
.lp-mode.live { background: var(--lime); color: var(--ink); border-color: var(--lime); }
.lp-mode.live .dot { background: #3D7A00; animation: lp-pulse 1.8s infinite; }
@keyframes lp-pulse { 0% { box-shadow:0 0 0 0 rgba(61,122,0,.5);} 70% { box-shadow:0 0 0 7px rgba(61,122,0,0);} 100% { box-shadow:0 0 0 0 rgba(61,122,0,0);} }

/* settings row under nav */
div[data-testid="stRadio"] label p, div[data-testid="stCheckbox"] label p { color: #fff !important; font-size:.82rem !important; }
div[data-testid="stRadio"] > label { display:none; }

/* hero */
.lp-hero { text-align:center; padding: 3.2rem 0 1.6rem; color:#fff; }
.lp-eyebrow { display:inline-block; font-size:.78rem; font-weight:500; padding:.35rem .85rem; border-radius:999px;
  background: rgba(255,255,255,.22); border:1px solid rgba(255,255,255,.35); color:#fff; backdrop-filter: blur(6px); }
.lp-hero h1 { font-family: var(--sans) !important; font-weight:600 !important; font-size: 4.1rem !important; line-height:1.02 !important;
  letter-spacing:-.045em !important; color:#fff !important; margin:.9rem 0 .7rem !important; padding:0 !important; }
.lp-hero h1 i, .lp-res h1 i { font-family: var(--serif); font-weight:400; letter-spacing:-.01em; }
.lp-hero p { max-width: 640px; margin: 0 auto; font-size: 1.05rem; line-height:1.55; color: rgba(255,255,255,.88); }

/* cards */
.lp-card { background: var(--card); border-radius: 22px; padding: 1.25rem 1.35rem; box-shadow: var(--shadow); border:1px solid rgba(255,255,255,.7); height:100%; }
div[class*="st-key-card"] { background: var(--card) !important; border: 1px solid var(--line) !important; border-radius: 22px !important; box-shadow: var(--shadow); }
.lp-t { font-size:1.02rem; font-weight:600; color: var(--ink); letter-spacing:-.01em; }
.lp-s { font-size:.86rem; color: var(--mut); line-height:1.5; margin-top:.2rem; }
.lp-how { display:grid; grid-template-columns: repeat(3, 1fr); gap:14px; margin-top: 14px; }
.lp-how .ic { width:38px; height:38px; border-radius:11px; display:grid; place-items:center; font-weight:700; margin-bottom:.9rem; font-size:1rem; }
.lp-how .n { font-size: 2.4rem; font-weight:600; letter-spacing:-.04em; color: var(--ink); line-height:1; margin-bottom:.6rem; }

/* results header */
.lp-res { color:#fff; padding: 2.2rem 0 1.3rem; }
.lp-res h1 { font-family: var(--sans) !important; font-weight:600 !important; font-size: 3rem !important; letter-spacing:-.04em !important;
  color:#fff !important; margin:.7rem 0 .3rem !important; padding:0 !important; line-height:1.05 !important; }
.lp-res p { color: rgba(255,255,255,.88); margin:0; font-size:.98rem; }

/* bento */
.lp-bento { display:grid; grid-template-columns: 1.35fr 1fr 1fr; gap:14px; }
.lp-big { font-size: 3.6rem; font-weight:600; letter-spacing:-.05em; line-height:1; color: var(--ink); margin: .9rem 0 .4rem; font-variant-numeric: tabular-nums; }
.lp-big small { font-size: 1.05rem; font-weight:500; letter-spacing:0; color: var(--mut); margin-left:.35rem; }
.lp-row { display:flex; justify-content:space-between; align-items:center; }
.lp-chip { display:inline-flex; align-items:center; gap:.35rem; font-size:.72rem; font-weight:600; letter-spacing:.04em; text-transform:uppercase;
  padding:.28rem .6rem; border-radius:999px; background: var(--soft); color: var(--ink2); white-space:nowrap; }
.lp-chip.ok { background: var(--ok-bg); color: var(--ok); } .lp-chip.bad { background: var(--bad-bg); color: var(--bad); }
.lp-chip.warn { background: var(--warn-bg); color: var(--warn); } .lp-chip.lime { background: var(--lime); color: var(--ink); }
.lp-eq { display:grid; grid-template-columns: repeat(3,1fr); gap:.5rem; margin-top:.9rem; padding-top:.8rem; border-top:1px dashed var(--line); }
.lp-eq span { display:block; font-size:.72rem; color: var(--mut); }
.lp-eq b { font-weight:600; font-size:.92rem; color: var(--ink); font-variant-numeric: tabular-nums; white-space:nowrap; }
.lp-bar { display:flex; height:10px; border-radius:999px; overflow:hidden; background: var(--soft); margin:.2rem 0 .6rem; }
.lp-bar i { display:block; background: var(--ink); } .lp-bar i.c { background: var(--blue); } .lp-bar i.h { background: #F59E0B; }
.lp-leg { display:flex; flex-wrap:wrap; gap:.35rem .9rem; font-size:.8rem; color: var(--ink2); }
.lp-leg span::before { content:""; display:inline-block; width:8px; height:8px; border-radius:2px; margin-right:.35rem; background: var(--ink); }
.lp-leg span.c::before { background: var(--blue); } .lp-leg span.h::before { background:#F59E0B; }
.lp-mode.warn { background:#FEF3C7; color:#92400E; border-color:#F59E0B; } .lp-mode.warn .dot { background:#F59E0B; }
.lp-stats { display:flex; flex-wrap:wrap; gap:8px; margin: 14px 0 6px; }
.lp-stats span { background: rgba(255,255,255,.9); border:1px solid var(--line); border-radius:999px; padding:.38rem .85rem; font-size:.84rem; color: var(--ink2); }
.lp-stats b { font-weight:600; color: var(--ink); margin-right:.25rem; }

/* alert */
.lp-alert { background:#fff; border:1.5px solid #FCA5A5; border-radius:18px; padding:.85rem 1.1rem; margin: 10px 0 4px; box-shadow: var(--shadow); }
.lp-alert .h { display:flex; align-items:center; gap:.5rem; font-weight:600; color: var(--bad); font-size:.9rem; margin-bottom:.35rem; }
.lp-alert .i { display:grid; grid-template-columns: 230px 1fr; gap:.8rem; padding:.45rem 0; border-top:1px solid #FEE2E2; font-size:.86rem; color: var(--ink2); }
.lp-alert .i .k { font-size:.72rem; font-weight:600; letter-spacing:.04em; text-transform:uppercase; color: var(--bad); padding-top:.1rem; }
.lp-alert code { background: var(--bad-bg) !important; }

/* tabs (shadcn-style) */
div[role="tablist"] { background: rgba(255,255,255,.75); border:1px solid var(--line); border-radius: 14px; padding: 4px; gap: 2px;
  width: fit-content; margin-top: 18px; box-shadow: var(--shadow); border-bottom: 1px solid var(--line) !important; }
div[data-testid="stTab"] { border-radius: 10px !important; padding: .5rem 1.05rem !important; border: none !important; }
div[data-testid="stTab"][aria-selected="true"] { background: var(--ink) !important; }
div[data-testid="stTab"][aria-selected="true"] p { color:#fff !important; }
div[data-testid="stTab"] p { font-weight: 500; font-size: .9rem; color: var(--ink2); }
div[role="tablist"] + div, div[role="tablist"] > span { border: none !important; }
.lp-h2 { font-size:1.45rem; font-weight:600; letter-spacing:-.03em; color: var(--ink); margin: .9rem 0 .15rem; }
.lp-h2 i { font-family: var(--serif); font-weight:400; }
.lp-sub { color: var(--mut); font-size:.9rem; margin-bottom: .9rem; max-width: 760px; }

/* inbox (exceptions) */
.lp-todo { display:grid; grid-template-columns: 150px 1fr; gap: .9rem; align-items:start; }
.lp-todo .m { color: var(--ink); font-size:.93rem; line-height:1.45; }

/* raw evidence */
.lp-src { display:grid; grid-template-columns: 96px 1fr; gap:.6rem; font-size:.78rem; line-height:1.45; padding:.2rem 0; }
.lp-src .w { color: var(--mut); font-size:.7rem; font-weight:600; text-transform:uppercase; letter-spacing:.05em; padding-top:.3rem; }
.lp-src .q { font-family: var(--mono); color: var(--ink); background: var(--soft); border-radius:8px; padding:.3rem .55rem; word-break: break-word; }
.lp-src .q small { display:block; font-family: var(--sans); color: var(--mut); font-size:.7rem; }
.lp-raw { padding: .7rem 1rem .75rem; border-bottom: 1px solid var(--line); }
.lp-raw .t { font-size:.7rem; font-weight:600; letter-spacing:.06em; text-transform:uppercase; color: var(--mut); margin-bottom:.25rem; }

/* trace */
.lp-pipe { display:grid; grid-template-columns: 1fr 22px 1fr 22px 1fr; align-items:stretch; gap:.35rem; margin:.2rem 0 1rem; }
.lp-pipe .b { background:#fff; border:1px solid var(--line); border-radius:14px; padding:.6rem .8rem; }
.lp-pipe .b b { display:block; font-size:.86rem; font-weight:600; color: var(--ink); }
.lp-pipe .b span { font-size:.76rem; color: var(--mut); }
.lp-pipe .a { color: var(--mut); align-self:center; text-align:center; }
.lp-feed { background:#fff; border:1px solid var(--line); border-radius:18px; margin: 0 0 12px; overflow:hidden; box-shadow: var(--shadow); }
.lp-feed.rej { border: 2px solid var(--bad); }
.lp-feed .hd { display:flex; justify-content:space-between; align-items:center; padding:.7rem 1rem; border-bottom:1px solid var(--line); }
.lp-feed .pair { font-weight:600; color: var(--ink); font-size:.95rem; }
.lp-step { display:grid; grid-template-columns: 26px 1fr; gap:.7rem; padding:.65rem 1rem; }
.lp-step + .lp-step { border-top: 1px solid var(--line); }
.lp-step .ic { width:26px; height:26px; border-radius:8px; display:grid; place-items:center; font-size:.75rem; font-weight:600; color:#fff; background: var(--ink); }
.lp-step.p .ic { background: var(--blue); } .lp-step.v.acc .ic { background: var(--ok); } .lp-step.v.rej .ic { background: var(--bad); }
.lp-step .lb { font-size:.7rem; font-weight:600; letter-spacing:.05em; text-transform:uppercase; color: var(--mut); }
.lp-step .tx { font-size:.88rem; color: var(--ink2); line-height:1.5; }
.lp-step.c .tx { font-family: var(--mono); font-size:.82rem; }
.lp-verdict { font-size:.7rem; font-weight:700; letter-spacing:.06em; padding:.12rem .45rem; border-radius:6px; margin-right:.4rem; color:#fff; }
.lp-verdict.acc { background: var(--ok); } .lp-verdict.rej { background: var(--bad); }
.lp-rule { font-family: var(--mono); font-size:.78rem; color: var(--ink2); line-height:1.75; }
.lp-rule b { color: var(--ok); }
.lp-entry { border-left:3px solid var(--line); padding:.35rem .8rem; margin:.3rem 0; font-size:.85rem; background: var(--soft); border-radius: 0 10px 10px 0; }
.lp-entry.acc { border-color: var(--ok); } .lp-entry.rej { border-color: var(--bad); }
.lp-entry small { color: var(--mut); display:block; font-size:.7rem; font-weight:600; text-transform:uppercase; letter-spacing:.04em; }

/* widgets */
.stButton > button, .stDownloadButton > button { border-radius: 999px; font-weight: 500; border:1px solid var(--line); background:#fff; color: var(--ink); padding: .5rem 1.15rem; }
.stButton > button[kind="primary"] { background: var(--ink); border-color: var(--ink); color:#fff; box-shadow: 0 8px 20px -8px rgba(11,15,20,.6); }
.stButton > button[kind="primary"]:hover { background:#252B35; border-color:#252B35; color:#fff; }
.stButton > button:hover, .stDownloadButton > button:hover { border-color: var(--blue); color: var(--blue); }
.stDownloadButton > button { width:100%; justify-content:flex-start; border-radius: 14px; padding: .8rem 1rem; }
div[data-testid="stTextInput"] input { background: var(--soft); border-radius: 12px; font-size:.86rem; }
div[data-testid="stTextInput"] div[data-baseweb="input"] { border-radius: 12px; border-color: transparent; }
div[data-testid="stFileUploaderDropzone"] { background: var(--soft); border: 1.5px dashed rgba(15,23,42,.15); border-radius: 16px; }
div[data-testid="stExpander"] details { background:#fff; border:1px solid var(--line); border-radius: 16px; }
div[data-testid="stAlertContainer"] { background:#fff; border:1px solid var(--line); border-radius: 14px; color: var(--ink2); }
div[data-testid="stDataFrame"] { border-radius: 14px; overflow:hidden; border:1px solid var(--line); }
/* motion (stageshow-style entrances; off for reduced motion) */
@keyframes lp-up { from { opacity:0; transform: translateY(16px) scale(.985); } to { opacity:1; transform:none; } }
@keyframes lp-float { 0%,100% { transform: translateY(0); } 50% { transform: translateY(-8px); } }
.lp-hero > *, .lp-res > *, .lp-card, .lp-feed, .lp-alert, .lp-stats span, .lp-pipe .b, div[class*="st-key-card"] { animation: lp-up .6s cubic-bezier(.22,1,.36,1) both; }
.lp-hero > *:nth-child(2) { animation-delay: .06s; } .lp-hero > *:nth-child(3) { animation-delay: .12s; } .lp-hero > *:nth-child(4) { animation-delay: .18s; }
.lp-bento .lp-card:nth-child(2), .lp-how .lp-card:nth-child(2), .lp-pipe .b:nth-child(3) { animation-delay: .08s; }
.lp-bento .lp-card:nth-child(3), .lp-how .lp-card:nth-child(3), .lp-pipe .b:nth-child(5) { animation-delay: .16s; }
.lp-stats span:nth-child(n+2) { animation-delay: .05s; } .lp-stats span:nth-child(n+4) { animation-delay: .1s; }
.lp-heroimg img { animation: lp-float 7s ease-in-out infinite; }
.lp-card, .lp-feed, div[class*="st-key-card"] { transition: transform .25s cubic-bezier(.22,1,.36,1), box-shadow .25s; }
.lp-card:hover, .lp-feed:hover { transform: translateY(-3px); box-shadow: 0 2px 4px rgba(15,23,42,.05), 0 22px 44px -16px rgba(15,23,42,.28); }
.stButton > button[kind="primary"] { transition: transform .18s, box-shadow .18s, background .18s; }
.stButton > button[kind="primary"]:hover { transform: translateY(-1px); }
@media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation: none !important; transition: none !important; } }

/* CTA + Krafft-style footer */
.lp-cta { text-align:center; padding: 4.5rem 0 2.5rem; }
.lp-pill { display:inline-block; font-size:.8rem; padding:.3rem .8rem; border-radius:999px; border:1px solid var(--line); background:#fff; color: var(--ink2); }
.lp-cta h2 { font-family: var(--sans) !important; font-weight:600 !important; font-size:2.9rem !important; letter-spacing:-.045em !important;
  line-height:1.05 !important; color: var(--ink) !important; margin:.8rem 0 .6rem !important; padding:0 !important; }
.lp-cta h2 i { font-family: var(--serif); font-weight:400; letter-spacing:-.01em; }
.lp-cta p { color: var(--mut); max-width: 560px; margin: 0 auto; font-size:.95rem; }
.lp-footer { position:relative; margin: 1rem calc(50% - 50vw) -4rem; width:100vw; overflow:hidden; color:#fff;
  background: radial-gradient(140% 100% at 50% 100%, #1D4ED8 0%, #2563EB 45%, #3B82F6 68%, rgba(59,130,246,0) 100%); padding: 11rem 0 0; }
.lp-fgrid { max-width:1160px; margin:0 auto; padding: 0 1rem; display:grid; grid-template-columns: 1.6fr 1fr 1fr 1.3fr; gap: 1.5rem; }
.lp-fgrid b { display:block; font-weight:600; font-size:.88rem; margin-bottom:.6rem; }
.lp-fgrid span { display:block; font-size:.84rem; color: rgba(255,255,255,.82); margin:.25rem 0; }
.lp-fbrand { display:flex; align-items:center; gap:.6rem; font-family:'Manrope', var(--sans); font-weight:700; font-size:1.6rem; letter-spacing:-.04em; }
.lp-ftag { color: rgba(255,255,255,.85); margin-top:.4rem; font-size:.95rem; }
.lp-giant { display:flex; align-items:flex-end; gap: 2.2vw; max-width:1300px; margin: 3.5rem auto 0; padding: 0 1rem; transform: translateY(18%); }
.lp-giant .word { font-family:'Manrope', var(--sans); font-weight:700; font-size: 13.2vw; line-height:.82; letter-spacing:-.06em; color:#fff; }
.lp-giant .tilebig { flex:none; width: 11.5vw; height: 11.5vw; border-radius: 26%; background: rgba(255,255,255,.28); display:grid; place-items:center;
  box-shadow: inset 0 0 0 1px rgba(255,255,255,.35); margin-bottom: 1vw; }
.lp-giant .inner { width: 72%; height: 72%; border-radius: 24%; background: #0B0F14; display:grid; place-items:center; padding: 16%;
  box-shadow: 0 20px 40px -10px rgba(0,0,0,.35); }
.lp-giant .inner svg { width:100%; height:auto; }

/* visuals */
.lp-heroimg { margin: .6rem auto -150px; max-width: 980px; position:relative; z-index:0; pointer-events:none; }
.lp-heroimg img { width:100%; display:block; border-radius: 28px;
  -webkit-mask-image: radial-gradient(ellipse 62% 58% at 50% 62%, #000 45%, transparent 100%);
          mask-image: radial-gradient(ellipse 62% 58% at 50% 62%, #000 45%, transparent 100%); }
div[class*="st-key-card_input"] { position:relative; z-index:2; }
.lp-tile { display:inline-grid; place-items:center; border-radius:12px; flex:none; }
.lp-av { display:inline-grid; place-items:center; border-radius:50%; font-weight:700; flex:none; letter-spacing:-.02em; line-height:1; }
.lp-cur { display:inline-flex; align-items:center; gap:.25rem; font-size:.7rem; font-weight:600; padding:.12rem .45rem; border-radius:999px; vertical-align:middle; }
.lp-cur b { font-size:.8rem; }
.lp-ocr { display:inline-flex; align-items:center; gap:.2rem; font-family: var(--sans); font-size:.62rem; font-weight:700; letter-spacing:.06em;
  background:#EDE9FE; color:#6D28D9; padding:.08rem .4rem; border-radius:5px; margin-left:.35rem; vertical-align:middle; }
.lp-src .w { display:flex; align-items:flex-start; gap:.35rem; }
.lp-stats span { display:inline-flex; align-items:center; gap:.4rem; }
.lp-stats span svg { opacity:.75; }
.lp-issue { display:grid; grid-template-columns: 48px 1fr; gap: .9rem; align-items:start; }
.lp-issue .head { display:flex; align-items:center; gap:.6rem; flex-wrap:wrap; margin-bottom:.3rem; }
.lp-issue .who { font-weight:600; color: var(--ink); font-size:.95rem; }
.lp-issue .amt { margin-left:auto; font-weight:600; font-variant-numeric: tabular-nums; color: var(--ink); white-space:nowrap; display:flex; gap:.4rem; align-items:center; }
.lp-issue .m { color: var(--ink2); font-size:.9rem; line-height:1.45; }
.lp-pipe .b { display:flex; gap:.7rem; align-items:center; }
.lp-step .ic svg { display:block; }
.lp-works { display:flex; flex-wrap:wrap; justify-content:center; align-items:center; gap:.55rem; margin: 1.3rem auto 0; color: rgba(255,255,255,.9); font-size:.82rem; }
.lp-works .it { display:inline-flex; align-items:center; gap:.4rem; background: rgba(255,255,255,.92); color: var(--ink2); border-radius:999px; padding:.25rem .7rem .25rem .3rem; font-weight:500; }
.lp-acc { display:grid; grid-template-columns: auto 1fr auto; gap:.3rem .7rem; align-items:center; font-size:.82rem; margin-top:.6rem; }
.lp-acc b { font-variant-numeric: tabular-nums; }
.lp-foot-old { margin-top: 2.5rem; padding-top: 1rem; border-top: 1px solid var(--line); color: var(--mut); font-size: .8rem; display:flex; justify-content:space-between; gap:1rem; }
.lp-foot b { color: var(--ink); font-family:'Manrope', var(--sans); font-weight:700; letter-spacing:-.03em; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

st.session_state.setdefault("lang", DEFAULT_LANG)
st.session_state.setdefault("folder", "")


def esc(x) -> str:
    return html.escape(str(x), quote=False)


def money(x: Decimal | None) -> str:
    return "—" if x is None else f"{x:,.2f}".replace(",", " ")


def _use_sample() -> None:
    st.session_state["folder"] = str(SAMPLE_DIR)
    st.session_state["autorun"] = True  # one click: pick the sample and close it


# ----------------------------------------------------------------- input handling
def _classify_into(src_name: str, data: bytes, root: Path, seen: dict) -> None:
    """Place one uploaded file into the canonical layout under `root`."""
    low = src_name.lower()
    base = Path(src_name).name
    if not base or base.startswith(".") or "__MACOSX" in src_name:
        return
    if low.endswith((".xml", ".xls")) or (low.endswith((".csv", ".xlsx", ".xlsm")) and is_register_bytes(data, base)):
        (root / "esf").mkdir(exist_ok=True)      # ESF / AVR: XML or a register
        (root / "esf" / base).write_bytes(data)
    elif low.endswith((".csv", ".xlsx", ".xlsm")) or (low.endswith(".txt") and is_1c_bytes(data)):
        if base.lower().startswith("fx_rates"):
            (root / "fx_rates.csv").write_bytes(data)
        else:   # every statement keeps its own name: several accounts close together
            seen.setdefault("statements", []).append(base)
            seen.setdefault("statement", base)
            (root / base).write_bytes(data)
    elif base.lower() == NAMES_FILE:              # the user's own list of names to hide, not a document
        (root / NAMES_FILE).write_bytes(data)
    elif base in ("ocr_cache.json", "cached_trace.json", "redteam_trace.json"):
        (root / base).write_bytes(data)   # recorded OCR / Claude traces make an uploaded sample replay offline
    elif low.endswith((".pdf", ".txt", ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff")):  # scans go to OCR
        (root / "invoices").mkdir(exist_ok=True)
        (root / "invoices" / base).write_bytes(data)
    elif low.endswith(".eml"):
        (root / "emails").mkdir(exist_ok=True)
        (root / "emails" / base).write_bytes(data)


ZIP_MAX_FILES, ZIP_MAX_TOTAL, ZIP_MAX_FILE = 2000, 200 * 1024 * 1024, 50 * 1024 * 1024


def build_folder_from_uploads(files) -> tuple[Path, dict]:
    root = Path(tempfile.mkdtemp(prefix="ledgerproof_"))
    seen: dict = {}
    for f in files:
        data = f.getvalue()
        if f.name.lower().endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(data)) as z:  # BadZipFile handled by caller
                infos = [i for i in z.infolist() if not i.is_dir()]
                total = sum(i.file_size for i in infos)
                # zip-bomb guard: limits on entry count, total and per-file unpacked size, compression ratio
                if (len(infos) > ZIP_MAX_FILES or total > ZIP_MAX_TOTAL
                        or any(i.file_size > ZIP_MAX_FILE or (i.compress_size and i.file_size > 100 * i.compress_size)
                               for i in infos)):
                    raise zipfile.BadZipFile("archive too large or suspicious (zip-bomb guard)")
                for info in infos:
                    _classify_into(info.filename, z.read(info), root, seen)
        else:
            _classify_into(f.name, data, root, seen)
    return root, seen


def validate_folder(folder: Path) -> str | None:
    """Return an i18n error key, or None if the folder looks usable."""
    if not folder.is_dir():
        return "err_no_folder"
    if not any(is_statement_file(p) for p in folder.iterdir()):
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
            result = close_month(folder, offline=force_offline, quiet=True,
                                 send_scans=bool(st.session_state.get("send_scans", False)))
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
                for p in sorted([*dfolder.glob("*.eml"), *dfolder.glob("*.txt")]):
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





# ----------------------------------------------------------------- rendering helpers
def _clip(text, n: int) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def _src_kind(lang: str, file: str) -> str:
    f = str(file).lower().replace("\\", "/")
    if f.startswith("esf/") or f.endswith(".xml"):
        return tr(lang, "raw_doc")
    if f.endswith((".csv", ".xlsx", ".xlsm")) or (f.endswith(".txt") and "/" not in f):    # 1C exchange file
        return tr(lang, "raw_bank")
    if f.endswith(".eml") or "emails/" in f:
        return tr(lang, "raw_email")
    if f.endswith((".pdf", ".txt", ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff")) or "invoices/" in f:
        return tr(lang, "raw_doc")
    return tr(lang, "raw_other")


def _src_rows(lang: str, ev_list, limit: int = 4) -> str:
    return "".join(
        f'<div class="lp-src"><span class="w">{src_icon(e.file, e.locator)}{esc(_src_kind(lang, e.file))}</span>'
        f'<span class="q"><small>{esc(e.file)} · {esc(e.locator)}'
        f'{"<span class=lp-ocr>" + icon("ocr", 10) + "OCR</span>" if is_ocr(e.locator) else ""}</small>{esc(e.quote or "—")}</span></div>'
        for e in (ev_list or [])[:limit])


def _usage(result) -> dict:
    """`result.usage` when the engine provides it; otherwise derive the split from matches."""
    u = dict(getattr(result, "usage", None) or {})
    txs = _all_txs(result)
    agent_tx = {t for m in result.matches if m.kind == "agent" and m.status != "rejected" for t in m.tx_ids}
    u.setdefault("total_txs", len(txs))
    u.setdefault("agent_txs", len(agent_tx))
    u.setdefault("deterministic_txs", sum(1 for t in txs if t.status in ("matched", "duplicate", "internal")
                                          and t.id not in agent_tx))
    u.setdefault("review_txs", max(0, u["total_txs"] - u["deterministic_txs"] - u["agent_txs"]))
    if "deterministic_pct" not in u:
        u["deterministic_pct"] = round(100 * u["deterministic_txs"] / u["total_txs"], 1) if u["total_txs"] else 0
    u.setdefault("verifier_accepts", sum(1 for m in result.matches if m.kind == "agent" and m.status == "verified"))
    u.setdefault("verifier_rejects", sum(1 for m in result.matches if m.kind == "agent" and m.status == "rejected"))
    return u


def _num(v) -> str:
    return "—" if v is None else f"{v:,}".replace(",", " ")


def _statements(result) -> list:
    """All bank statements of the run (multi-account aware; falls back to the single statement)."""
    many = getattr(result.inputs, "statements", None)
    return [x for x in (many or [result.inputs.statement]) if x is not None]


def _all_txs(result) -> list:
    return [t for s_ in _statements(result) for t in s_.transactions]


def _open_issues(result) -> list:
    return [i for i in result.issues if i.kind != "amount_mismatch"]


# ----------------------------------------------------------------- page blocks
def render_nav(lang: str, is_live: bool) -> None:
    run_ = st.session_state.get("run")
    stage = (getattr(run_["result"], "usage", None) or {}).get("agent_stage") if run_ else None
    if stage == "offline-no-trace":
        mode, cls = tr(lang, "mode_no_trace"), "warn"
    elif stage == "live" or (stage is None and is_live):
        mode, cls = tr(lang, "mode_live"), "live"
    else:
        mode, cls = tr(lang, "mode_offline"), ""
    st.markdown(
        f'<div class="lp-nav"><div class="lp-brand">{MARK_SVG}<span>LedgerProof</span></div>'
        f'<span class="lp-mode {cls}"><span class="dot"></span>{esc(mode)}</span></div>',
        unsafe_allow_html=True)
    _, a, b = st.columns([3.2, 1.1, 1.3], vertical_alignment="center")
    a.radio("Language", list(LANGS), format_func=LANGS.get, key="lang", horizontal=True, label_visibility="collapsed")
    b.checkbox(tr(lang, "force_offline"), key="force_offline", help=tr(lang, "force_offline_help"))
    if has_credentials() and not st.session_state.get("force_offline", False):
        b.checkbox(tr(lang, "send_scans"), key="send_scans", help=tr(lang, "send_scans_help"))


def render_inputs(lang: str) -> bool:
    """Folder / upload / run. Returns True when 'Close the month' was clicked."""
    st.markdown(f'<div class="lp-t">{esc(tr(lang, "own_files"))}</div>', unsafe_allow_html=True)
    c1, c2 = st.columns([4.5, 1.4], vertical_alignment="bottom")
    c1.text_input(tr(lang, "folder_label"), key="folder", help=tr(lang, "folder_help"))
    clicked = c2.button(tr(lang, "run_btn"), key="btn_run", type="primary", use_container_width=True)
    st.file_uploader(tr(lang, "upload_label"), accept_multiple_files=True,
                     type=["csv", "xlsx", "xlsm", "xml", "xls", "pdf", "txt", "eml", "zip", "json", "png", "jpg", "jpeg", "webp", "tif", "tiff"], key="uploads")
    return clicked


def _works_with(lang: str) -> str:
    items = [("KASPI", "Kaspi"), ("HALYK", "Halyk"), ("FREEDOM", "Freedom"), ("PAYONEER", "Payoneer"), ("UPWORK", "Upwork"),
             ("STRIPE", "Stripe")]
    chips = "".join(f'<span class="it">{avatar(k, 24)}{esc(n)}</span>' for k, n in items)
    curs = "".join(cur_chip(c) for c in ("KZT", "USD", "EUR", "RUB"))
    return f'<div class="lp-works"><span>{esc(tr(lang, "works_with"))}</span>{chips}<span>·</span>{curs}</div>'


def render_hero(lang: str) -> None:
    st.markdown(
        f'<div class="lp-hero"><span class="lp-eyebrow">✦ {esc(tr(lang, "hero_eyebrow"))}</span>'
        f'<h1>{esc(tr(lang, "hero_a"))}<br><i>{esc(tr(lang, "hero_i"))}</i> {esc(tr(lang, "hero_b"))}</h1>'
        f'<p>{esc(tr(lang, "hero_sub"))}</p>{_works_with(lang)}</div>', unsafe_allow_html=True)
    _, mid, _ = st.columns([1.6, 1, 1.6])
    mid.button(tr(lang, "try_sample") + "  →", key="btn_sample", on_click=_use_sample, type="primary",
               use_container_width=True)
    if HERO_URI:
        st.markdown(f'<div class="lp-heroimg"><img src="{HERO_URI}" alt=""></div>', unsafe_allow_html=True)


def render_how(lang: str) -> None:
    cards = [("python", "#0B0F14", "#fff", "how_1"), ("claude", "#1F7AE0", "#fff", "how_2"), ("verifier", "#D6F35B", "#0B0F14", "how_3")]
    st.markdown('<div class="lp-how">' + "".join(
        f'<div class="lp-card"><div class="ic" style="background:{bg};color:{fg}">{icon(n, 20, fg)}</div>'
        f'<div class="lp-t">{esc(tr(lang, k + "_t"))}</div><div class="lp-s">{esc(tr(lang, k + "_s"))}</div></div>'
        for n, bg, fg, k in cards) + "</div>", unsafe_allow_html=True)


def render_result_header(lang: str, result) -> None:
    state = result.balance_state
    n = len(_open_issues(result))
    a, i = {
        "verified": (tr(lang, "res_verified_a"), tr(lang, "res_verified_i")),
        "explained": (tr(lang, "res_explained_a"), tr(lang, "res_explained_i", n=n)),
        "not_checkable": (tr(lang, "res_nocheck_a"), tr(lang, "res_nocheck_i")),
    }.get(state, (tr(lang, "res_fail_a"), tr(lang, "res_fail_i")))
    txs_ = _all_txs(result)
    period = ""
    if txs_:
        d0, d1 = min(t.date for t in txs_), max(t.date for t in txs_)
        period = f" · {d0:%d.%m.%Y} – {d1:%d.%m.%Y}"
    st.markdown(f'<div class="lp-res"><span class="lp-eyebrow">{esc(tr(lang, "res_eyebrow"))}{esc(period)}</span>'
                f'<h1>{esc(a)} <i>{esc(i)}</i></h1><p>{esc(tr(lang, "tagline"))}</p></div>', unsafe_allow_html=True)


def _accounts_html(lang: str, result) -> str:
    """One balance line per account when the run has several statements."""
    sts = _statements(result)
    if len(sts) < 2:
        return ""
    rows = []
    for x in sts:
        tot_ = sum((t.amount for t in x.transactions), Decimal("0"))
        d = getattr(x, "balance_diff", None)
        if d is None and x.opening_balance is not None and x.closing_balance is not None:
            d = x.opening_balance + tot_ - x.closing_balance
        ok = d is not None and d == 0
        rows.append(f'<span>{avatar(getattr(x, "bank", "") or getattr(x, "file", ""), 22)}</span>'
                    f'<span>{esc(Path(str(getattr(x, "file", "") or "")).name)} {cur_chip(x.account_currency)}<br>'
                    f'<small style="color:var(--mut)">{money(x.opening_balance)} + {money(tot_)} − {money(x.closing_balance)}</small></span>'
                    f'<b style="color:{"var(--ok)" if ok else "var(--warn)"}">Δ {money(d)}</b>')
    return (f'<div class="lp-eq" style="display:block"><span>{esc(tr(lang, "accounts_title"))} · {len(sts)}</span>'
            f'<div class="lp-acc">{"".join(rows)}</div></div>')


def render_bento(lang: str, result) -> None:
    s = result.inputs.statement
    cur = s.account_currency
    total = sum((t.amount for t in s.transactions), Decimal("0"))
    diff = money(abs(result.balance_diff))
    state = result.balance_state
    chip, title, stamp = {
        "verified": ("ok", tr(lang, "balance_ok"), tr(lang, "stamp_verified")),
        "explained": ("warn", tr(lang, "balance_explained", diff=diff), tr(lang, "stamp_explained")),
        "not_checkable": ("", tr(lang, "balance_nocheck"), tr(lang, "stamp_nocheck")),
    }.get(state, ("bad", tr(lang, "balance_fail", diff=diff), tr(lang, "stamp_fail")))
    u = _usage(result)
    pct = float(u.get("deterministic_pct") or 0)
    tok = None if u.get("tokens_in") is None else (u.get("tokens_in") or 0) + (u.get("tokens_out") or 0)
    acc, rej = u.get("verifier_accepts") or 0, u.get("verifier_rejects") or 0
    tot = u.get("total_txs") or 0
    w = lambda k: (100 * (u.get(k) or 0) / tot) if tot else 0  # noqa: E731
    st.markdown(
        f"""<div class="lp-bento">
        <div class="lp-card"><div class="lp-row"><span class="lp-t">{esc(tr(lang, 'balance_label'))}</span>
          <span class="lp-chip {chip}">● {esc(stamp)}</span></div>
          <div class="lp-big">{money(result.balance_diff)}<small>{esc(cur)} Δ</small></div>
          <div class="lp-s">{esc(title)}</div>
          <div class="lp-eq"><div><span>{esc(tr(lang, 'opening'))}</span><b>{money(s.opening_balance)}</b></div>
          <div><span>{esc(tr(lang, 'sum_tx'))}</span><b>{money(total)}</b></div>
          <div><span>{esc(tr(lang, 'closing'))}</span><b>{money(s.closing_balance)}</b></div></div>{_accounts_html(lang, result)}</div>
        <div class="lp-card"><div class="lp-row"><span class="lp-t">{esc(tr(lang, 'split_title'))}</span>
          <span class="lp-chip lime">Decimal</span></div>
          <div class="lp-big">{pct:g}%</div>
          <div class="lp-bar"><i style="width:{w('deterministic_txs')}%"></i><i class="c" style="width:{w('agent_txs')}%"></i><i class="h" style="width:{w('review_txs')}%"></i></div>
          <div class="lp-leg"><span><b>{u['deterministic_txs']}</b> {esc(tr(lang, 'split_det'))}</span>
          <span class="c"><b>{u['agent_txs']}</b> {esc(tr(lang, 'split_llm'))}</span>
          <span class="h"><b>{u['review_txs']}</b> {esc(tr(lang, 'split_review'))}</span></div>
          <div class="lp-s" style="margin-top:.35rem">{esc(tr(lang, 'split_of', total=tot))}</div></div>
        <div class="lp-card"><div class="lp-row"><span class="lp-t">{esc(tr(lang, 'claude_card'))}</span>
          <span class="lp-chip {'bad' if rej else 'ok'}">{'✘ ' + str(rej) + ' ' + esc(tr(lang, 'verdict_reject')) if rej else '✔ ' + esc(tr(lang, 'verdict_accept'))}</span></div>
          <div class="lp-big">{acc}<small>/ {acc + rej}</small></div>
          <div class="lp-s">{esc(tr(lang, 'claude_card_sub', rej=rej, calls=_num(u.get('llm_calls')), tok=_num(tok)))}
          · {esc(tr(lang, 'split_veto'))}: {_num(u.get('python_vetoes'))}</div></div>
        </div>""",
        unsafe_allow_html=True,
    )
    txs = _all_txs(result)
    count = lambda st_: sum(1 for t in txs if t.status == st_)  # noqa: E731
    stats = [("list", "kpi_ops", len(txs)), ("matched", "kpi_matched", count("matched")), ("duplicate", "kpi_dups", count("duplicate")),
             ("missing", "kpi_missing", count("missing_document")),
             ("unpaid", "kpi_unpaid", sum(1 for i in result.issues if i.kind == "unpaid_document")),
             ("quarantine", "kpi_quarantine", len(result.inputs.quarantine))]
    st.markdown('<div class="lp-stats">' + "".join(f"<span>{icon(ic, 15)}<b>{v}</b>{esc(tr(lang, k))}</span>" for ic, k, v in stats)
                + "</div>", unsafe_allow_html=True)


def render_alerts(lang: str, result) -> None:
    """Quarantine and verifier rejects are surfaced above everything else, with the raw line."""
    items = []
    for q in result.inputs.quarantine:
        raw = f"<br><code>{esc(_clip(q.raw, 140))}</code>" if getattr(q, "raw", "") else ""
        items.append(f'<div class="i"><span class="k">{icon("quarantine", 14)} {esc(tr(lang, "alert_quarantine"))}</span>'
                     f'<span><b>{esc(q.file)}</b> · {esc(q.locator)} — {esc(q.reason)}{raw}</span></div>')
    for m in result.matches:
        if m.status == "rejected":
            ev = m.evidence[0] if m.evidence else None
            raw = f"<br><code>{esc(ev.file)} · {esc(ev.locator)}: {esc(_clip(ev.quote, 120))}</code>" if ev else ""
            items.append(f'<div class="i"><span class="k">✘ {esc(tr(lang, "alert_reject"))}</span>'
                         f'<span><b>{esc(", ".join(m.tx_ids))} ↔ {esc(", ".join(m.doc_ids))}</b> — '
                         f'{esc(_clip(m.verifier_reason or m.explanation, 220))}{raw}</span></div>')
    if items:
        st.markdown(f'<div class="lp-alert"><div class="h">{icon("alert", 18)} {esc(tr(lang, "alert_title"))} · {len(items)}</div>{"".join(items)}</div>',
                    unsafe_allow_html=True)


def _issue(kind: str, label: str, msg: str, ev_html: str, who: str = "", amount: str = "", cur: str = "") -> None:
    ic, col, tint = ISSUE_STYLE.get(kind, ("doc", "#374151", "#F3F4F6"))
    head = ""
    if who or amount:
        amt = f'<span class="amt">{esc(amount)} {cur_chip(cur)}</span>' if amount else ""
        head = f'<div class="head">{avatar(who, 30) if who else ""}<span class="who">{esc(who)}</span>{amt}</div>'
    st.markdown(f'<div class="lp-issue">{tile(ic, col, tint, 44)}<div>'
                f'<div style="margin-bottom:.35rem"><span class="lp-chip" style="background:{tint};color:{col}">{esc(label)}</span></div>'
                f'{head}<div class="m">{esc(msg)}</div><div style="margin-top:.45rem">{ev_html}</div></div></div>',
                unsafe_allow_html=True)


def render_actions(lang: str, run: dict) -> None:
    result = run["result"]
    txs = {t.id: t for t in _all_txs(result)}
    order = {"duplicate_charge": 0, "no_closing_document": 1, "missing_document": 2, "unmatched_income": 3, "unpaid_document": 4, "quarantine": 5}
    issues = sorted(_open_issues(result), key=lambda i: order.get(i.kind, 6))
    st.markdown(f'<div class="lp-h2">{esc(tr(lang, "todo_title"))}</div>', unsafe_allow_html=True)
    for n, i in enumerate(issues):
        t = txs.get(i.tx_ids[0]) if i.tx_ids else None
        cur = t.currency if t else ""
        ev = _src_rows(lang, i.evidence, 2)
        with st.container(border=True, key=f"card_todo_{n}"):
            if i.kind == "duplicate_charge" and t:
                orig = i.tx_ids[1] if len(i.tx_ids) > 1 else "—"
                _issue(i.kind, tr(lang, "st_duplicate"), tr(lang, "todo_dup", desc=t.description, amount=money(abs(t.amount)),
                                                          cur=cur, date=f"{t.date:%d.%m}", orig=orig), ev,
                       t.description, money(t.amount), cur)
                for name, data in run["drafts"].items():
                    if name.startswith("dispute_duplicate_") and any(x in name for x in i.tx_ids):
                        st.download_button(tr(lang, "todo_dup_btn"), data, file_name=name, icon=":material/mail:",
                                           mime="message/rfc822", key=f"dl_dispute_{n}")
                        break
            elif i.kind == "missing_document" and t:
                _issue(i.kind, tr(lang, "kpi_missing"), tr(lang, "todo_missing", desc=t.description,
                                                           amount=money(abs(t.amount)), cur=cur, date=f"{t.date:%d.%m}"), ev,
                       t.description, money(t.amount), cur)
            elif i.kind == "no_closing_document" and t:
                row = next((r for r in result.coverage if r.tx_ids == i.tx_ids), None)
                _issue(i.kind, tr(lang, "kpi_closing"), i.message, ev, row.counterparty if row else t.description, money(i.amount), cur)
                if row is not None and row.direction == "out":
                    st.code(request_text(row, txs), language=None, wrap_lines=True)
            elif i.kind == "unmatched_income" and t:
                _issue(i.kind, tr(lang, "st_unmatched_income"), tr(lang, "todo_income", desc=t.description,
                       amount=money(t.amount), cur=cur, date=f"{t.date:%d.%m}"), ev, t.description, money(t.amount), cur)
            elif i.kind == "unpaid_document":
                dcur = next((d.currency for d in result.inputs.documents if d.id in i.doc_ids), "")
                vendor = next((getattr(d, "vendor", "") or getattr(d, "counterparty", "") for d in result.inputs.documents
                               if d.id in i.doc_ids), "") or ", ".join(i.doc_ids)
                _issue(i.kind, tr(lang, "kpi_unpaid"), tr(lang, "todo_unpaid", doc=", ".join(i.doc_ids), amount=money(i.amount),
                       cur=dcur), ev, vendor, money(i.amount), dcur)
            elif i.kind == "quarantine":
                e0 = i.evidence[0] if i.evidence else None
                where = f"{e0.file}, {e0.locator}" if e0 else "—"
                reason = i.message.split("—", 1)[-1].strip()
                _issue(i.kind, tr(lang, "kpi_quarantine"), tr(lang, "todo_quarantine", where=where, reason=reason), "")
            else:
                _issue(i.kind, "•", tr(lang, "todo_other", msg=i.message), ev)
    if not issues:
        st.success(tr(lang, "todo_empty"))


def render_closing(lang: str, result) -> None:
    """Payments against ESF / AVR, one row per counterparty, the ones to act on first."""
    st.markdown(f'<div class="lp-h2">{esc(tr(lang, "closing_title"))}</div>', unsafe_allow_html=True)
    order = {s: n for n, s in enumerate(COVERAGE_LABELS)}
    rows = sorted(result.coverage, key=lambda r: (order[r.state], -r.paid))
    col = lambda k: tr(lang, f"covcol_{k}")  # noqa: E731
    st.dataframe([{col("who"): r.counterparty, col("state"): tr(lang, f"cov_{r.state}"), col("paid"): f"{money(r.paid)} {r.currency}",
                   col("docd"): f"{money(r.documented)} {r.currency}", col("tx"): ", ".join(r.tx_ids), col("docs"): ", ".join(r.doc_ids),
                   col("note"): r.note} for r in rows], width="stretch", hide_index=True)


def render_feed(lang: str, result) -> None:
    """Agent Verification Trace: raw evidence → Claude proposal → Python check → isolated verifier."""
    st.markdown(f'<div class="lp-h2">{esc(tr(lang, "feed_title"))}</div><div class="lp-sub">{esc(tr(lang, "feed_sub"))}</div>'
                f'<div class="lp-pipe"><div class="b">{tile("claude", "#fff", "#1F7AE0", 38)}<div><b>{esc(tr(lang, "pipe_1"))}</b><span>{esc(tr(lang, "pipe_1s"))}</span></div></div>'
                f'<div class="a">→</div><div class="b">{tile("python", "#fff", "#0B0F14", 38)}<div><b>{esc(tr(lang, "pipe_2"))}</b><span>{esc(tr(lang, "pipe_2s"))}</span></div></div>'
                f'<div class="a">→</div><div class="b">{tile("verifier", "#0B0F14", "#D6F35B", 38)}<div><b>{esc(tr(lang, "pipe_3"))}</b><span>{esc(tr(lang, "pipe_3s"))}</span></div></div></div>',
                unsafe_allow_html=True)
    agent = sorted([m for m in result.matches if m.kind == "agent"], key=lambda m: m.status != "rejected")
    if not agent:
        st.info(tr(lang, "feed_empty"))
    cols = st.columns(2) if len(agent) > 1 else [st.container()]
    tx_by_id = {t.id: t for t in _all_txs(result)}
    for k, m in enumerate(agent):
        ok = m.status != "rejected"
        claim, _, check = str(m.explanation).partition(" | ")
        v = "acc" if ok else "rej"
        verdict = tr(lang, "verdict_accept" if ok else "verdict_reject")
        raw = (f'<div class="lp-raw"><div class="t">{esc(tr(lang, "raw_title"))}</div>{_src_rows(lang, m.evidence)}</div>'
               if m.evidence else "")
        cols[k % len(cols)].markdown(
            f"""<div class="lp-feed {'' if ok else 'rej'}"><div class="hd"><span class="pair" style="display:flex;align-items:center;gap:.55rem">{avatar(tx_by_id[m.tx_ids[0]].description if m.tx_ids and m.tx_ids[0] in tx_by_id else "", 28)}{esc(', '.join(m.tx_ids))} ↔ {esc(', '.join(m.doc_ids))}</span>
            <span class="lp-chip {'ok' if ok else 'bad'}">{'✔' if ok else '✘'} {esc(verdict)}</span></div>{raw}
            <div class="lp-step p"><div class="ic">{icon("claude", 15, "#fff")}</div><div><div class="lb">{esc(tr(lang, 'feed_step_propose'))}</div>
              <div class="tx">{esc(_clip(claim, 260))}</div></div></div>
            <div class="lp-step c"><div class="ic">{icon("python", 15, "#fff")}</div><div><div class="lb">{esc(tr(lang, 'feed_step_check'))}</div>
              <div class="tx">{esc(check or '—')}</div></div></div>
            <div class="lp-step v {v}"><div class="ic">{icon("verifier", 15, "#fff")}</div><div><div class="lb">{esc(tr(lang, 'feed_step_verify'))}</div>
              <div class="tx"><span class="lp-verdict {v}">{esc(verdict)}</span>{esc(_clip(m.verifier_reason or '—', 420))}</div></div></div></div>""",
            unsafe_allow_html=True,
        )
    rule = [m for m in result.matches if m.kind != "agent" and m.status != "rejected"]
    if rule:
        lines = "<br>".join(f"<b>✔</b> {esc(', '.join(m.tx_ids))} ↔ {esc(', '.join(m.doc_ids))} · {esc(tr(lang, f'kind_{m.kind}'))}"
                            for m in rule)
        with st.expander(f"{tr(lang, 'feed_rule_title')} · {len(rule)}"):
            st.markdown(f'<div class="lp-rule">{lines}</div>', unsafe_allow_html=True)
    with st.expander(tr(lang, "full_log")):
        render_agent(lang, result)


def _verdict(lang: str, m) -> str:
    if m is None:
        return tr(lang, "verdict_none")
    if m.status == "rejected":
        return "✘ " + tr(lang, "verdict_rejected")
    if m.kind == "agent":
        return "✔ " + tr(lang, "verdict_accepted")
    return tr(lang, "verdict_rule")


def render_ops(lang: str, result) -> None:
    txs = _all_txs(result)
    by_tx: dict[str, object] = {}
    for m in result.matches:
        for tid in m.tx_ids:
            if tid not in by_tx or m.status != "rejected":
                by_tx[tid] = m
    chips = {"matched": "🟢", "duplicate": "🔴", "missing_document": "🟠", "unmatched_income": "🟡", "internal": "⚪",
             "internal_transfer": "🔁"}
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
            tr(lang, "col_amount"): f"{money(t.amount)} {({'KZT': '₸', 'USD': '$', 'EUR': '€', 'RUB': '₽'}).get(t.currency, t.currency)}",
            tr(lang, "col_status"): f"{chips.get(t.status, '')} {label.get(t.status) or tr(lang, 'st_' + str(t.status))}",
            tr(lang, "col_docs"): ", ".join(m.doc_ids) if m and m.status != "rejected" else "",
            tr(lang, "col_kind"): tr(lang, f"kind_{m.kind}") if m and m.status != "rejected" else "",
            tr(lang, "col_verdict"): _verdict(lang, m),
        })
    st.dataframe(rows, use_container_width=True, hide_index=True)


def render_agent(lang: str, result) -> None:
    entries = [e for e in result.agent_log if e.get("actor") in ("proposer", "verifier", "system", "engine")]
    if not entries:
        st.info(tr(lang, "agent_empty"))
        return
    for e in entries:
        status = e.get("status")
        cls = "acc" if status == "verified" else "rej" if status == "rejected" else "inf"
        mark = {"acc": "✔ " + tr(lang, "accepted"), "rej": "✘ " + tr(lang, "rejected")}.get(cls, "")
        actor = tr(lang, f"actor_{e['actor']}") if e["actor"] != "engine" else "Python"
        st.markdown(f'<div class="lp-entry {cls}"><small>#{esc(e.get("step", ""))} · {esc(actor)} {esc(mark)}</small>'
                    f'{esc(e.get("message", ""))}</div>', unsafe_allow_html=True)


def _explain(result, tx_id: str) -> dict:
    """Reuse the MCP server's explain_transaction (read-only) on this UI run; fall back to the same fields."""
    try:
        from ledgerproof import mcp_server
        mcp_server._last["result"] = result
        return mcp_server.explain_transaction(tx_id)
    except Exception:  # noqa: BLE001 - mcp package missing etc.
        tx = next(t for t in _all_txs(result) if t.id == tx_id)
        ms = [m for m in result.matches if tx.id in m.tx_ids]
        ev = lambda e: f"{e.file} {e.locator}: {e.quote}"  # noqa: E731
        return {"id": tx.id, "status": tx.status, "evidence": ev(tx.evidence),
                "matches": [{"docs": m.doc_ids, "kind": m.kind, "status": m.status, "verifier": m.verifier_reason,
                             "evidence": [ev(e) for e in m.evidence]} for m in ms],
                "issues": [i.message for i in result.issues if tx.id in i.tx_ids]}


def render_explain(lang: str, result) -> None:
    txs = _all_txs(result)
    st.markdown(f'<div class="lp-h2" style="font-size:1.15rem">{esc(tr(lang, "explain_title"))}</div>', unsafe_allow_html=True)
    tid = st.selectbox(tr(lang, "explain_label"), [t.id for t in txs], key="explain_tx", label_visibility="collapsed",
                       format_func=lambda i: next(f"{t.id} · {t.description} · {money(t.amount)} {t.currency}" for t in txs if t.id == i))
    d = _explain(result, tid)
    if "error" in d:
        st.warning(d["error"])
        return
    status = tr(lang, f"st_{d.get('status')}") if d.get("status") else "—"
    row = lambda w, q: f'<div class="lp-src"><span class="w">{esc(w)}</span><span class="q">{q}</span></div>'  # noqa: E731
    parts = [row(tr(lang, "raw_bank"), esc(d.get("evidence", ""))), row(tr(lang, "explain_status"), esc(status))]
    for m in d.get("matches", []):
        v = "acc" if m.get("status") != "rejected" else "rej"
        ev = "".join(f"<br>{esc(x)}" for x in m.get("evidence", []))
        reason = f'<br><small>{esc(tr(lang, "reason"))}: {esc(m["verifier"])}</small>' if m.get("verifier") else ""
        parts.append(row(tr(lang, "explain_links"), f'<span class="lp-verdict {v}">{esc(m.get("status", ""))}</span>'
                         f'{esc(", ".join(m.get("docs", [])))} · {esc(tr(lang, "kind_" + str(m.get("kind"))))}{ev}{reason}'))
    if not d.get("matches"):
        parts.append(row(tr(lang, "explain_links"), esc(tr(lang, "explain_none"))))
    for msg in d.get("issues", []):
        parts.append(row(tr(lang, "explain_issues"), esc(msg)))
    st.markdown("".join(parts), unsafe_allow_html=True)


def render_downloads(lang: str, run: dict) -> None:
    f = run["files"]
    st.markdown(f'<div class="lp-h2">{esc(tr(lang, "files_title"))}</div>', unsafe_allow_html=True)
    c = st.columns(4)
    c[0].download_button(tr(lang, "dl_xlsx"), f["xlsx"], "monthly_close.xlsx", icon=":material/table_chart:",
                         mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="dl_xlsx")
    c[1].download_button(tr(lang, "dl_csv"), f["csv"], "accounting_import.csv", mime="text/csv", key="dl_csv",
                         icon=":material/receipt_long:")
    c[2].download_button(tr(lang, "dl_drafts"), run["drafts_zip"], "drafts.zip", mime="application/zip", key="dl_drafts",
                         disabled=not run["drafts"], icon=":material/forward_to_inbox:")
    c[3].download_button(tr(lang, "dl_html"), f["html"], "report.html", mime="text/html", key="dl_html",
                         icon=":material/verified:")
    st.caption(tr(lang, "dl_where", path=run["run_dir"]))


# ----------------------------------------------------------------- page
lang = st.session_state["lang"]
is_live = has_credentials() and not st.session_state.get("force_offline", False)
render_nav(lang, is_live)
lang = st.session_state["lang"]
force_offline = st.session_state.get("force_offline", False)
run = st.session_state.get("run")

if not run:
    render_hero(lang)
    with st.container(border=True, key="card_input"):
        clicked = render_inputs(lang)
else:
    render_result_header(lang, run["result"])
    clicked = False

if clicked or st.session_state.pop("autorun", False):
    run_pipeline(lang, st.session_state["folder"], st.session_state.get("uploads"), force_offline)
    if st.session_state.get("run"):
        st.rerun()  # redraw as the results view

if st.session_state.get("run_error"):
    st.error(st.session_state["run_error"])
if st.session_state.get("run_warn"):
    st.warning(st.session_state["run_warn"])

if not run:
    render_how(lang)
else:
    res = run["result"]
    render_bento(lang, res)
    render_alerts(lang, res)
    n_open = len(_open_issues(res))
    tabs = st.tabs([f"{tr(lang, 'tab_attention')} · {n_open}", tr(lang, "tab_trace"), tr(lang, "tab_ops"), tr(lang, "tab_downloads")]
                   + ([tr(lang, "tab_closing")] if res.coverage else []))
    with tabs[0]:
        render_actions(lang, run)
    with tabs[1]:
        render_feed(lang, res)
    with tabs[2]:
        render_ops(lang, res)
        with st.container(border=True, key="card_explain"):
            render_explain(lang, res)
    with tabs[3]:
        render_downloads(lang, run)
    if res.coverage:
        with tabs[4]:
            render_closing(lang, res)
    st.write("")
    with st.expander(tr(lang, "change_data")):
        if render_inputs(lang):
            run_pipeline(lang, st.session_state["folder"], st.session_state.get("uploads"), force_offline)
            if st.session_state.get("run"):
                st.rerun()

_BIG_MARK = MARK_SVG.replace('width="34" height="26"', 'width="100%" height="100%"')
st.markdown(
    f'''<div class="lp-cta"><span class="lp-pill">{esc(tr(lang, "cta_eyebrow"))}</span>
    <h2>{esc(tr(lang, "cta_a"))} <i>{esc(tr(lang, "cta_i"))}</i><br>{esc(tr(lang, "cta_b"))} <i>{esc(tr(lang, "cta_j"))}</i></h2>
    <p>{esc(tr(lang, "footer"))}</p></div>
    <footer class="lp-footer"><div class="lp-fgrid">
      <div><div class="lp-fbrand">{MARK_SVG}<span>LedgerProof</span></div><div class="lp-ftag">{esc(tr(lang, "slogan"))}</div></div>
      <div><b>{esc(tr(lang, "f_product"))}</b><span>{esc(tr(lang, "f_how"))}</span><span>{esc(tr(lang, "tab_trace"))}</span><span>CLI · Streamlit · MCP</span></div>
      <div><b>{esc(tr(lang, "f_built"))}</b><span>Claude Code Build Day</span><span>Astana · 2026</span><span>Team CLICKI</span></div>
      <div><b>{esc(tr(lang, "f_trust"))}</b><span>{esc(tr(lang, "f_local"))}</span><span>{esc(tr(lang, "f_decimal"))}</span><span>{esc(tr(lang, "f_quotes"))}</span></div>
    </div><div class="lp-giant"><span class="tilebig"><span class="inner">{_BIG_MARK}</span></span><span class="word">LedgerProof</span></div></footer>''',
    unsafe_allow_html=True)
