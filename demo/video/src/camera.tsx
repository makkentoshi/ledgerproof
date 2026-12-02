import React from "react";
import { AbsoluteFill, Img, interpolate, staticFile, useCurrentFrame } from "remotion";
import { C, EASE, mono } from "./theme";

/**
 * Camera rig. Keyframes are scene-relative frames; between keys we ease with EASE.
 * x/y are the point (in px of the 1920×1080 stage) the camera centers on; scale is zoom.
 * Wrap any surface in <Camera keys=[...]> to get slow, confident push-ins and pans.
 */
export type CamKey = { f: number; x?: number; y?: number; scale?: number; rotate?: number };

const STAGE_W = 1920;
const STAGE_H = 1080;

const track = (frame: number, keys: CamKey[], prop: keyof CamKey, fallback: number) => {
  const ks = keys.filter((k) => k[prop] !== undefined);
  if (ks.length === 0) return fallback;
  if (ks.length === 1) return ks[0][prop] as number;
  return interpolate(
    frame,
    ks.map((k) => k.f),
    ks.map((k) => k[prop] as number),
    { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: EASE },
  );
};

export const Camera: React.FC<{ keys: CamKey[]; children: React.ReactNode }> = ({ keys, children }) => {
  const frame = useCurrentFrame();
  const x = track(frame, keys, "x", STAGE_W / 2);
  const y = track(frame, keys, "y", STAGE_H / 2);
  const s = track(frame, keys, "scale", 1);
  const r = track(frame, keys, "rotate", 0);
  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      <AbsoluteFill
        style={{
          width: STAGE_W,
          height: STAGE_H,
          transformOrigin: "0 0",
          transform: `translate(${STAGE_W / 2}px, ${STAGE_H / 2}px) rotate(${r}deg) scale(${s}) translate(${-x}px, ${-y}px)`,
        }}
      >
        {children}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/**
 * Screen slot: a real product surface (screenshot / recording frame from public/shots/)
 * or, until the UI settles, a labelled placeholder of the same size.
 * Swap `src` in shots.ts after re-running demo/capture.ps1 — no scene code changes needed.
 */
export const Screen: React.FC<{
  src?: string | null;
  label: string;
  width: number;
  height: number;
  x: number;
  y: number;
  chrome?: "browser" | "window" | "none";
  scrollY?: number; // px to scroll a tall screenshot inside the frame
  style?: React.CSSProperties;
}> = ({ src, label, width, height, x, y, chrome = "browser", scrollY = 0, style }) => {
  const bar = chrome === "none" ? 0 : 44;
  return (
    <div
      style={{
        position: "absolute",
        left: x,
        top: y,
        width,
        height,
        background: C.paper,
        border: `1px solid ${C.rule}`,
        borderRadius: 18,
        overflow: "hidden",
        boxShadow: "0 1px 2px rgba(31,27,22,0.05), 0 30px 60px -30px rgba(31,27,22,0.28)",
        ...style,
      }}
    >
      {chrome !== "none" && (
        <div
          style={{
            height: bar,
            display: "flex",
            alignItems: "center",
            gap: 8,
            padding: "0 18px",
            borderBottom: `1px solid ${C.rule}`,
            background: "#F7F2E9",
          }}
        >
          {[0, 1, 2].map((i) => (
            <span key={i} style={{ width: 11, height: 11, borderRadius: 11, background: "#DDD3C2" }} />
          ))}
          <span style={{ marginLeft: 14, fontFamily: mono, fontSize: 15, color: C.muted }}>{label}</span>
        </div>
      )}
      <div style={{ position: "absolute", top: bar, left: 0, right: 0, bottom: 0, overflow: "hidden" }}>
        {src ? (
          <Img
            src={staticFile(src)}
            style={{ width: "100%", display: "block", transform: `translateY(${-scrollY}px)` }}
          />
        ) : (
          <div
            style={{
              position: "absolute",
              inset: 18,
              border: `1.5px dashed ${C.rule}`,
              borderRadius: 12,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              fontFamily: mono,
              fontSize: 22,
              color: C.muted,
            }}
          >
            {label} · screen goes here
          </div>
        )}
      </div>
    </div>
  );
};
