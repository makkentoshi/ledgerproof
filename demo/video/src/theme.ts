import { loadFont as loadDisplay } from "@remotion/google-fonts/Manrope";
import { loadFont as loadMono } from "@remotion/google-fonts/JetBrainsMono";
import { Easing, interpolate } from "remotion";

export const display = loadDisplay("normal", { weights: ["400", "500", "600", "700", "800"], subsets: ["latin", "cyrillic"] }).fontFamily;
export const sans = display;
export const serif = display; // legacy name used by older scenes
export const mono = loadMono("normal", { weights: ["400", "500", "700"], subsets: ["latin", "cyrillic"] }).fontFamily;

// Night-ledger palette: deep green ground, one lime accent, warm off-white ink.
export const C = {
  bg: "#050B08",
  deep: "#0A1F17",
  ink: "#EEF1E8",
  soft: "#B9C2B6",
  muted: "#7E8A80",
  rule: "rgba(238,241,232,0.14)",
  accent: "#D6F35B", // lime — the only accent
  accentInk: "#0B1A10",
  accentTint: "rgba(214,243,91,0.14)",
  paper: "#F7F8F4",
  // legacy keys (old scenes)
  term: "#0E1411",
  termText: "#DCE3DA",
  termMuted: "#7F8C84",
};

/** Shared gradients.sh ground for every remocn component and our own scenes. */
export const GROUND = {
  kind: "radial-glow",
  colors: ["#E6FA7A", "#8ED13C", "#1E6B48", "#0B2A20"],
  background: "#030806",
  speed: 0.55,
  loopSeconds: 14,
  warp: 0.38,
  blur: 0.45,
  grain: 0.12,
  seed: 11,
} as any;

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
