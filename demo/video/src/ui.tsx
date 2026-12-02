import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { C, appear, fadeOut, mono, sans, serif } from "./theme";

/** Scene shell: cream ground, chapter eyebrow top-left, mandatory caption at the bottom. */
export const Scene: React.FC<{
  chapter?: string;
  caption?: string;
  captionAt?: number;
  children: React.ReactNode;
}> = ({ chapter, caption, captionAt = 10, children }) => {
  const frame = useCurrentFrame();
  const { durationInFrames, width, height } = useVideoConfig();
  const out = fadeOut(frame, durationInFrames - 10, 10);
  const vertical = height > width;
  return (
    <AbsoluteFill style={{ background: C.bg, fontFamily: sans, color: C.ink }}>
      <AbsoluteFill style={{ opacity: out }}>
        {chapter && (
          <div
            style={{
              position: "absolute",
              top: vertical ? 90 : 64,
              left: vertical ? 64 : 96,
              display: "flex",
              alignItems: "center",
              gap: 14,
              fontSize: 22,
              color: C.muted,
              ...appear(frame, 0, 16, 8),
            }}
          >
            <span style={{ width: 8, height: 8, borderRadius: 8, background: C.accent }} />
            {chapter}
          </div>
        )}
        {children}
        {caption && <Caption text={caption} at={captionAt} />}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

export const Caption: React.FC<{ text: string; at?: number }> = ({ text, at = 10 }) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const vertical = height > width;
  return (
    <div
      style={{
        position: "absolute",
        left: 0,
        right: 0,
        bottom: vertical ? 150 : 54,
        display: "flex",
        justifyContent: "center",
        padding: "0 64px",
        ...appear(frame, at, 16, 10),
      }}
    >
      <div
        style={{
          fontFamily: sans,
          fontSize: vertical ? 34 : 30,
          lineHeight: 1.35,
          color: C.ink,
          background: "rgba(251,248,242,0.92)",
          border: `1px solid ${C.rule}`,
          borderRadius: 14,
          padding: "14px 26px",
          maxWidth: vertical ? 900 : 1500,
          textAlign: "center",
          textWrap: "balance" as any,
          boxShadow: "0 1px 2px rgba(31,27,22,0.06)",
        }}
      >
        {text}
      </div>
    </div>
  );
};

export const Headline: React.FC<{ children: React.ReactNode; size?: number; style?: React.CSSProperties }> = ({
  children,
  size = 84,
  style,
}) => (
  <div
    style={{
      fontFamily: serif,
      fontSize: size,
      lineHeight: 1.05,
      letterSpacing: "-0.01em",
      color: C.ink,
      textWrap: "balance" as any,
      ...style,
    }}
  >
    {children}
  </div>
);

export const Card: React.FC<{ children: React.ReactNode; style?: React.CSSProperties }> = ({ children, style }) => (
  <div
    style={{
      background: C.paper,
      border: `1px solid ${C.rule}`,
      borderRadius: 18,
      boxShadow: "0 1px 2px rgba(31,27,22,0.05), 0 12px 32px -18px rgba(31,27,22,0.18)",
      ...style,
    }}
  >
    {children}
  </div>
);

export const Tag: React.FC<{ children: React.ReactNode; tone?: "accent" | "plain" | "dark"; style?: React.CSSProperties }> = ({
  children,
  tone = "plain",
  style,
}) => (
  <span
    style={{
      fontFamily: mono,
      fontSize: 17,
      padding: "4px 10px",
      borderRadius: 999,
      whiteSpace: "nowrap",
      background: tone === "accent" ? C.accentTint : tone === "dark" ? C.ink : "#EEE7DA",
      color: tone === "accent" ? C.accent : tone === "dark" ? C.paper : C.soft,
      ...style,
    }}
  >
    {children}
  </span>
);

export const Check: React.FC<{ size?: number; progress?: number; color?: string }> = ({
  size = 28,
  progress = 1,
  color = C.accent,
}) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" style={{ flexShrink: 0 }}>
    <circle cx="12" cy="12" r="11" stroke={color} strokeWidth="1.5" opacity={0.35} />
    <path
      d="M7 12.5l3.2 3.2L17 9"
      stroke={color}
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeDasharray="16"
      strokeDashoffset={16 * (1 - progress)}
    />
  </svg>
);

export const Cross: React.FC<{ size?: number; color?: string }> = ({ size = 28, color = C.ink }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" style={{ flexShrink: 0 }}>
    <circle cx="12" cy="12" r="11" stroke={color} strokeWidth="1.5" opacity={0.35} />
    <path d="M8.5 8.5l7 7M15.5 8.5l-7 7" stroke={color} strokeWidth="2" strokeLinecap="round" />
  </svg>
);

export const Mono: React.FC<{ children: React.ReactNode; style?: React.CSSProperties }> = ({ children, style }) => (
  <span style={{ fontFamily: mono, ...style }}>{children}</span>
);
