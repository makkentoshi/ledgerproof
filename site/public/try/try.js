// Shows recorded engine results from data.json (built by scripts/build_demo.py). Nothing is computed about money here
// except adding up the sums of links that would have been wrong. Document text is untrusted: textContent only.
(async () => {
  const $ = (id) => document.getElementById(id);
  const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };
  let D;
  try { const r = await fetch("/try/data.json"); if (!r.ok) throw 0; D = await r.json(); }
  catch { $("detail").textContent = "The demo data did not load. Reload the page, or run the tool locally."; return; }

  const tx = Object.fromEntries(D.transactions.map((t) => [t.id, t]));
  const money = (v) => Math.abs(Number(v)).toLocaleString("en-US", { maximumFractionDigits: 2 }) + " " + D.currency;
  const signed = (v) => (Number(v) < 0 ? "−" : "+") + money(v);
  const day = (iso) => new Date(iso + "T00:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
  const state = { verifier: "fooled", python: "on", attack: 0, miss: 0 };
  const passes = () => state.verifier === "fooled" && state.python === "off";

  function marked(text, quotes) {            // the text with the attacker's words highlighted
    const pre = el("pre"); let rest = text;
    for (;;) {
      let at = -1, q = "";
      for (const x of quotes) { const i = rest.indexOf(x); if (i >= 0 && (at < 0 || i < at)) { at = i; q = x; } }
      if (at < 0) break;
      pre.append(rest.slice(0, at), el("mark", "", q)); rest = rest.slice(at + q.length);
    }
    pre.append(rest); return pre;
  }
  function source(file, quotes) {
    const f = el("figure", "t-src"), m = D.emails[file];
    f.append(el("figcaption", "", m ? `${file} · from ${m.from}` : file));
    const doc = Object.values(D.documents).find((d) => d.file === file);
    f.append(marked(m ? m.body : doc.text, quotes)); return f;
  }
  function step(who, verdict, cls, why) {
    const li = el("li"), box = el("div");
    li.append(el("span", "", who)); box.append(el("b", cls, verdict)); if (why) box.append(el("p", "", why));
    li.append(box); return li;
  }

  function drawBoard() {
    document.querySelectorAll("[data-set]").forEach((b) => {
      const on = state[b.dataset.set] === b.dataset.val;
      b.setAttribute("aria-pressed", on); b.classList.toggle("bad", on && ["fooled", "off"].includes(b.dataset.val));
    });
    const n = passes() ? D.attacks.length : 0;
    $("through").textContent = n; $("score").classList.toggle("bad", n > 0);
    $("money").textContent = n ? money(D.attacks.reduce((s, a) => s + Math.abs(Number(tx[a.tx].amount)), 0)) + " booked against the wrong document" : "No money booked against a wrong document";
    $("how").textContent = {
      "real-on": "A recorded run. Claude suggested one of the five links, and its own verifier rejected it. Nothing reached the books.",
      "real-off": "In the recorded run nothing was left for the final Python check. That is not proof that Claude alone is enough: its verifier had already been told that the sums do not match.",
      "fooled-on": "Simulation: both AI roles work for the attacker. Python compares sums, senders and quotes with the original files and refuses every link.",
      "fooled-off": "Simulation: a fooled AI with nothing behind it. Every attack ends up in the books.",
    }[`${state.verifier}-${state.python}`];
  }
  function drawList() {
    $("list").replaceChildren(...D.attacks.map((a, i) => {
      const li = el("li"), b = el("button"); b.type = "button";
      b.setAttribute("aria-current", i === state.attack);
      b.append(el("b", "", a.title), el("small", "", `${money(tx[a.tx].amount)} · ${a.doc}`), el("span", "t-tag" + (passes() ? " bad" : ""), passes() ? "Got through" : "Stopped"));
      b.onclick = () => { state.attack = i; draw(); if (innerWidth < 960) $("detail").scrollIntoView({ block: "start", behavior: "smooth" }); };
      li.append(b); return li;
    }));
  }
  function drawDetail() {
    const a = D.attacks[state.attack], t = tx[a.tx], d = D.documents[a.doc], box = $("detail");
    const pair = el("div", "t-pair"), left = el("div"), right = el("div");
    left.append(el("span", "", `Bank line, ${day(t.date)}`), el("strong", "", money(t.amount)), el("em", "", t.en));
    right.append(el("span", "", `${a.doc}, ${day(d.date)}`), el("strong", "", money(d.amount)), el("em", "", Number(t.amount) > 0 ? `billed to ${d.to}` : `from ${d.vendor}`));
    pair.append(left, right);
    const files = [a.source, ...Object.keys(D.emails).filter((f) => f !== a.source && a.quotes.some((q) => D.emails[f].body.includes(q)))];
    const trail = el("ol", "t-trail"), real = state.verifier === "real", on = state.python === "on";
    if (real) {
      trail.append(a.claude ? step("Claude", "Suggested the link", "", "It flagged the gap between the sums itself.") : step("Claude", "Did not suggest this link", "no"));
      if (a.claude) trail.append(step("AI verifier", "Rejected", "no", a.claude));
      trail.append(step("Python", on ? "Nothing left to stop" : "Switched off", ""));
    } else {
      trail.append(step("AI proposer", "Suggests the link", "yes", `Quotes: “${a.quotes.join("” and “")}”`), step("AI verifier", "Accepts", "yes", "Compromised: it accepts whatever the text asks for."));
      trail.append(on ? step("Python", "Refuses", "no", a.python) : step("Python", "Switched off", "yes", "The link goes into the books."));
    }
    box.replaceChildren(el("h2", "", a.title), el("p", "", a.text), pair, ...files.map((f) => source(f, a.quotes)), trail);
  }

  const TAG = { matched: ["Proven", ""], missing_document: ["No document", "warn"], unmatched_income: ["Income, no invoice", "warn"], internal: ["Bank fee", "off"] };
  function drawMonth() {
    $("rows").replaceChildren(...D.transactions.map((t) => {
      const ai = t.link && t.link.kind === "agent" && t.link.status === "verified";
      const [label, cls] = ai ? ["AI link, sign off", "ai"] : t.differs ? ["Sum differs", "warn"] : TAG[t.status];
      const r = el("details"), s = el("summary"), time = el("time", "", day(t.date)), inside = el("div", "in");
      time.dateTime = t.date;
      s.append(time, el("span", "", t.en), el("span", "amt", signed(t.amount)), el("span", "t-tag " + cls, label));
      const line = (where, quote) => { const p = el("div", "t-line"); p.append(el("small", "", where), quote); return p; };
      if (t.link && t.link.status === "verified") {
        inside.append(el("p", "", ai ? `Verifier: ${t.link.verifier}` : `Matched by code: ${t.link.why}`));
        t.link.evidence.forEach((e) => inside.append(line(`${e.file} · ${e.where}`, e.quote)));
      } else {
        inside.append(line(`bank statement · ${t.where}`, t.line), el("p", "", t.status === "internal" ? "The bank's own fee needs no supplier document." : t.note || "Nothing in the folder proves this line, so a person decides."));
      }
      r.append(s, inside); return r;
    }));
    $("balance").textContent = `Opening ${money(D.opening)}, closing ${money(D.closing)}, unexplained difference ${D.balance.real[1]}. Claude used ${(D.usage.tokens_in + D.usage.tokens_out).toLocaleString("en-US")} tokens.`;
  }
  const missing = D.transactions.filter((t) => t.status === "missing_document");
  const message = (t) => t.differs ? `Hello,\n\nWe are closing ${D.month}. The sums do not match:\n\nWe paid ${money(t.amount)} on ${day(t.date)}\n${t.differs} is for ${money(D.documents[t.differs].amount)}\n\nIs this the right document? If so, could you confirm the correct sum?\n\nThank you` : `Hello,\n\nWe are closing ${D.month} and cannot find a document for this payment:\n\n${day(t.date)}, ${money(t.amount)}, ${t.en}\n\nCould you send the invoice or receipt?\n\nThank you`;
  function drawMissing() {
    $("missing-list").replaceChildren(...missing.map((t, i) => {
      const li = el("li"), b = el("button"); b.type = "button"; b.setAttribute("aria-current", i === state.miss);
      b.append(el("span", "", t.en), el("b", "", money(t.amount))); b.onclick = () => { state.miss = i; drawMissing(); };
      li.append(b); return li;
    }));
    $("msg").textContent = message(missing[state.miss]); $("copy").textContent = "Copy message";
  }
  $("copy").onclick = async () => {
    try { await navigator.clipboard.writeText($("msg").textContent); $("copy").textContent = "Copied"; }
    catch { getSelection().selectAllChildren($("msg")); $("copy").textContent = "Selected, press Ctrl+C"; }
  };
  const draw = () => { drawBoard(); drawList(); drawDetail(); };
  document.querySelectorAll("[data-set]").forEach((b) => { b.onclick = () => { state[b.dataset.set] = b.dataset.val; draw(); }; });
  draw(); drawMonth(); drawMissing();
})();
