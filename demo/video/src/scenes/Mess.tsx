import React from "react";
import { AbsoluteFill, Sequence, useCurrentFrame } from "remotion";
import { FILES, RUN_LINES } from "../data";
import { C, appear, lerp, mono } from "../theme";
import { Card, Scene, Tag } from "../ui";
import { Screen } from "../camera";
import { SHOTS } from "../shots";

/** 0:12–0:30 — the messy folder, then one command. */
export const Mess: React.FC = () => {
  const frame = useCurrentFrame();
  const shift = lerp(frame, 250, 290, 0, 1);
  return (
    <Scene
      chapter="The input · sample_data/november_close"
      caption="A real month: a cp1251 bank export, 11 PDFs, a 0-byte scan, 5 emails — one is spam. One command."
      captionAt={20}
    >
      <AbsoluteFill
        style={{
          padding: "150px 96px 160px",
          display: "flex",
          flexDirection: "row",
          gap: 48,
        }}
      >
        <div
          style={{
            width: 760,
            flexShrink: 0,
            display: "flex",
            flexDirection: "column",
            gap: 18,
            transform: `translateX(${(1 - shift) * 484}px)`,
          }}
        >
          <FolderRow label="bank" delay={6}>
            <FileChip name={FILES.bank.name} kind="csv" delay={8} />
            <Tag tone="accent" style={{ ...appear(frame, 20, 14, 6) }}>cp1251</Tag>
          </FolderRow>
          <div style={{ ...appear(frame, 26, 16, 8), marginLeft: 6 }}>
            <span style={{ fontFamily: mono, fontSize: 18, color: C.muted }}>line 10 · </span>
            <span style={{ fontFamily: mono, fontSize: 18, color: C.accent, textDecoration: "line-through" }}>
              {FILES.badRow}
            </span>
          </div>
          <FolderRow label="invoices/" delay={34}>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 10 }}>
              {FILES.invoices.map((f, i) => (
                <FileChip key={f} name={f} kind="pdf" delay={38 + i * 3} />
              ))}
              <FileChip name={FILES.broken} kind="pdf" delay={38 + FILES.invoices.length * 3} broken />
            </div>
          </FolderRow>
          <FolderRow label="emails/" delay={84}>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 10 }}>
              {FILES.emails.map((f, i) => (
                <FileChip key={f} name={f} kind="eml" delay={88 + i * 4} muted={f === "newsletter.eml"} />
              ))}
            </div>
          </FolderRow>
        </div>
        <Sequence from={262} layout="none">
          <div style={{ position: "absolute", right: 96, top: 140 }}>
            {SHOTS.terminalRun ? (
              <Screen src={SHOTS.terminalRun} label="terminal" chrome="none" x={0} y={0} width={900} height={560} />
            ) : (
              <Terminal />
            )}
          </div>
        </Sequence>
      </AbsoluteFill>
    </Scene>
  );
};

const FolderRow: React.FC<{ label: string; delay: number; children: React.ReactNode }> = ({
  label,
  delay,
  children,
}) => {
  const frame = useCurrentFrame();
  return (
    <div style={{ display: "flex", gap: 22, alignItems: "flex-start", ...appear(frame, delay, 16, 10) }}>
      <div style={{ width: 130, paddingTop: 10, fontFamily: mono, fontSize: 20, color: C.muted }}>{label}</div>
      <div style={{ flex: 1, display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap" }}>{children}</div>
    </div>
  );
};

const FileChip: React.FC<{ name: string; kind: string; delay: number; broken?: boolean; muted?: boolean }> = ({
  name,
  kind,
  delay,
  broken,
  muted,
}) => {
  const frame = useCurrentFrame();
  return (
    <div
      style={{
        display: "flex",
        alignItems: "center",
        gap: 10,
        padding: "9px 14px",
        background: C.paper,
        border: `1px ${broken ? "dashed" : "solid"} ${broken ? C.accent : C.rule}`,
        borderRadius: 10,
        fontFamily: mono,
        fontSize: 18,
        color: muted ? C.muted : C.ink,
        ...appear(frame, delay, 12, 8),
      }}
    >
      <span
        style={{
          fontSize: 13,
          padding: "2px 6px",
          borderRadius: 5,
          background: broken ? C.accentTint : "#EEE7DA",
          color: broken ? C.accent : C.soft,
          textTransform: "uppercase",
        }}
      >
        {kind}
      </span>
      {name}
      {broken && <span style={{ color: C.accent, fontSize: 15 }}>0 bytes</span>}
    </div>
  );
};

const Terminal: React.FC = () => {
  const frame = useCurrentFrame();
  const cmd = RUN_LINES[0].s;
  const typed = Math.min(cmd.length, Math.max(0, Math.floor((frame - 14) * 1.6)));
  const typedDone = 14 + cmd.length / 1.6;
  return (
    <div style={{ width: 900, ...appear(frame, 0, 22, 30) }}>
      <Card style={{ background: C.term, border: "1px solid #2E2923", overflow: "hidden" }}>
        <div style={{ display: "flex", gap: 8, padding: "16px 20px", borderBottom: "1px solid #2E2923" }}>
          {[0, 1, 2].map((i) => (
            <span key={i} style={{ width: 12, height: 12, borderRadius: 12, background: "#3A342D" }} />
          ))}
          <span style={{ marginLeft: 14, fontFamily: mono, fontSize: 16, color: C.termMuted }}>
            ledgerproof — offline
          </span>
        </div>
        <div style={{ padding: "22px 26px 28px", fontFamily: mono, fontSize: 19, lineHeight: 1.6, minHeight: 470 }}>
          <div style={{ color: C.termText }}>
            <span style={{ color: C.accent }}>$ </span>
            {cmd.slice(0, typed)}
            {typed < cmd.length && Math.floor(frame / 15) % 2 === 0 && <span>▍</span>}
          </div>
          {RUN_LINES.slice(1).map((l, i) => {
            const at = typedDone + 10 + i * 9;
            if (frame < at) return null;
            const icon = l.t === "ok" ? "✔" : l.t === "bad" ? "✘" : "·";
            return (
              <div
                key={i}
                style={{
                  color: l.t === "bad" ? "#E79C7E" : l.t === "ok" ? C.termText : C.termMuted,
                  whiteSpace: "nowrap",
                  overflow: "hidden",
                  textOverflow: "ellipsis",
                }}
              >
                {icon} {l.s}
              </div>
            );
          })}
        </div>
      </Card>
    </div>
  );
};
