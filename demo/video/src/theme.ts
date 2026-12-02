import { loadFont as loadSerif } from "@remotion/google-fonts/InstrumentSerif";
import { loadFont as loadSans } from "@remotion/google-fonts/Inter";
import { loadFont as loadMono } from "@remotion/google-fonts/JetBrainsMono";
import { Easing, interpolate } from "remotion";

export const serif = loadSerif("normal", { weights: ["400"], subsets: ["latin"] }).fontFamily;
loadSerif("italic", { weights: ["400"], subsets: ["latin"] });
export const sans = loadSans("normal", { weights: ["400", "500", "600"], subsets: ["latin", "cyrillic"] }).fontFamily;
export const mono = loadMono("normal", { weights: ["400", "500"], subsets: ["latin", "cyrillic"] }).fontFamily;

export const C = {
  bg: "#F3EEE4",
  paper: "#FBF8F2",
  ink: "#1F1B16",
  soft: "#4A443C",
  muted: "#857C70",
  rule: "#E2DACB",
  accent: "#B5522F", // terracotta — the only accent
  accentTint: "#F3E2D8",
  term: "#1F1B16",
  termText: "#EDE6D8",
  termMuted: "#9A9083",
};

export const EASE = Easing.bezier(0.22, 1, 0.36, 1);

/** Entrance: fade + rise, frame-relative. */
export const appear = (frame: number, delay = 0, dur = 18, dist = 18) => {
  const t = interpolate(frame - delay, [0, dur], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE,
  });
  return { opacity: t, transform: `translateY(${(1 - t) * dist}px)` } as const;
};

export const fadeOut = (frame: number, start: number, dur = 14) =>
  interpolate(frame, [start, start + dur], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

export const lerp = (frame: number, a: number, b: number, from: number, to: number) =>
  interpolate(frame, [a, b], [from, to], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: EASE });
