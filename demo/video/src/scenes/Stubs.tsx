import React from "react";
import { AbsoluteFill, Sequence, useCurrentFrame } from "remotion";
import { SerifRise } from "@/components/remocn/serif-rise";
import { Camera, Screen } from "../camera";
import { AGENT, ENGINE, EVAL_ROWS, INVARIANT, REFUSAL, TRAP } from "../data";
import { SHOTS } from "../shots";
import { C, appear, lerp, mono, sans, serif } from "../theme";
import { Caption, Card, Check, Cross, Headline, Scene, Tag } from "../ui";

/* ------------------------------------------------------------------ */
/* 0:30–0:48  Engine — deterministic matches tick in                    */
/* ------------------------------------------------------------------ */
export const Engine: React.FC = () => {
  const frame = useCurrentFrame();
  return (
    <Scene
      chapter="Step 1 · Deterministic engine (Python Decimal)"
      caption="Exact, FX with the bank's rate, split payments, a discount found in an email — and a duplicate charge flagged."
      captionAt={30}
    >
      <Camera
        keys={[
          { f: 0, x: 960, y: 540, scale: 1 },
          { f: 80, x: 960, y: 540, scale: 1 },
          { f: 520, x: 900, y: 520, scale: 1.05 },
        ]}
      >
        <div style={{ position: "absolute", left: 96, top: 130, width: 840 }}>
          <Headline size={56} style={appear(frame, 4, 20, 14)}>
            Python does the arithmetic. <span style={{ fontStyle: "italic", color: C.accent }}>Every tenge.</span>
          </Headline>
          <div style={{ display: "flex", flexDirection: "column", gap: 12, marginTop: 28 }}>
            {ENGINE.map((m, i) => (
              <MatchRow key={m.tx} m={m} delay={40 + i * 42} />
            ))}
          </div>
        </div>
        <Screen
          src={SHOTS.reportTop}
          label="report.html · transactions"
          x={990}
          y={170}
          width={840}
          height={720}
          scrollY={lerp(frame, 120, 480, 300, 420)}
          style={appear(frame, 18, 24, 30)}
        />
      </Camera>
    </Scene>
  );
};

const MatchRow: React.FC<{ m: (typeof ENGINE)[number]; delay: number }> = ({ m, delay }) => {
  const frame = useCurrentFrame();
  const tick = lerp(frame, delay + 14, delay + 28, 0, 1);
  return (
    <Card style={{ padding: "12px 20px", display: "flex", gap: 16, alignItems: "center", ...appear(frame, delay, 16, 12) }}>
      {m.flag ? <Cross size={30} color={C.accent} /> : <Check size={30} progress={tick} />}
      <div style={{ flex: 1, minWidth: 0 }}>
        <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
          <span style={{ fontFamily: mono, fontSize: 20, color: C.ink }}>{m.tx}</span>
          <span style={{ color: C.muted }}>↔</span>
          <span style={{ fontFamily: mono, fontSize: 20, color: C.ink }}>{m.doc}</span>
          <Tag tone={m.flag ? "accent" : "plain"}>{m.kind}</Tag>
        </div>
        <div style={{ fontFamily: mono, fontSize: 18, color: C.soft, marginTop: 6 }}>{m.math}</div>
        {m.note && (
          <div style={{ fontSize: 16, color: C.muted, marginTop: 4, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
            {m.note}
          </div>
        )}
      </div>
    </Card>
  );
};

/* ------------------------------------------------------------------ */
/* 0:48–1:02  Agent — Claude proposes, isolated verifier disposes       */
/* ------------------------------------------------------------------ */
export const Agent: React.FC = () => {
  const frame = useCurrentFrame();
  const steps = AGENT.steps;
  return (
    <Scene
      chapter="Step 2 · Claude proposes, an isolated verifier disposes"
      caption="What the engine can't match, Claude links with evidence. A separate verifier sees only the link and raw snippets — and can say no."
      captionAt={24}
    >
      <Camera
        keys={[
          { f: 0, x: 960, y: 540, scale: 1.0 },
          { f: 200, x: 960, y: 540, scale: 1.0 },
          { f: 420, x: 1060, y: 540, scale: 1.04 },
        ]}
      >
        <div style={{ position: "absolute", left: 96, right: 96, top: 150, display: "flex", gap: 40 }}>
          <AgentColumn
            title="Claude · proposer"
            sub="claude-opus-5-5 · reads bank lines, PDFs, emails"
            delay={6}
          >
            {steps.length === 0 && <Pending text="proposals from cached_trace.json" />}
            {steps.map((s, i) => (
              <div key={i} style={{ ...appear(frame, 30 + i * 60, 16, 10) }}>
                <div style={{ fontFamily: mono, fontSize: 19 }}>
                  {s.bank} <span style={{ color: C.muted }}>↔</span> {s.docLabel}
                </div>
                <div style={{ display: "-webkit-box", WebkitLineClamp: 3, WebkitBoxOrient: "vertical" as any, overflow: "hidden", fontSize: 18, color: C.soft, marginTop: 6, lineHeight: 1.4 }}>{s.reasoning}</div>
              </div>
            ))}
          </AgentColumn>
          <AgentColumn title="Verifier · isolated" sub="never sees the proposer's reasoning" delay={14}>
            {steps.length === 0 && <Pending text="accept / reject + reasons from the trace" />}
            {steps.map((s, i) => (
              <div key={i} style={{ display: "flex", gap: 12, ...appear(frame, 60 + i * 60, 16, 10) }}>
                {s.verdict === "accept" ? <Check size={28} /> : <Cross size={28} color={C.accent} />}
                <div>
                  <div style={{ fontFamily: mono, fontSize: 18, color: s.verdict === "accept" ? C.ink : C.accent }}>
                    {s.verdict === "accept" ? "accepted" : "rejected"} · {s.tx} ↔ {s.doc}
                  </div>
                  <div style={{ display: "-webkit-box", WebkitLineClamp: 3, WebkitBoxOrient: "vertical" as any, overflow: "hidden", fontSize: 17, color: C.soft, marginTop: 4, lineHeight: 1.4 }}>{s.reason}</div>
                </div>
              </div>
            ))}
          </AgentColumn>
        </div>
        <RefusalCard delay={250} />
      </Camera>
    </Scene>
  );
};

const RefusalCard: React.FC<{ delay: number }> = ({ delay }) => {
  const frame = useCurrentFrame();
  return (
    <Card
      style={{
        position: "absolute",
        left: 96,
        right: 96,
        top: 690,
        padding: "20px 28px",
        display: "flex",
        gap: 22,
        alignItems: "center",
        border: `1px solid ${C.accent}`,
        ...appear(frame, delay, 20, 16),
      }}
    >
      <Tag tone="accent">not a stub</Tag>
      <div style={{ fontSize: 22, color: C.ink }}>
        Delete <span style={{ fontFamily: mono }}>{REFUSAL.removed}</span> and the replay refuses — the link is gone:
        <div style={{ fontFamily: mono, fontSize: 18, color: C.soft, marginTop: 6 }}>{REFUSAL.line}</div>
      </div>
    </Card>
  );
};

const AgentColumn: React.FC<{ title: string; sub: string; delay: number; children: React.ReactNode }> = ({
  title,
  sub,
  delay,
  children,
}) => {
  const frame = useCurrentFrame();
  return (
    <Card style={{ flex: 1, padding: "26px 32px", minHeight: 500, ...appear(frame, delay, 20, 20) }}>
      <div style={{ fontFamily: serif, fontSize: 46, color: C.ink }}>{title}</div>
      <div style={{ fontSize: 19, color: C.muted, marginTop: 4, marginBottom: 26 }}>{sub}</div>
      <div style={{ display: "flex", flexDirection: "column", gap: 22 }}>{children}</div>
    </Card>
  );
};

const Pending: React.FC<{ text: string }> = ({ text }) => (
  <div
    style={{
      border: `1.5px dashed ${C.rule}`,
      borderRadius: 12,
      padding: "40px 24px",
      textAlign: "center",
      fontFamily: mono,
      fontSize: 19,
      color: C.muted,
    }}
  >
    {text}
  </div>
);

/* ------------------------------------------------------------------ */
/* 1:02–1:07  Balance invariant                                          */
/* ------------------------------------------------------------------ */
export const Invariant: React.FC = () => {
  const frame = useCurrentFrame();
  const parts = [INVARIANT.opening, "+", `(${INVARIANT.sum})`, "−", INVARIANT.closing, "=", INVARIANT.diff];
  return (
    <Scene
      caption="The month must close to 0.00. It's off by 5 000.00 — LedgerProof traces it to the broken bank line it quarantined and flags it for review instead of hiding it."
      captionAt={40}
    >
      <Camera keys={[{ f: 0, scale: 0.97 }, { f: 240, scale: 1.03 }]}>
        <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", paddingBottom: 90 }}>
          <div style={{ fontSize: 24, color: C.muted, marginBottom: 24, ...appear(frame, 0, 14, 8) }}>Balance invariant</div>
          <div style={{ display: "flex", gap: 22, alignItems: "baseline" }}>
            {parts.map((p, i) => (
              <span
                key={i}
                style={{
                  fontFamily: i % 2 === 0 ? serif : sans,
                  fontSize: i === parts.length - 1 ? 96 : 60,
                  color: i === parts.length - 1 ? C.accent : i % 2 === 0 ? C.ink : C.muted,
                  ...appear(frame, 6 + i * 6, 16, 14),
                }}
              >
                {p}
              </span>
            ))}
          </div>
          <div style={{ fontFamily: mono, fontSize: 22, color: C.soft, marginTop: 30, ...appear(frame, 70, 18, 10) }}>
            {INVARIANT.explained}
          </div>
          <div style={{ marginTop: 26, ...appear(frame, 100, 18, 10) }}>
            <Tag tone="accent" style={{ fontSize: 24, padding: "8px 18px" }}>
              explained by quarantine · needs manual review
            </Tag>
          </div>
        </AbsoluteFill>
      </Camera>
    </Scene>
  );
};

/* ------------------------------------------------------------------ */
/* 1:07–1:36  Outputs — four real files                                 */
/* ------------------------------------------------------------------ */
const OUT_BEATS: {
  key: string;
  title: string;
  file: string;
  caption: string;
  cam: { f: number; x?: number; y?: number; scale?: number }[];
}[] = [
  {
    key: "xlsxSummary",
    title: "A spreadsheet that stays alive",
    file: "monthly_close.xlsx · Summary",
    caption: "monthly_close.xlsx — live =SUM / =COUNTIF formulas, so the accountant can change a line and watch the difference.",
    cam: [{ f: 0, x: 960, y: 560, scale: 1 }, { f: 90, x: 960, y: 560, scale: 1 }, { f: 210, x: 760, y: 420, scale: 1.35 }],
  },
  {
    key: "xlsxAudit",
    title: "Every number has a source",
    file: "monthly_close.xlsx · Evidence Audit Trail",
    caption: "Evidence Audit Trail: file, line or page, and the quoted text behind every match.",
    cam: [{ f: 0, x: 760, y: 540, scale: 1.25 }, { f: 210, x: 1160, y: 600, scale: 1.25 }],
  },
  {
    key: "emlDispute",
    title: "The email you'd write anyway",
    file: "drafts/dispute_duplicate_TX002.eml",
    caption: "A ready dispute to the bank for the duplicate Figma charge — plus document requests and a summary for the accountant.",
    cam: [{ f: 0, x: 960, y: 520, scale: 1.05 }, { f: 210, x: 960, y: 600, scale: 1.2 }],
  },
  {
    key: "csvImport",
    title: "Straight into the books",
    file: "accounting_import.csv",
    caption: "accounting_import.csv for the accounting system, and report.html to review it all in a browser.",
    cam: [{ f: 0, x: 960, y: 540, scale: 1 }, { f: 210, x: 1060, y: 540, scale: 1.12 }],
  },
];

export const OUT_BEAT_LEN = 222;

export const Outputs: React.FC = () => (
  <Scene chapter="Step 3 · Files that plug into real work">
    {OUT_BEATS.map((b, i) => (
      <Sequence key={b.key} from={i * OUT_BEAT_LEN} durationInFrames={OUT_BEAT_LEN} layout="none">
        <OutputBeat beat={b} />
      </Sequence>
    ))}
  </Scene>
);

const OutputBeat: React.FC<{ beat: (typeof OUT_BEATS)[number] }> = ({ beat }) => {
  const frame = useCurrentFrame();
  const fade = Math.min(lerp(frame, 0, 12, 0, 1), lerp(frame, OUT_BEAT_LEN - 12, OUT_BEAT_LEN, 1, 0));
  return (
    <AbsoluteFill style={{ opacity: fade }}>
      <Camera keys={beat.cam}>
        <div style={{ position: "absolute", left: 96, top: 128 }}>
          <Headline size={56} style={appear(frame, 2, 18, 10)}>
            {beat.title}
          </Headline>
        </div>
        <Screen
          src={SHOTS[beat.key]}
          label={beat.file}
          chrome="window"
          x={250}
          y={225}
          width={1420}
          height={700}
          style={appear(frame, 6, 22, 24)}
        />
      </Camera>
      <Caption text={beat.caption} at={16} />
    </AbsoluteFill>
  );
};

/* ------------------------------------------------------------------ */
/* 1:36–1:49  Proof — eval + offline                                    */
/* ------------------------------------------------------------------ */
export const Proof: React.FC = () => {
  const frame = useCurrentFrame();
  return (
    <Scene
      chapter="Proof · python -m ledgerproof eval"
      caption="15/15 statuses, 10/10 links, every check PASS against ground truth — and it works offline, with no API key, by replaying a verified Claude trace."
      captionAt={30}
    >
      <Camera keys={[{ f: 0, x: 960, y: 540, scale: 1 }, { f: 380, x: 960, y: 540, scale: 1.03 }]}>
        <Card style={{ position: "absolute", left: 96, top: 150, width: 900, padding: "26px 32px", ...appear(frame, 4, 20, 16) }}>
          {EVAL_ROWS.map((r, i) => (
            <div
              key={r.k}
              style={{
                display: "flex",
                justifyContent: "space-between",
                padding: "12px 0",
                borderBottom: i < EVAL_ROWS.length - 1 ? `1px solid ${C.rule}` : "none",
                fontFamily: mono,
                fontSize: 22,
                ...appear(frame, 20 + i * 10, 14, 8),
              }}
            >
              <span style={{ color: C.soft }}>{r.k}</span>
              <span style={{ color: r.pass ? C.ink : C.accent }}>{r.v}</span>
            </div>
          ))}
        </Card>
        <Screen src={SHOTS.evalRun} label="terminal · ledgerproof eval" x={1060} y={150} width={760} height={420} style={appear(frame, 30, 20, 20)} />
        <Card style={{ position: "absolute", left: 1060, top: 610, width: 760, padding: "26px 30px", ...appear(frame, 120, 20, 16) }}>
          <Tag tone="accent">OFFLINE / CACHED TRACE</Tag>
          <div style={{ fontFamily: serif, fontSize: 44, marginTop: 14, lineHeight: 1.1 }}>No API key? Same close, same proof.</div>
          <div style={{ fontSize: 20, color: C.muted, marginTop: 10 }}>
            Trap check: {TRAP.doc} is never forced onto {TRAP.tx}.
          </div>
        </Card>
      </Camera>
    </Scene>
  );
};

/* ------------------------------------------------------------------ */
/* 1:49–1:56  Built with Claude Code                                    */
/* ------------------------------------------------------------------ */
export const Built: React.FC = () => {
  const frame = useCurrentFrame();
  const points = [
    { k: "Subagents", d: "parsers and exporters built in parallel" },
    { k: "Isolated verifier", d: "a second Claude call that can't see the first one's reasoning" },
    { k: "Eval-first", d: "ground_truth.json and the eval came before the engine" },
  ];
  return (
    <Scene chapter="How we built it" caption="Built in one day with Claude Code: subagents, an isolated verifier, eval-first." captionAt={20}>
      <Camera keys={[{ f: 0, scale: 1 }, { f: 220, scale: 1.04 }]}>
        <div style={{ position: "absolute", left: 96, top: 160, width: 760 }}>
          <Headline size={72} style={appear(frame, 2, 18, 12)}>
            Built with <span style={{ fontStyle: "italic", color: C.accent }}>Claude Code.</span>
          </Headline>
          <div style={{ display: "flex", flexDirection: "column", gap: 18, marginTop: 40 }}>
            {points.map((p, i) => (
              <div key={p.k} style={{ ...appear(frame, 20 + i * 12, 16, 10) }}>
                <div style={{ fontSize: 30, fontWeight: 500 }}>{p.k}</div>
                <div style={{ fontSize: 22, color: C.muted, marginTop: 4 }}>{p.d}</div>
              </div>
            ))}
          </div>
        </div>
        <Screen src={SHOTS.claudeCode} label="Claude Code session" chrome="window" x={930} y={160} width={890} height={700} style={appear(frame, 10, 22, 24)} />
      </Camera>
    </Scene>
  );
};

/* ------------------------------------------------------------------ */
/* 1:56–2:00  End card                                                  */
/* ------------------------------------------------------------------ */
export const End: React.FC = () => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill style={{ background: C.bg, fontFamily: sans }}>
      <AbsoluteFill style={{ transform: "translateY(-60px)" }}>
        <SerifRise
          lines={["Close the month.", "Prove every line."]}
          highlight="Prove every line."
          theme="light"
          background="transparent"
          ink={C.ink}
          accent={C.accent}
          grain={false}
          scale={0.6}
        />
      </AbsoluteFill>
      <div
        style={{
          position: "absolute",
          bottom: 110,
          left: 0,
          right: 0,
          textAlign: "center",
          ...appear(frame, 70, 18, 10),
        }}
      >
        <div style={{ fontFamily: serif, fontSize: 56, color: C.ink }}>LedgerProof</div>
        <div style={{ fontSize: 24, color: C.muted, marginTop: 8 }}>
          Everyday track · Claude Code Build Day Astana ·{" "}
          <span style={{ fontFamily: mono }}>Everyday/ledgerproof/README.md</span>
        </div>
      </div>
    </AbsoluteFill>
  );
};
