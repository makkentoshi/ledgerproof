import React from "react";
import { AbsoluteFill, Sequence, useCurrentFrame } from "remotion";
import { SerifRise } from "@/components/remocn/serif-rise";
import { C, appear, lerp, mono, sans, serif } from "../theme";
import { Caption } from "../ui";

/** 0:00–0:12 — track + problem. */
export const Hook: React.FC = () => {
  const frame = useCurrentFrame();
  const riseOut = lerp(frame, 150, 168, 1, 0);
  return (
    <AbsoluteFill style={{ background: C.bg, fontFamily: sans }}>
      {/* Track line: says the track in the first second */}
      <div
        style={{
          position: "absolute",
          top: 70,
          left: 0,
          right: 0,
          display: "flex",
          justifyContent: "center",
          ...appear(frame, 4, 18, 8),
        }}
      >
        <div
          style={{
            display: "flex",
            gap: 14,
            alignItems: "center",
            fontSize: 26,
            color: C.soft,
            padding: "10px 22px",
            border: `1px solid ${C.rule}`,
            borderRadius: 999,
            background: C.paper,
          }}
        >
          <span style={{ width: 9, height: 9, borderRadius: 9, background: C.accent }} />
          Everyday track <span style={{ color: C.muted }}>·</span> Claude Code Build Day Astana
        </div>
      </div>

      <AbsoluteFill style={{ opacity: riseOut }}>
        <SerifRise
          lines={["Closing the month", "by hand."]}
          highlight="by hand."
          theme="light"
          background="transparent"
          ink={C.ink}
          accent={C.accent}
          grain={false}
          scale={0.62}
        />
      </AbsoluteFill>

      <Sequence durationInFrames={160} layout="none">
        <AbsoluteFill style={{ opacity: riseOut }}>
          <Caption at={50} text="LedgerProof — a local month-end close agent for freelancers and sole proprietors." />
        </AbsoluteFill>
      </Sequence>

      {/* Problem statement */}
      <Sequence from={160} layout="none">
        <ProblemBeat />
      </Sequence>
    </AbsoluteFill>
  );
};

const ProblemBeat: React.FC = () => {
  const frame = useCurrentFrame();
  const items = [
    { k: "Bank statement", d: "CSV in cp1251, one line per payment" },
    { k: "Invoices", d: "PDFs and broken scans" },
    { k: "Supplier emails", d: "discounts and “paid from my wife’s card”" },
  ];
  return (
    <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", paddingBottom: 60 }}>
      <div
        style={{
          fontFamily: serif,
          fontSize: 76,
          lineHeight: 1.08,
          color: C.ink,
          textAlign: "center",
          maxWidth: 1400,
          ...appear(frame, 0, 20, 14),
        }}
      >
        Every month, a freelancer matches three sources{" "}
        <span style={{ fontStyle: "italic", color: C.accent }}>line by line.</span>
      </div>
      <div style={{ display: "flex", gap: 28, marginTop: 64 }}>
        {items.map((it, i) => (
          <div
            key={it.k}
            style={{
              width: 400,
              padding: "26px 30px",
              background: C.paper,
              border: `1px solid ${C.rule}`,
              borderRadius: 18,
              ...appear(frame, 22 + i * 8, 18, 16),
            }}
          >
            <div style={{ fontSize: 30, fontWeight: 500, color: C.ink }}>{it.k}</div>
            <div style={{ fontSize: 22, color: C.muted, marginTop: 8, fontFamily: sans }}>{it.d}</div>
          </div>
        ))}
      </div>
      <Caption
        at={50}
        text="Hours of matching every month — and duplicate charges and missing receipts still slip through."
      />
    </AbsoluteFill>
  );
};

export const _mono = mono;
