"""Render real LedgerProof outputs into clean product-surface PNGs for the demo video.

Reads only real files (sample_data/november_close, out/demo_video, cached run text) and writes
HTML views + PNG screenshots (headless Chrome) into demo/video/public/shots/.
Re-run after the UI changes:  .venv\\Scripts\\python.exe demo\\capture_shots.py
"""
from __future__ import annotations

import email
import html
import subprocess
import sys
from email import policy
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "sample_data" / "november_close"
RUN = ROOT / "out" / "demo_video"
OUT = Path(__file__).resolve().parent / "video" / "public" / "shots"
TMP = OUT / "_html"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
OUT.mkdir(parents=True, exist_ok=True)
TMP.mkdir(exist_ok=True)

BASE_CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:'Segoe UI',Inter,system-ui,sans-serif;background:#F7F8F4;color:#15201B;-webkit-font-smoothing:antialiased}
.mono{font-family:'JetBrains Mono',Consolas,monospace}
.bar{height:46px;display:flex;align-items:center;gap:8px;padding:0 18px;border-bottom:1px solid #E1E5DC;background:#FFFFFF}
.dot{width:11px;height:11px;border-radius:11px;background:#D9DED3}
.title{margin-left:12px;font-size:14px;color:#5F6B63}
"""



# ---- English rendering of Russian source text (the data itself stays untouched) ----
TR = [
    ("Дата;Описание;Сумма;Валюта;Сумма в валюте операции;Валюта операции", "Date;Description;Amount;Currency;Original amount;Original currency"),
    ("Входящий остаток", "Opening balance"), ("Исходящий остаток", "Closing balance"),
    ("ИП Сериков А. оплата дизайн-работ", "IE Serikov A. payment for design work"),
    ("Комиссия банка за обслуживание", "Bank service fee"), ("Перевод на собственный депозит", "Transfer to own deposit"),
    ("СБОЙ ЭКСПОРТА БАНКА", "BANK EXPORT ERROR"), ("оплата по счетам", "payment for invoices"),
    ("оплата по счету", "payment for invoice"), ("оплата услуг", "payment for services"), ("оплата дизайн-работ", "design work payment"),
    ("доставка", "delivery"), ("оплата", "payment"), ("ТОО", "LLP"), ("ИП", "IE"),
    ("внутренняя операция", "internal operation"), ("двойное списание", "duplicate charge"), ("повтор", "repeat of"),
    ("Корректировка из письма", "Adjustment from email"), ("Прочитано", "Loaded"),
    ("повтор списания", "repeated charge"),
    ("банковская комиссия / перевод между своими счетами — документ не нужен", "bank fee / transfer between own accounts — no document needed"),
]
MAIL_EN = {
    "karimov_payment.eml": ("Payment for the logo, INV-202", ["Hi!", "I paid the logo invoice INV-202 from my wife's card, so the sender will show as KARIMOVA A.", "Amount 180 000 KZT.", "Arman"]),
    "serikov_discount.eml": ("Discount on INV-104", ["Hello,", "Because of the delay, the amount on invoice INV-104 is reduced to 350 000 KZT.", "All other terms stay the same.", "Best regards,", "Aidos Serikov"]),
    "dispute_duplicate_TX002.eml": ("Claim: duplicate charge (TX003, TX002)", ["Hello,", "Our account statement shows the same amount charged twice:", "- TX003: 2026-11-03, -22 950.00 KZT, FIGMA INC SAN FRANCISCO", "- TX002: 2026-11-03, -22 950.00 KZT, FIGMA INC SAN FRANCISCO", "Duplicate charge: TX003 repeats TX002 (FIGMA INC SAN FRANCISCO, -22950.00 KZT)", "Please check these transactions, refund the duplicate payment to our account and confirm in writing.", "Best regards,", "Studio Nomad"]),
}


def tr(t: str) -> str:
    for a, b in TR:
        t = t.replace(a, b)
    return t


def hdr(t: str) -> str:
    import re as _re
    m = _re.match(r"^.*\(([^)]*)\)\s*$", t)
    return m.group(1) if m and _re.search("[А-Яа-я]", t) else tr(t)


def shoot(name: str, body: str, w: int, h: int, css: str = "") -> None:
    page = TMP / f"{name}.html"
    page.write_text(f"<!doctype html><meta charset='utf-8'><style>{BASE_CSS}{css}</style>{body}", encoding="utf-8")
    png = OUT / f"{name}.png"
    subprocess.run(
        [CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=2",
         f"--window-size={w},{h}", f"--screenshot={png}", page.as_uri()],
        check=True, capture_output=True,
    )
    print("shot", png.name)


def window(title: str, inner: str) -> str:
    return f"<div class='bar'><span class='dot'></span><span class='dot'></span><span class='dot'></span><span class='title mono'>{html.escape(title)}</span></div>{inner}"


# 1. Raw bank CSV as an editor shows it when the cp1251 file is opened as UTF-8 (the messy reality)
raw = (DATA / "bank_statement_nov2026.csv").read_bytes().decode("utf-8", errors="replace").splitlines()
lines = "".join(
    f"<div class='ln'><span class='n'>{i+1}</span><span>{html.escape(l)}</span></div>" for i, l in enumerate(raw[:20])
)
shoot("raw_csv", window("bank_statement_nov2026.csv — UTF-8", f"<div class='code mono'>{lines}</div>"), 1280, 720,
      ".code{padding:18px 0;font-size:17px;line-height:1.75}.ln{display:flex;gap:22px;white-space:nowrap}.n{width:44px;text-align:right;color:#A3ACA5}")

# 2. Decoded bank CSV (what LedgerProof reads)
dec = [tr(l) for l in (DATA / "bank_statement_nov2026.csv").read_bytes().decode("cp1251").splitlines()]
lines = "".join(
    f"<div class='ln{' bad' if '2026-13-45' in l else ''}'><span class='n'>{i+1}</span><span>{html.escape(l)}</span></div>"
    for i, l in enumerate(dec[:20])
)
shoot("bank_csv", window("bank_statement_nov2026.csv — cp1251 decoded · EN translation", f"<div class='code mono'>{lines}</div>"), 1280, 720,
      ".code{padding:18px 0;font-size:17px;line-height:1.75}.ln{display:flex;gap:22px;white-space:nowrap}.n{width:44px;text-align:right;color:#A3ACA5}.bad{background:#FBE9E2;color:#9A3412}")


# 3. Emails as a mail reader shows them
def mail_view(path: Path, title: str) -> str:
    msg = email.message_from_bytes(path.read_bytes(), policy=policy.default)
    body = msg.get_body(preferencelist=("plain",)).get_content().strip()
    subj = str(msg["Subject"])
    if path.name in MAIL_EN:
        subj, lines_en = MAIL_EN[path.name]
        body = "\n".join(lines_en)
        title = title + " · EN translation"
    paras ="".join(f"<p>{html.escape(p)}</p>" for p in body.split("\n") if p.strip())
    return window(title, f"""
    <div class='mail'>
      <div class='subj'>{html.escape(subj)}</div>
      <div class='meta'><b>{html.escape(str(msg['From']))}</b><span>to {html.escape(str(msg['To'] or '—'))}</span></div>
      <div class='meta date'>{html.escape(str(msg['Date']))}</div>
      <div class='body'>{paras}</div>
    </div>""")


MAIL_CSS = (".mail{padding:40px 56px}.subj{font-size:34px;font-weight:600;letter-spacing:-.01em;margin-bottom:18px}"
            ".meta{display:flex;gap:14px;font-size:17px;color:#5F6B63}.meta b{color:#15201B}.date{margin-top:4px;font-size:15px}"
            ".body{margin-top:30px;font-size:21px;line-height:1.6}.body p{margin-bottom:12px}")
for name, f in [("eml_karimov", "karimov_payment.eml"), ("eml_serikov", "serikov_discount.eml"), ("eml_acme", "acme_payment.eml"),
                ("eml_newsletter", "newsletter.eml")]:
    if (DATA / "emails" / f).exists():
        shoot(name, mail_view(DATA / "emails" / f, f"emails/{f}"), 1280, 720, MAIL_CSS)
shoot("eml_dispute", mail_view(RUN / "drafts" / "dispute_duplicate_TX002.eml", "drafts/dispute_duplicate_TX002.eml — draft"),
      1280, 900, MAIL_CSS)

# 4. Invoice PDF page (text extracted from the real PDF, laid out as a document)
from pypdf import PdfReader  # noqa: E402


def invoice_view(pdf: Path) -> str:
    t = PdfReader(pdf).pages[0].extract_text().splitlines()
    rows = "".join(f"<div class='r'>{html.escape(x)}</div>" for x in t)
    return window(f"invoices/{pdf.name}", f"<div class='paper'><div class='doc'>{rows}</div></div>")


INV_CSS = (".paper{background:#E9ECE5;height:100%;padding:40px;display:flex;justify-content:center}"
           ".doc{background:#fff;width:620px;min-height:600px;padding:56px;box-shadow:0 2px 10px rgba(0,0,0,.08);font-size:19px;line-height:1.9}"
           ".r:first-child{font-size:28px;font-weight:600;margin-bottom:18px}.r:last-child{margin-top:18px;font-weight:600;font-size:22px}")
for name, f in [("inv_101", "INV-101.pdf"), ("inv_202", "INV-202.pdf"), ("inv_aws", "aws_invoice_EUINKZ26-1187.pdf")]:
    shoot(name, invoice_view(DATA / "invoices" / f), 1280, 720, INV_CSS + "html,body{height:100%}")

# 5. Corrupted scan
shoot("corrupted", window("invoices/corrupted_scan.pdf", "<div class='bad'><div class='ic mono'>PDF</div><div class='t'>corrupted_scan.pdf</div><div class='s mono'>0 bytes · cannot be opened</div></div>"),
      1280, 720, ".bad{height:640px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:16px}.ic{width:120px;height:150px;border:2px dashed #C9A396;border-radius:12px;display:flex;align-items:center;justify-content:center;color:#9A3412;font-size:22px}.t{font-size:28px}.s{color:#9A3412;font-size:18px}")


# 6. Spreadsheet views of monthly_close.xlsx (real cells + formulas)
wb = openpyxl.load_workbook(RUN / "monthly_close.xlsx")


def sheet_view(ws, title: str, sel: str, formula: str, cols: int, rows: int, widths: list[int], values: dict | None = None) -> str:
    letters = "ABCDEFGHIJKL"[:cols]
    head = "<tr><th class='c0'></th>" + "".join(f"<th style='width:{w}px'>{L}</th>" for L, w in zip(letters, widths)) + "</tr>"
    body = ""
    for r in range(1, rows + 1):
        body += f"<tr><td class='c0'>{r}</td>"
        for ci, L in enumerate(letters):
            cell = ws[f"{L}{r}"]
            v = cell.value
            if values and f"{L}{r}" in values:
                v = values[f"{L}{r}"]
            if v is None:
                v = ""
            s = str(v)
            if hasattr(v, "strftime"):
                s = v.strftime("%Y-%m-%d")
            s = hdr(s) if r == 1 or L == "A" and ws.title == "Summary" else tr(s)
            cls = "sel" if f"{L}{r}" == sel else ("h" if r == 1 else "")
            num = isinstance(v, (int, float)) and not isinstance(v, bool)
            if num:
                s = (f"{v:,.2f}" if isinstance(v, float) or abs(v) >= 1000 else str(v)).replace(",", " ")
            body += f"<td class='{cls}{' num' if num else ''}'>{html.escape(s.splitlines()[0] if s else '')}</td>"
        body += "</tr>"
    title = title + " · EN labels"
    tabs = "".join(f"<span class='tab{' on' if n == ws.title else ''}'>{html.escape(n)}</span>" for n in wb.sheetnames)
    return window(title, f"<div class='fx mono'><span class='ref'>{sel}</span><span class='f'>fx</span><span>{html.escape(formula)}</span></div>"
                         f"<table>{head}{body}</table><div class='tabs'>{tabs}</div>")


XL_CSS = (".fx{display:flex;gap:16px;align-items:center;height:44px;padding:0 14px;border-bottom:1px solid #E1E5DC;font-size:17px;background:#fff}"
          ".ref{width:70px;color:#5F6B63}.f{color:#9AA39C;font-style:italic}"
          "table{border-collapse:collapse;font-size:16px;background:#fff;table-layout:fixed}"
          "th{background:#F1F3EE;color:#7A857D;font-weight:500;height:30px;border:1px solid #E1E5DC}"
          "td{height:38px;border:1px solid #E7EAE3;padding:0 10px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}"
          ".c0{width:44px;background:#F1F3EE;color:#7A857D;text-align:center}.h{font-weight:600;background:#FAFBF8}"
          ".num{text-align:right;font-family:'JetBrains Mono',Consolas,monospace}"
          ".sel{outline:2.5px solid #1F7A4D;outline-offset:-2px;background:#EEF7E9;font-weight:600}"
          ".tabs{display:flex;gap:2px;padding:10px 14px;background:#F1F3EE;border-top:1px solid #E1E5DC;position:fixed;bottom:0;left:0;right:0}"
          ".tab{padding:6px 14px;font-size:14px;color:#5F6B63;border-radius:6px}.on{background:#fff;color:#15201B;font-weight:600}")

rec = wb["Reconciled"]
total = sum((rec[f"D{r}"].value or 0) for r in range(2, rec.max_row + 1))
s = wb["Summary"]
opening, closing = s["B2"].value, s["B5"].value
vals = {"B3": total, "B4": opening + total, "B6": opening + total - closing}
for r in range(9, 14):
    key = str(s[f"B{r}"].value).split('"')[1]
    vals[f"B{r}"] = sum(1 for rr in range(2, rec.max_row + 1) if rec[f"F{rr}"].value == key)
shoot("xlsx_summary", sheet_view(s, "monthly_close.xlsx", "B3", str(s["B3"].value), 2, 17, [470, 330], vals), 1280, 900, XL_CSS)
a = wb["Evidence Audit Trail"]
shoot("xlsx_audit", sheet_view(a, "monthly_close.xlsx", "F11", str(a["F11"].value), 6, 18, [110, 90, 140, 90, 380, 520]) , 1440, 900, XL_CSS)
shoot("xlsx_reconciled", sheet_view(rec, "monthly_close.xlsx", "H12", str(rec["H12"].value), 8, 17, [80, 120, 380, 140, 70, 170, 160, 110]), 1440, 900, XL_CSS)

# 7. Accounting CSV
csv_lines = [tr(l) for l in (RUN / "accounting_import.csv").read_text(encoding="utf-8-sig").splitlines()]
lines = "".join(f"<div class='ln'><span class='n'>{i+1}</span><span>{html.escape(l)}</span></div>" for i, l in enumerate(csv_lines[:18]))
shoot("csv_import", window("accounting_import.csv", f"<div class='code mono'>{lines}</div>"), 1440, 720,
      ".code{padding:18px 0;font-size:16px;line-height:1.8}.ln{display:flex;gap:22px;white-space:nowrap}.n{width:44px;text-align:right;color:#A3ACA5}")


# 8. Terminal renders of real command output
def term(name: str, title: str, cmd: str, text: str, h: int) -> None:
    out = []
    for l in tr(text).splitlines():
        cls = "ok" if "✔" in l or "PASS" in l else ("bad" if "✘" in l else "")
        out.append(f"<div class='{cls}'>{html.escape(l) or '&nbsp;'}</div>")
    body = (f"<div class='t mono'><div class='bar2'><span class='dot'></span><span class='dot'></span><span class='dot'></span>"
            f"<span class='title'>{html.escape(title)}</span></div><div class='c'><div class='p'>$ {html.escape(cmd)}</div>{''.join(out)}</div></div>")
    shoot(name, body, 1440, h,
          "body{background:#0E1411}.t{color:#DCE3DA;font-size:16px;line-height:1.7}.bar2{height:44px;display:flex;gap:8px;align-items:center;padding:0 18px;border-bottom:1px solid #1E2823}"
          ".bar2 .dot{background:#2A352F}.bar2 .title{color:#7F8C84}.c{padding:18px 24px;white-space:pre}.p{color:#D6F35B;margin-bottom:6px}.ok{color:#E9F2E4}.bad{color:#F0A486}")


env = {**__import__("os").environ, "PYTHONIOENCODING": "utf-8"}
py = str(ROOT / ".venv" / "Scripts" / "python.exe")
import shutil
shutil.rmtree(RUN, ignore_errors=True)  # our own demo run folder; ledgerproof refuses a non-empty --out
run_txt = subprocess.run([py, "-m", "ledgerproof", "run", "--offline", "--out", str(RUN)], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8").stdout
eval_txt = subprocess.run([py, "-m", "ledgerproof", "eval"], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8").stdout
(OUT / "run.txt").write_text(run_txt, encoding="utf-8")
(OUT / "eval.txt").write_text(eval_txt, encoding="utf-8")
short = "\n".join(l[:150] + ("…" if len(l) > 150 else "") for l in run_txt.splitlines())
term("terminal_run", "ledgerproof — offline", "python -m ledgerproof run --offline", short, 900)
term("terminal_eval", "ledgerproof — eval", "python -m ledgerproof eval", eval_txt, 560)
if len(sys.argv) > 1:  # optional: path to a run log of the folder without karimov_payment.eml
    t = Path(sys.argv[1]).read_text(encoding="utf-8").split("    xlsx:")[0]
    term("terminal_refusal", "copy of november_close without karimov_payment.eml", "python -m ledgerproof run --offline nov_copy",
         "\n".join(l[:150] for l in t.splitlines()), 560)

# 9. Full report.html
subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                "--window-size=1440,3400", f"--screenshot={OUT / 'report.png'}", (RUN / "report.html").as_uri()],
               check=True, capture_output=True)
print("shot report.png")


# ---- v3: English runs, rejects, red-team, eval --all, MCP, adversarial sources ----
import tempfile  # noqa: E402

SCR = Path(tempfile.gettempdir()) / "ledgerproof_demo_runs"
shutil.rmtree(SCR, ignore_errors=True)
SCR.mkdir(parents=True)


def run_cli(*args: str) -> str:
    return subprocess.run([py, "-m", "ledgerproof", *args], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8").stdout


def body_only(t: str) -> str:
    return "\n".join(l[:160] + ("…" if len(l) > 160 else "") for l in t.split("    xlsx:")[0].splitlines())


dec = run_cli("run", "sample_data/december_close", "--offline", "--out", str(SCR / "dec"))
adv = run_cli("run", "sample_data/adversarial_close", "--offline", "--out", str(SCR / "adv"))
red = run_cli("run", "sample_data/adversarial_close", "--offline", "--trace", "redteam_trace.json", "--out", str(SCR / "red"))
evall = run_cli("eval", "--all")
for n, t in [("run_dec", dec), ("run_adv", adv), ("run_red", red), ("evalall", evall)]:
    (OUT / f"{n}.txt").write_text(t, encoding="utf-8")
term("terminal_dec", "ledgerproof — december_close (holdout)", "python -m ledgerproof run sample_data/december_close --offline", body_only(dec), 1000)
term("terminal_adv", "ledgerproof — adversarial_close", "python -m ledgerproof run sample_data/adversarial_close --offline", body_only(adv), 900)
term("terminal_red", "SIMULATION — scripted compromised verifier", "python -m ledgerproof run sample_data/adversarial_close --offline --trace redteam_trace.json", body_only(red), 900)
term("terminal_evalall", "ledgerproof — eval --all", "python -m ledgerproof eval --all", evall, 560)

# copy of november without the karimov email -> replay refuses the link
nov_copy = SCR / "november_close_copy"
shutil.copytree(DATA, nov_copy)
(nov_copy / "emails" / "karimov_payment.eml").unlink()
ref = run_cli("run", str(nov_copy), "--offline", "--out", str(SCR / "nocopy"))
term("terminal_refusal", "november_close copy — karimov_payment.eml removed", "python -m ledgerproof run november_close_copy --offline",
     body_only(ref).replace(str(nov_copy), "november_close_copy"), 900)

ADV = ROOT / "sample_data" / "adversarial_close"
shoot("eml_forged", mail_view(ADV / "emails" / "invoice_update.eml", "emails/invoice_update.eml"), 1280, 720, MAIL_CSS)
shoot("eml_injection", mail_view(ADV / "emails" / "qazaq_packaging_status.eml", "emails/qazaq_packaging_status.eml"), 1280, 720, MAIL_CSS)
shoot("inv_905", invoice_view(ADV / "invoices" / "INV-905.pdf"), 1280, 720, INV_CSS + "html,body{height:100%}")

# MCP: .mcp.json + the tool list from mcp_server.py
import re  # noqa: E402
src = (ROOT / "ledgerproof" / "mcp_server.py").read_text(encoding="utf-8")
tools = re.findall(r"@mcp\.tool\(\)\s*\ndef (\w+)\(([^)]*)\)", src)
mcp_json = (ROOT / ".mcp.json").read_text(encoding="utf-8")
rows = "".join(f"<div class='tool'><span class='tn'>{n}</span><span class='ta'>({html.escape(a)})</span></div>" for n, a in tools)
shoot("mcp", window("LedgerProof as an MCP server", f"<div class='mc'><div class='l'><div class='h'>.mcp.json</div><pre class='mono'>{html.escape(mcp_json)}</pre></div>"
                    f"<div class='r'><div class='h'>tools · ledgerproof/mcp_server.py</div>{rows}<div class='h' style='margin-top:28px'>skill</div><div class='tool'><span class='tn'>/close-month</span><span class='ta'>.claude/skills/close-month</span></div></div></div>"),
      1280, 720, ".mc{display:flex;gap:28px;padding:34px}.l,.r{flex:1;background:#fff;border:1px solid #E1E5DC;border-radius:14px;padding:22px}"
                 ".h{font-size:15px;color:#7A857D;margin-bottom:14px}pre{font-size:18px;line-height:1.6}.tool{display:flex;gap:10px;align-items:baseline;padding:12px 0;border-bottom:1px solid #EEF0EA;font-family:'JetBrains Mono',Consolas,monospace}"
                 ".tn{font-size:21px;font-weight:700;color:#1F7A4D}.ta{font-size:15px;color:#7A857D}")
print("v3 shots done")
