import React from "react";
import { AbsoluteFill, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { C, CARD_SHADOW, EASE, EXPO, display, lerp, mono, serif } from "./theme";

/* ------------------------------------------------------------------ */
/* Ground: green radial glow (gradients.sh) + vignette + grain          */
/* ------------------------------------------------------------------ */
export const Ground: React.FC<{ dim?: number; offset?: number; seed?: number }> = ({ offset = 0 }) => {
  const frame = useCurrentFrame();
  const drift = Math.sin((frame + offset * 30) / 90) * 4;
  return (
    <AbsoluteFill style={{ background: `linear-gradient(180deg, #3E9BF0 0%, #7FC0F7 ${32 + drift}%, #CFE7FC ${62 + drift}%, #FFFFFF 100%)` }}>
      <AbsoluteFill style={{ background: "radial-gradient(70% 55% at 50% 108%, rgba(255,255,255,.9) 0%, rgba(255,255,255,0) 70%)" }} />
    </AbsoluteFill>
  );
};

/* ------------------------------------------------------------------ */
/* Kinetic line: words arrive with a directional motion blur (AE look)  */
/* ------------------------------------------------------------------ */
export type Word = string | { t: string; accent?: boolean; mono?: boolean };

export const KineticLine: React.FC<{
  words: Word[];
  at?: number;
  stagger?: number;
  size?: number;
  weight?: number;
  exitAt?: number;
  align?: "center" | "left";
  color?: string;
  style?: React.CSSProperties;
}> = ({ words, at = 0, stagger = 4, size = 96, weight = 600, exitAt, align = "center", color = C.ink, style }) => {
  const frame = useCurrentFrame();
  return (
    <div
      style={{
        display: "flex",
        flexWrap: "wrap",
        justifyContent: align === "center" ? "center" : "flex-start",
        columnGap: size * 0.26,
        rowGap: size * 0.05,
        fontFamily: display,
        fontSize: size,
        fontWeight: weight,
        letterSpacing: "-0.04em",
        lineHeight: 1.05,
        color,
        ...style,
      }}
    >
      {words.map((w, i) => {
        const word = typeof w === "string" ? { t: w } : w;
        const start = at + i * stagger;
        const tIn = interpolate(frame - start, [0, 14], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: EXPO });
        const vIn = interpolate(frame - start, [0, 3, 12], [0, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
        let x = (1 - tIn) * size * 0.9;
        let blur = vIn * size * 0.16 + (1 - tIn) * 6;
        let op = tIn;
        let sx = 1 + vIn * 0.18;
        if (exitAt !== undefined) {
          const e0 = exitAt + i * 2;
          const tOut = interpolate(frame - e0, [0, 10], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: EASE });
          const vOut = interpolate(frame - e0, [0, 5, 10], [0, 1, 0.6], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
          x -= tOut * size * 1.1;
          blur += vOut * size * 0.18;
          op *= 1 - tOut;
          sx += vOut * 0.2;
        }
        return (
          <span
            key={i}
            style={{
              display: "inline-block",
              transform: `translateX(${x}px) scaleX(${sx})`,
              transformOrigin: "left center",
              filter: `blur(${blur}px)`,
              opacity: op,
              color: undefined,
              textDecorationLine: word.accent ? "underline" : undefined,
              textDecorationThickness: word.accent ? Math.max(4, size * 0.06) : undefined,
              textUnderlineOffset: word.accent ? size * 0.12 : undefined,
              textDecorationColor: word.accent ? C.ink : undefined,
              fontFamily: word.mono ? mono : word.accent ? serif : undefined,
              fontStyle: word.accent && !word.mono ? "italic" : undefined,
              fontWeight: word.accent && !word.mono ? 400 : undefined,
              letterSpacing: word.accent && !word.mono ? "-0.01em" : undefined,
                          }}
          >
            {word.t}
          </span>
        );
      })}
    </div>
  );
};

/* ------------------------------------------------------------------ */
/* Caption bar (mandatory on-screen captions)                           */
/* ------------------------------------------------------------------ */
export const Caption: React.FC<{ text: string; at?: number; until?: number }> = ({ text, at = 8, until }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const end = until ?? durationInFrames - 6;
  const t = lerp(frame, at, at + 14, 0, 1) * lerp(frame, end - 8, end, 1, 0);
  return (
    <div style={{ position: "absolute", left: 0, right: 0, bottom: 48, display: "flex", justifyContent: "center", opacity: t, transform: `translateY(${(1 - t) * 8}px)` }}>
      <div
        style={{
          fontFamily: display,
          fontSize: 27,
          fontWeight: 500,
          letterSpacing: "-0.01em",
          color: C.ink,
          background: "#FFFFFF",
          border: `1px solid ${C.rule}`,
          borderRadius: 22,
          boxShadow: CARD_SHADOW,
          padding: "12px 24px",
          maxWidth: 1480,
          textAlign: "center",
          backdropFilter: "blur(14px)",
        }}
      >
        {text}
      </div>
    </div>
  );
};

/* ------------------------------------------------------------------ */
/* Track pill                                                           */
/* ------------------------------------------------------------------ */
export const TrackPill: React.FC<{ at?: number }> = ({ at = 0 }) => {
  const frame = useCurrentFrame();
  const t = lerp(frame, at, at + 16, 0, 1);
  return (
    <div style={{ position: "absolute", top: 56, left: 0, right: 0, display: "flex", justifyContent: "center", opacity: t, transform: `translateY(${(1 - t) * -8}px)` }}>
      <div style={{ display: "flex", alignItems: "center", gap: 12, fontFamily: display, fontSize: 22, fontWeight: 500, color: C.ink, padding: "9px 20px", borderRadius: 999, border: `1px solid ${C.rule}`, background: "#FFFFFF", boxShadow: CARD_SHADOW }}>
        <span style={{ width: 8, height: 8, borderRadius: 8, background: C.accent }} />
        Everyday track <span style={{ color: C.muted }}>·</span> Claude Code Build Day Astana
      </div>
    </div>
  );
};

/* ------------------------------------------------------------------ */
/* Named cursor (multiplayer style) and Figma-style selection box       */
/* ------------------------------------------------------------------ */
type Key = { f: number; x: number; y: number };
const trackXY = (frame: number, keys: Key[]) => ({
  x: interpolate(frame, keys.map((k) => k.f), keys.map((k) => k.x), { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: EXPO }),
  y: interpolate(frame, keys.map((k) => k.f), keys.map((k) => k.y), { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: EXPO }),
});

export const NamedCursor: React.FC<{ name: string; keys: Key[]; tone?: "accent" | "light"; at?: number; clickAt?: number[] }> = ({
  name,
  keys,
  tone = "accent",
  at = 0,
  clickAt = [],
}) => {
  const frame = useCurrentFrame();
  if (frame < at) return null;
  const { x, y } = trackXY(frame, keys);
  const appearT = lerp(frame, at, at + 10, 0, 1);
  const click = clickAt.reduce((s, c) => Math.max(s, interpolate(frame - c, [0, 4, 10], [0, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })), 0);
  const fill = tone === "accent" ? C.lime : C.ink;
  const text = tone === "accent" ? C.ink : "#FFFFFF";
  return (
    <div style={{ position: "absolute", left: x, top: y, opacity: appearT, transform: `scale(${(0.8 + 0.2 * appearT) * (1 - click * 0.12)})`, transformOrigin: "0 0", zIndex: 50 }}>
      <svg width="30" height="30" viewBox="0 0 24 24" style={{ filter: "drop-shadow(0 4px 10px rgba(0,0,0,.45))" }}>
        <path d="M3 2l18 8.2-7.6 2.1L10.6 21z" fill={fill} stroke="rgba(0,0,0,.25)" strokeWidth="1" strokeLinejoin="round" />
      </svg>
      <div style={{ position: "absolute", left: 22, top: 24, fontFamily: display, fontSize: 19, fontWeight: 700, color: text, background: fill, padding: "5px 12px", borderRadius: 999, whiteSpace: "nowrap", boxShadow: "0 6px 16px rgba(0,0,0,.35)" }}>
        {name}
      </div>
    </div>
  );
};

export const SelectBox: React.FC<{ x: number; y: number; w: number; h: number; at: number; tone?: "accent" | "light"; label?: string }> = ({
  x,
  y,
  w,
  h,
  at,
  tone = "accent",
  label,
}) => {
  const frame = useCurrentFrame();
  if (frame < at) return null;
  const t = lerp(frame, at, at + 12, 0, 1, EXPO);
  const col = tone === "accent" ? C.accent : C.ink;
  const hs = 9;
  const handles = [
    [0, 0],
    [1, 0],
    [0, 1],
    [1, 1],
  ];
  return (
    <div style={{ position: "absolute", left: x, top: y, width: w * (0.92 + 0.08 * t), height: h, opacity: t, border: `2px solid ${col}`, zIndex: 40 }}>
      {handles.map(([hx, hy], i) => (
        <span key={i} style={{ position: "absolute", left: `calc(${hx * 100}% - ${hs / 2 + 1}px)`, top: `calc(${hy * 100}% - ${hs / 2 + 1}px)`, width: hs, height: hs, background: C.bg, border: `2px solid ${col}` }} />
      ))}
      {label && (
        <div style={{ position: "absolute", left: -2, top: -34, fontFamily: mono, fontSize: 16, fontWeight: 500, color: "#FFFFFF", background: col, padding: "3px 9px", borderRadius: 4, whiteSpace: "nowrap" }}>
          {label}
        </div>
      )}
    </div>
  );
};

/* ------------------------------------------------------------------ */
/* Guides + measurement pill (macro UI close-up language)               */
/* ------------------------------------------------------------------ */
export const Guides: React.FC<{ x: number; y: number; at: number; value: string }> = ({ x, y, at, value }) => {
  const frame = useCurrentFrame();
  const t = lerp(frame, at, at + 16, 0, 1, EXPO);
  if (frame < at) return null;
  const dash = `repeating-linear-gradient(90deg, ${C.accent} 0 8px, transparent 8px 14px)`;
  const dashV = `repeating-linear-gradient(0deg, ${C.accent} 0 8px, transparent 8px 14px)`;
  return (
    <>
      <div style={{ position: "absolute", left: 0, top: y, width: `${t * 100}%`, height: 1.5, background: dash, opacity: 0.6 }} />
      <div style={{ position: "absolute", left: x, top: 0, width: 1.5, height: `${t * 100}%`, background: dashV, opacity: 0.6 }} />
      <div style={{ position: "absolute", left: x - 7, top: y - 7, width: 14, height: 14, borderRadius: 14, background: C.accent, opacity: t }} />
      <div
        style={{
          position: "absolute",
          left: x + 26,
          top: y + 22,
          fontFamily: mono,
          fontSize: 24,
          color: C.ink,
          padding: "8px 16px",
          borderRadius: 12,
          border: `1.5px solid ${C.accent}`,
          background: "#FFFFFF",
          boxShadow: CARD_SHADOW,
          opacity: t,
          transform: `translateY(${(1 - t) * 10}px)`,
          whiteSpace: "nowrap",
        }}
      >
        {value}
      </div>
    </>
  );
};

/* ------------------------------------------------------------------ */
/* Tilted 3D product surface with velocity-based motion blur            */
/* ------------------------------------------------------------------ */
export type TiltKey = { f: number; rx?: number; ry?: number; rz?: number; z?: number; x?: number; y?: number; s?: number };
const tv = (frame: number, keys: TiltKey[], p: keyof TiltKey, d: number) => {
  const ks = keys.filter((k) => k[p] !== undefined);
  if (!ks.length) return d;
  if (ks.length === 1) return ks[0][p] as number;
  return interpolate(frame, ks.map((k) => k.f), ks.map((k) => k[p] as number), { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: EXPO });
};

export const Tilt: React.FC<{
  src: string;
  width: number;
  keys: TiltKey[];
  radius?: number;
  blurScale?: number;
  shadow?: boolean;
  children?: React.ReactNode;
}> = ({ src, width, keys, radius = 18, blurScale = 0.5, shadow = true, children }) => {
  const frame = useCurrentFrame();
  const at = (f: number) => ({
    rx: tv(f, keys, "rx", 0),
    ry: tv(f, keys, "ry", 0),
    rz: tv(f, keys, "rz", 0),
    z: tv(f, keys, "z", 0),
    x: tv(f, keys, "x", 0),
    y: tv(f, keys, "y", 0),
    s: tv(f, keys, "s", 1),
  });
  const a = at(frame);
  const b = at(frame - 1);
  const vel = Math.abs(a.x - b.x) + Math.abs(a.y - b.y) + Math.abs(a.z - b.z) * 0.5 + (Math.abs(a.rx - b.rx) + Math.abs(a.ry - b.ry)) * 8;
  const blur = Math.min(18, vel * blurScale * 0.25);
  return (
    <AbsoluteFill style={{ perspective: 2200, perspectiveOrigin: "50% 40%", alignItems: "center", justifyContent: "center" }}>
      <div
        style={{
          width,
          transform: `translate3d(${a.x}px, ${a.y}px, ${a.z}px) rotateX(${a.rx}deg) rotateY(${a.ry}deg) rotateZ(${a.rz}deg) scale(${a.s})`,
          transformStyle: "preserve-3d",
          filter: blur > 0.3 ? `blur(${blur}px)` : undefined,
          position: "relative",
        }}
      >
        <Img
          src={staticFile(src)}
          style={{
            width: "100%",
            display: "block",
            borderRadius: Math.max(radius, 22),
            boxShadow: shadow ? "0 0 0 1px rgba(11,15,20,.06), 0 40px 110px -30px rgba(16,58,110,.45)" : undefined,
          }}
        />
        {children}
      </div>
    </AbsoluteFill>
  );
};

/* ------------------------------------------------------------------ */
/* Logo: "equals that turns into a tick" + wordmark letters fly in       */
/* ------------------------------------------------------------------ */
export const LogoMark: React.FC<{ size?: number; draw?: number; color?: string }> = ({ size = 120, draw = 1 }) => (
  <svg width={size} height={size} viewBox="0 0 64 64" fill="none">
    <rect width="64" height="64" rx="15" fill="#050B08" />
    <g transform="translate(6.65 9.77) scale(0.78)">
      <path d="M9 42 H55" stroke="#D6F35B" strokeWidth="7" strokeLinecap="round" strokeDasharray={46} strokeDashoffset={46 * (1 - Math.min(1, draw * 1.4))} />
      <path d="M9 26 H37 L43.5 32.5 L56 15" stroke="#D6F35B" strokeWidth="7" strokeLinecap="round" strokeLinejoin="round" strokeDasharray={70} strokeDashoffset={70 * (1 - draw)} />
    </g>
  </svg>
);

export const Logo: React.FC<{ at?: number; size?: number; showTag?: boolean }> = ({ at = 0, size = 130 }) => {
  const frame = useCurrentFrame();
  const f = frame - at;
  const draw = lerp(f, 6, 28, 0, 1, EASE);
  const letters = "LedgerProof".split("");
  const seeds = [[-220, -90], [160, 120], [-80, 160], [240, -140], [-300, 60], [120, -180], [-160, -150], [280, 90], [60, 190], [-260, 140], [200, -60]];
  return (
    <div style={{ display: "flex", alignItems: "center", gap: size * 0.2 }}>
      <div style={{ transform: `scale(${0.6 + 0.4 * lerp(f, 0, 18, 0, 1, EXPO)}) rotate(${lerp(f, 0, 22, -20, 0, EXPO)}deg)`, borderRadius: size * 0.23, boxShadow: CARD_SHADOW }}>
        <LogoMark size={size} draw={draw} />
      </div>
      <div style={{ display: "flex", alignItems: "baseline", fontSize: size * 0.78, lineHeight: 1, color: C.ink }}>
        {letters.map((ch, i) => {
          const s = 14 + i * 2;
          const t = lerp(f, s, s + 16, 0, 1, EXPO);
          const v = interpolate(f - s, [0, 4, 14], [0, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
          const [dx, dy] = seeds[i];
          const proof = false; // wordmark matches assets/logo.svg: one weight, ink
          return (
            <span
              key={i}
              style={{
                display: "inline-block",
                fontFamily: proof ? serif : display,
                fontStyle: proof ? "italic" : "normal",
                fontWeight: proof ? 400 : 700,
                letterSpacing: proof ? "-0.01em" : "-0.045em",
                fontSize: proof ? size * 0.9 : undefined,
                color: proof ? C.accent : C.ink,
                opacity: t,
                transform: `translate(${dx * (1 - t)}px, ${dy * (1 - t)}px) rotate(${(1 - t) * (i % 2 ? 24 : -24)}deg)`,
                filter: `blur(${v * 10 + (1 - t) * 4}px)`,
              }}
            >
              {ch}
            </span>
          );
        })}
      </div>
    </div>
  );
};

/* Light streak wipe used as a cut accent (ref: spark streak transitions) */
export const Streak: React.FC<{ at: number; y?: number }> = ({ at, y = 540 }) => {
  const frame = useCurrentFrame();
  const t = interpolate(frame - at, [0, 14], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: EASE });
  if (frame < at || t >= 1) return null;
  return (
    <div
      style={{
        position: "absolute",
        top: y - 3,
        left: -400 + t * 2700,
        width: 520,
        height: 6,
        borderRadius: 6,
        background: `linear-gradient(90deg, transparent, ${C.accent})`,
        filter: "blur(1.5px)",
        opacity: 1 - t * 0.3,
      }}
    />
  );
};
