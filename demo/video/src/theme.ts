import { loadFont as loadInter } from "@remotion/google-fonts/Inter";
import { loadFont as loadSerif } from "@remotion/google-fonts/InstrumentSerif";
import { loadFont as loadMono } from "@remotion/google-fonts/JetBrainsMono";
import { Easing, interpolate } from "remotion";

export const display = loadInter("normal", { weights: ["400", "500", "600", "700"], subsets: ["latin", "cyrillic"] }).fontFamily;
export const sans = display;
export const serif = loadSerif("italic", { weights: ["400"], subsets: ["latin"] }).fontFamily;
export const mono = loadMono("normal", { weights: ["400", "500", "700"], subsets: ["latin", "cyrillic"] }).fontFamily;

// Sky brand (matches the LedgerProof UI): sky gradient, white cards, ink pills, blue accent, lime highlight.
export const C = {
  bg: "#FFFFFF",
  deep: "#3E9BF0",
  ink: "#0B0F14",
  soft: "#3A4350",
  muted: "#6B7480",
  rule: "rgba(11,15,20,0.10)",
  accent: "#0B3B8C", // deep blue: readable on the sky ground
  accentInk: "#FFFFFF",
  lime: "#D6F36A",
  accentTint: "rgba(31,122,224,0.10)",
  paper: "#FFFFFF",
  ok: "#15803D",
  bad: "#DC2626",
  warn: "#B45309",
  term: "#0E1411",
  termText: "#DCE3DA",
  termMuted: "#7F8C84",
};

export const CARD_SHADOW = "0 1px 2px rgba(11,15,20,.06), 0 24px 60px -24px rgba(16,58,110,.35)";

/** remocn components render on our sky ground: transparent background, light theme. */
export const GROUND = { kind: "radial-glow", colors: ["#FFFFFF", "#CFE7FC", "#7FC0F7", "#3E9BF0"], background: "#3E9BF0", grain: 0.04, seed: 11 } as any;

export const EASE = Easing.bezier(0.22, 1, 0.36, 1);
export const EXPO = Easing.bezier(0.16, 1, 0.3, 1);

export const appear = (frame: number, delay = 0, dur = 18, dist = 18) => {
  const t = interpolate(frame - delay, [0, dur], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: EASE });
  return { opacity: t, transform: `translateY(${(1 - t) * dist}px)` } as const;
};
export const fadeOut = (frame: number, start: number, dur = 14) =>
  interpolate(frame, [start, start + dur], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
export const lerp = (frame: number, a: number, b: number, from: number, to: number, easing = EASE) =>
  interpolate(frame, [a, b], [from, to], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing });
