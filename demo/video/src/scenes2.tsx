import React from "react";
import { AbsoluteFill, Img, Sequence, staticFile, useCurrentFrame } from "remotion";
import { LooksLikeThis } from "@/components/remocn/looks-like-this";
import { ShardsToGrid } from "@/components/remocn/shards-to-grid";
import { ScreenshotTour } from "@/components/remocn/screenshot-tour";
import { ShotAnswers } from "@/components/remocn/shot-answers";
import { UpClose } from "@/components/remocn/up-close";
import { BeforeAfter } from "@/components/remocn/before-after";
import { GridMontage } from "@/components/remocn/grid-montage";
import { AGENT, EVAL_ROWS, INVARIANT } from "./data";
import { C, display, lerp, mono, EXPO } from "./theme";
import { Caption, Ground, Guides, KineticLine, Logo, LogoMark, NamedCursor, SelectBox, Streak, Tilt, TrackPill } from "./kit";

const shot = (n: string) => staticFile(`shots/${n}.png`);
const brand = { fontFamily: display, accent: C.accent, ink: C.ink, background: "transparent", theme: "light" as const };

/* 1 ─ Open: track + problem, kinetic */
export const Open: React.FC = () => (
  <AbsoluteFill>
    <Ground />
    <TrackPill at={4} />
    <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", padding: "0 160px" }}>
      <KineticLine words={["Every", "month,", "freelancers"]} at={14} size={104} exitAt={86} />
      <KineticLine words={["close", "the", "books", { t: "by hand.", accent: true }]} at={30} size={104} exitAt={90} style={{ marginTop: 6 }} />
      <Sequence from={104} layout="none">
        <AbsoluteFill style={{ alignItems: "center", justifyContent: "center" }}>
          <KineticLine words={["Hours", "of", "matching.", "Missed", { t: "duplicates.", accent: true }]} size={84} weight={600} />
          <KineticLine words={["Lost", "receipts."]} at={20} size={84} weight={600} style={{ marginTop: 8 }} />
        </AbsoluteFill>
      </Sequence>
    </AbsoluteFill>
    <Caption text="Every month a freelancer matches a bank statement against invoices and emails — and still loses money on duplicates and missing receipts." at={20} />
  </AbsoluteFill>
);

/* 2 ─ Looks like this: the raw cp1251 export */
export const Looks: React.FC = () => (
  <AbsoluteFill>
    <Ground />
    <LooksLikeThis {...brand} lead="Month-end close starts with" word="this" end="." src={shot("raw_csv")} aspect={16 / 9} duration="cp1251" />
    <Caption text="The bank export is cp1251. Open it as UTF-8 and half the descriptions are gone." at={40} />
  </AbsoluteFill>
);

/* 3 ─ Meet + logo */
export const Meet: React.FC = () => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill>
      <Ground offset={4} seed={23} />
      <Sequence durationInFrames={44} layout="none">
        <AbsoluteFill style={{ alignItems: "center", justifyContent: "center" }}>
          <KineticLine words={["Meet"]} size={220} weight={700} exitAt={30} />
        </AbsoluteFill>
      </Sequence>
      <Sequence from={40} layout="none">
        <AbsoluteFill style={{ alignItems: "center", justifyContent: "center" }}>
          <Logo size={150} />
          <div style={{ marginTop: 34, opacity: lerp(frame, 90, 106, 0, 1), fontFamily: display, fontSize: 34, fontWeight: 500, color: C.soft, letterSpacing: "-0.01em" }}>
            A local month-end close agent
          </div>
        </AbsoluteFill>
      </Sequence>
      <Streak at={36} y={560} />
      <Caption text="LedgerProof — runs on your laptop, reads the folder you already have." at={70} />
    </AbsoluteFill>
  );
};

/* 4 ─ The folder: shards → grid */
export const Folder: React.FC = () => (
  <AbsoluteFill>
    <Ground />
    <ShardsToGrid
      {...brand}
      images={[shot("bank_csv"), shot("inv_101"), shot("eml_karimov"), shot("corrupted"), shot("eml_newsletter"), shot("inv_aws")]}
      title="november_close"
      status="15 tx · 12 docs · 6 emails"
      headline="One folder. One command."
      labels={["bank_statement_nov2026.csv", "INV-101.pdf", "karimov_payment.eml", "corrupted_scan.pdf · 0 bytes", "newsletter.eml · spam"]}
      ctaLabel="Run"
      logo={<LogoMark size={22} />}
    />
    <Caption text="A real month: cp1251 bank CSV, 12 invoices, a 0-byte scan, 6 emails — one of them spam." at={30} />
  </AbsoluteFill>
);

/* 5 ─ The command: terminal flies in (3D) */
export const Command: React.FC = () => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill>
      <Ground dim={0.15} seed={5} />
      <Tilt
        src="shots/terminal_run.png"
        width={1500}
        keys={[
          { f: 0, rx: 58, rz: -14, z: -900, y: 420, s: 1 },
          { f: 40, rx: 22, rz: -6, z: -200, y: 60 },
          { f: 120, rx: 8, rz: -2, z: 40, y: -40 },
          { f: 180, rx: 4, rz: 0, z: 120, y: -140 },
        ]}
      />
      <div style={{ position: "absolute", left: 120, top: 120, opacity: lerp(frame, 20, 34, 0, 1) }}>
        <div style={{ fontFamily: mono, fontSize: 40, color: C.ink, background: "#FFFFFF", border: `1.5px solid ${C.accent}`, borderRadius: 12, padding: "12px 22px" }}>
          <span style={{ color: C.accent }}>$ </span>python -m ledgerproof run
        </div>
      </div>
      <Caption text="One command. Offline here: no API key, replaying a verified Claude trace." at={30} />
    </AbsoluteFill>
  );
};

/* 6 ─ Engine: screenshot tour over the Reconciled sheet */
export const Engine: React.FC = () => (
  <AbsoluteFill>
    <Ground />
    <ScreenshotTour
      {...brand}
      ink="#FFFFFF"
      src={shot("xlsx_reconciled")}
      screenshotWidth={2880}
      screenshotHeight={1800}
      framesPerStop={45}
      dim={0.6}
      stops={[
        { x: 89, y: 395, width: 1700, height: 230, label: "duplicate · TX003 repeats TX002 — dispute drafted" },
        { x: 89, y: 471, width: 1700, height: 230, label: "split · 1 450 000.00 = 900 000.00 + 550 000.00" },
        { x: 89, y: 547, width: 1700, height: 230, label: "fx · 60.00 USD × 512.04 = 30 722.40 KZT" },
        { x: 89, y: 624, width: 1700, height: 230, label: "adjusted · 400 000 → 350 000, discount from an email" },
      ]}
    />
    <Caption text="Step 1 — Python Decimal does the money: exact, FX, split payments, email discounts, duplicates." at={16} />
  </AbsoluteFill>
);

/* 7 ─ Agent: Claude proposes, isolated verifier disposes (multiplayer-cursor language) */
const BankCard: React.FC<{ x: number; y: number; line: string; amount: string; at: number }> = ({ x, y, line, amount, at }) => {
  const frame = useCurrentFrame();
  const t = lerp(frame, at, at + 16, 0, 1, EXPO);
  return (
    <div style={{ position: "absolute", left: x, top: y, width: 760, padding: "22px 26px", borderRadius: 18, background: C.paper, color: "#15201B", opacity: t, transform: `translateY(${(1 - t) * 30}px)`, boxShadow: "0 30px 80px -30px rgba(0,0,0,.7)" }}>
      <div style={{ fontFamily: mono, fontSize: 16, color: "#6B776E" }}>bank_statement_nov2026.csv</div>
      <div style={{ display: "flex", justifyContent: "space-between", marginTop: 10, fontFamily: mono, fontSize: 26 }}>
        <span>{line}</span>
        <span style={{ fontWeight: 700 }}>{amount}</span>
      </div>
    </div>
  );
};

export const Agent: React.FC = () => {
  const frame = useCurrentFrame();
  const s1 = AGENT.steps[0];
  const s2 = AGENT.steps[1];
  const verdict = (at: number, text: string) => {
    const t = lerp(frame, at, at + 14, 0, 1, EXPO);
    return (
      <div style={{ position: "absolute", left: 120, bottom: 140, width: 1680, opacity: t, transform: `translateY(${(1 - t) * 14}px)`, display: "flex", gap: 18, alignItems: "flex-start" }}>
        <span style={{ fontFamily: mono, fontSize: 20, fontWeight: 700, color: C.accentInk, background: C.accent, padding: "6px 12px", borderRadius: 6, whiteSpace: "nowrap" }}>verifier · accepted</span>
        <span style={{ fontFamily: display, fontSize: 25, color: C.soft, lineHeight: 1.4 }}>“{text}”</span>
      </div>
    );
  };
  return (
    <AbsoluteFill>
      <Ground dim={0.2} offset={8} seed={41} />
      <div style={{ position: "absolute", left: 120, top: 70 }}>
        <KineticLine words={[{ t: "Claude", accent: true }, "proposes."]} size={64} align="left" at={4} />
        <KineticLine words={["An", "isolated", "verifier", "disposes."]} size={64} align="left" at={150} />
      </div>

      {/* Link 1: KARIMOVA ↔ INV-202 via email */}
      <Sequence durationInFrames={250} layout="none">
        <BankCard x={120} y={300} line="21.11.2026 · KARIMOVA AIGERIM P2P" amount="+180 000,00" at={10} />
        <div style={{ position: "absolute", left: 960, top: 250, width: 860, borderRadius: 16, overflow: "hidden", opacity: lerp(frame, 24, 40, 0, 1), boxShadow: "0 30px 80px -30px rgba(0,0,0,.7)" }}>
          <Img src={shot("eml_karimov")} style={{ width: "100%", display: "block" }} />
        </div>
        <SelectBox x={136} y={356} w={500} h={42} at={52} label="TX011" />
        <SelectBox x={985} y={426} w={600} h={30} at={78} label="karimov_payment.eml · body" />
        <NamedCursor name="Claude" tone="accent" at={40} keys={[{ f: 40, x: 760, y: 620 }, { f: 52, x: 610, y: 385 }, { f: 78, x: 1570, y: 450 }, { f: 120, x: 1500, y: 560 }]} clickAt={[52, 78]} />
        <div style={{ position: "absolute", left: 120, top: 470, width: 760, opacity: lerp(frame, 96, 110, 0, 1), fontFamily: display, fontSize: 24, color: C.soft, lineHeight: 1.45 }}>
          <span style={{ color: C.accent, fontFamily: mono, fontSize: 20 }}>proposal · TX011 ↔ INV-202 </span>
          <br />
          {s1?.reasoning}
        </div>
        <NamedCursor name="Verifier" tone="light" at={150} keys={[{ f: 150, x: 1880, y: 900 }, { f: 172, x: 1180, y: 640 }, { f: 240, x: 1150, y: 660 }]} clickAt={[176]} />
        {frame >= 176 && verdict(176, s1?.reason.split(". ").slice(0, 2).join(". ") + ".")}
      </Sequence>

      {/* Link 2: PAYONEER ↔ INV-204 via email */}
      <Sequence from={250} layout="none">
        <BankCard x={120} y={300} line="29.11.2026 · PAYONEER*UPWORK 8812" amount="500.00 USD" at={0} />
        <div style={{ position: "absolute", left: 960, top: 250, width: 860, borderRadius: 16, overflow: "hidden", opacity: lerp(frame, 260, 274, 0, 1), boxShadow: "0 30px 80px -30px rgba(0,0,0,.7)" }}>
          <Img src={shot("eml_acme")} style={{ width: "100%", display: "block" }} />
        </div>
        <SelectBox x={136} y={356} w={520} h={42} at={30} label="TX015" />
        <SelectBox x={985} y={393} w={480} h={60} at={50} label="acme_payment.eml" />
        <NamedCursor name="Claude" tone="accent" at={0} keys={[{ f: 0, x: 1500, y: 560 }, { f: 30, x: 630, y: 385 }, { f: 50, x: 1450, y: 450 }]} clickAt={[30, 50]} />
        <NamedCursor name="Verifier" tone="light" at={80} keys={[{ f: 80, x: 1880, y: 900 }, { f: 100, x: 1180, y: 640 }]} clickAt={[104]} />
        {frame >= 354 && verdict(354, s2?.reason.split(". ").slice(1, 3).join(". ") + ".")}
      </Sequence>
      <Caption text="Step 2 — Claude links what rules can't, with quotes as evidence. A separate verifier sees only the link and raw snippets." at={20} />
    </AbsoluteFill>
  );
};

/* 8 ─ Not a stub: delete the email, the link disappears */
export const NotStub: React.FC = () => (
  <AbsoluteFill>
    <Ground />
    <ShotAnswers
      {...brand}
      question="What if we delete the email?"
      answer="Delete the email and the link is gone."
      src={shot("terminal_refusal")}
      aspect={1440 / 560}
      url="november_close copy · karimov_payment.eml removed"
    />
    <Caption text="Remove karimov_payment.eml and the replay refuses: no evidence, no link. It is not a stub." at={30} />
  </AbsoluteFill>
);

/* 9 ─ Balance invariant, honest */
export const Balance: React.FC = () => {
  const frame = useCurrentFrame();
  const parts = [INVARIANT.opening, "+", `(${INVARIANT.sum})`, "−", INVARIANT.closing, "="];
  return (
    <AbsoluteFill>
      <Ground dim={0.25} offset={12} seed={3} />
      <AbsoluteFill style={{ alignItems: "center", paddingTop: 250 }}>
        <div style={{ fontFamily: display, fontSize: 26, color: C.muted, marginBottom: 22, opacity: lerp(frame, 0, 12, 0, 1) }}>Balance invariant</div>
        <KineticLine words={parts.map((p, i) => ({ t: p, mono: i % 2 === 0 }))} size={50} weight={500} stagger={5} at={6} style={{ flexWrap: "nowrap", whiteSpace: "nowrap" }} />
        <KineticLine words={[{ t: INVARIANT.diff, accent: true, mono: true }]} size={170} weight={700} at={44} style={{ marginTop: 18, whiteSpace: "nowrap" }} />
      </AbsoluteFill>
      <Guides x={1370} y={560} at={70} value="= quarantined line 10 · -5 000,00" />
      <div style={{ position: "absolute", left: 0, right: 0, top: 800, display: "flex", justifyContent: "center", opacity: lerp(frame, 110, 126, 0, 1) }}>
        <span style={{ fontFamily: mono, fontSize: 24, color: C.accentInk, background: C.accent, padding: "8px 18px", borderRadius: 8 }}>explained · needs manual review</span>
      </div>
      <Caption text="The month should close to 0.00. It's off by 5 000.00 — traced to the broken bank line it quarantined, and flagged instead of hidden." at={30} />
    </AbsoluteFill>
  );
};

/* 10 ─ Up close: the live formula */
export const Formula: React.FC = () => (
  <AbsoluteFill>
    <Ground />
    <UpClose
      {...brand}
      src={shot("xlsx_summary")}
      aspect={1280 / 900}
      close="Up close, a live =SUM."
      wide="From here, a month your accountant can check."
      focus={{ x: 0.2, y: 0.075 }}
      zoom={3.2}
      readoutLabel="monthly_close.xlsx"
    />
    <Caption text="Step 3 — monthly_close.xlsx keeps live formulas: change a line and the difference recalculates." at={30} />
  </AbsoluteFill>
);

/* 11 ─ Before / after */
export const BeforeAfterScene: React.FC = () => (
  <AbsoluteFill>
    <Ground />
    <BeforeAfter {...brand} before={shot("bank_csv")} after={shot("xlsx_reconciled")} beforeLabel="Bank export" afterLabel="Reconciled" title="Same month. Reconciled." fit="contain" />
    <Caption text="Every line ends in exactly one status, with file, line and quote behind it." at={30} />
  </AbsoluteFill>
);

/* 12 ─ Outputs montage */
export const Outputs: React.FC = () => (
  <AbsoluteFill>
    <Ground />
    <GridMontage
      background="transparent"
      theme="light"
      fontFamily={display}
      accent={C.accent}
      beat={13}
      images={[shot("ui_files"), shot("xlsx_summary"), shot("eml_dispute"), shot("csv_import"), shot("xlsx_audit"), shot("ui_top_after"), shot("xlsx_reconciled"), shot("report_top"), shot("terminal_dec"), shot("ui_files")]}
    />
    <Caption text="Real artifacts: XLSX with live formulas and an Evidence Audit Trail, an unsent dispute .eml to the bank, accounting_import.csv, report.html." at={20} />
  </AbsoluteFill>
);

/* 13 ─ Proof: eval */
export const Proof: React.FC = () => {
  const frame = useCurrentFrame();
  const stats = [
    { v: "15/15", k: "statuses" },
    { v: "10/10", k: "links found" },
    { v: "100%", k: "precision" },
    { v: "0", k: "crashes on dirty input" },
  ];
  return (
    <AbsoluteFill>
      <Ground dim={0.2} offset={16} seed={29} />
      <Tilt src="shots/terminal_eval.png" width={1000} keys={[{ f: 0, ry: -28, rx: 10, x: 560, z: -500 }, { f: 60, ry: -18, rx: 6, x: 500, z: -300 }, { f: 300, ry: -12, rx: 4, x: 470, z: -220 }]} />
      <div style={{ position: "absolute", left: 120, top: 150 }}>
        <KineticLine words={["Scored", "against", { t: "ground truth.", accent: true }]} size={60} align="left" at={6} />
        <div style={{ marginTop: 50, display: "grid", gridTemplateColumns: "repeat(2, 300px)", rowGap: 36 }}>
          {stats.map((s, i) => {
            const t = lerp(frame, 30 + i * 8, 46 + i * 8, 0, 1, EXPO);
            return (
              <div key={s.k} style={{ opacity: t, transform: `translateY(${(1 - t) * 20}px)`, filter: `blur(${(1 - t) * 8}px)` }}>
                <div style={{ fontFamily: mono, fontSize: 76, fontWeight: 700, color: C.ink, letterSpacing: "-0.04em" }}>{s.v}</div>
                <div style={{ fontFamily: display, fontSize: 22, color: C.muted }}>{s.k}</div>
              </div>
            );
          })}
        </div>
        <div style={{ marginTop: 44, opacity: lerp(frame, 120, 136, 0, 1), fontFamily: display, fontSize: 30, color: C.soft }}>
          All {EVAL_ROWS.length} checks PASS · works offline, no API key
        </div>
      </div>
      <Caption text="python -m ledgerproof eval — every check PASS; the same result offline, with no API key." at={20} />
    </AbsoluteFill>
  );
};

/* 14 ─ Built with Claude Code */
export const Built: React.FC = () => {
  const frame = useCurrentFrame();
  const rows = [
    ["subagents", "parsers and exporters built in parallel"],
    ["isolated verifier", "a second call that never sees the first one's reasoning"],
    ["eval-first", "ground_truth.json and the eval before the engine"],
    ["/close-month", "a Claude Code skill that runs the whole close"],
  ];
  return (
    <AbsoluteFill>
      <Ground offset={20} seed={17} />
      <div style={{ position: "absolute", left: 160, top: 170 }}>
        <div style={{ position: "relative" }}>
          <KineticLine words={["Built", "with", "Claude", "Code."]} size={110} weight={700} align="left" at={4} />
          <SelectBox x={495} y={-4} w={700} h={130} at={34} label="the team's co-builder" />
          <NamedCursor name="team" tone="light" at={24} keys={[{ f: 24, x: 1400, y: 400 }, { f: 40, x: 1190, y: 122 }]} clickAt={[34]} />
        </div>
        <div style={{ marginTop: 70, display: "flex", flexDirection: "column", gap: 22 }}>
          {rows.map(([k, d], i) => {
            const t = lerp(frame, 60 + i * 10, 76 + i * 10, 0, 1, EXPO);
            return (
              <div key={k} style={{ display: "flex", gap: 30, alignItems: "baseline", opacity: t, transform: `translateX(${(1 - t) * 60}px)`, filter: `blur(${(1 - t) * 6}px)` }}>
                <span style={{ width: 360, fontFamily: mono, fontSize: 30, color: C.accent }}>{k}</span>
                <span style={{ fontFamily: display, fontSize: 32, color: C.ink, letterSpacing: "-0.01em" }}>{d}</span>
              </div>
            );
          })}
        </div>
      </div>
      <Caption text="Built in one day with Claude Code: subagents, an isolated verifier, eval-first, and a /close-month skill." at={20} />
    </AbsoluteFill>
  );
};

/* 15 ─ End card */
export const End: React.FC = () => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill>
      <Ground offset={24} />
      <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", paddingBottom: 60 }}>
        <Logo size={130} />
        <div style={{ marginTop: 40 }}>
          <KineticLine words={["Close", "the", "month.", "Prove", "every", { t: "line.", accent: true }]} size={54} weight={600} at={40} />
        </div>
        <div style={{ marginTop: 34, opacity: lerp(frame, 80, 96, 0, 1), fontFamily: display, fontSize: 24, color: C.muted }}>
          Everyday track · Claude Code Build Day Astana · <span style={{ fontFamily: mono, color: C.soft }}>Everyday/ledgerproof/README.md</span>
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
