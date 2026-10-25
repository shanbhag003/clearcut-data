import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { colors, fonts, HEIGHT, SAFE } from "../theme";
import type { Counter } from "../types";

/** 0 → 1 spring that starts `delay` frames into the current sequence. */
export const useEnter = (delay = 0, damping = 18) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return spring({ frame: frame - delay, fps, config: { damping, mass: 0.7 } });
};

export const formatNumber = (value: number, decimals = 0) =>
  value.toLocaleString("en-US", { minimumFractionDigits: decimals, maximumFractionDigits: decimals });

export const counterText = (c: Counter, progress = 1) =>
  `${c.prefix ?? ""}${formatNumber(c.value * progress, c.decimals ?? 0)}${c.suffix ?? ""}`;

export const Background: React.FC = () => {
  const frame = useCurrentFrame();
  const drift = (frame * 0.4) % 60;
  return (
    <AbsoluteFill style={{ backgroundColor: colors.bg }}>
      <AbsoluteFill
        style={{
          backgroundImage: `linear-gradient(${colors.grid} 2px, transparent 2px), linear-gradient(90deg, ${colors.grid} 2px, transparent 2px)`,
          backgroundSize: "60px 60px",
          backgroundPosition: `0 ${drift}px`,
        }}
      />
      <AbsoluteFill
        style={{ background: "radial-gradient(ellipse at 50% 40%, transparent 30%, rgba(0,0,0,0.65) 100%)" }}
      />
    </AbsoluteFill>
  );
};

export const Header: React.FC<{ brand: string; label: string; progress: number }> = ({
  brand,
  label,
  progress,
}) => (
  <div style={{ position: "absolute", top: 200, left: SAFE.side, right: SAFE.side }}>
    <div
      style={{
        display: "flex",
        justifyContent: "space-between",
        alignItems: "center",
        fontFamily: fonts.mono,
        fontSize: 30,
        color: colors.muted,
        letterSpacing: 2,
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
        <div style={{ width: 22, height: 22, background: colors.accent, borderRadius: 4 }} />
        <span style={{ color: colors.ink }}>{brand}</span>
      </div>
      <span>{label}</span>
    </div>
    <div style={{ marginTop: 20, height: 6, background: colors.faint, borderRadius: 3 }}>
      <div style={{ width: `${progress * 100}%`, height: "100%", background: colors.accent, borderRadius: 3 }} />
    </div>
  </div>
);

/** Headline with an optional *accent* phrase; words rise in one after another. */
// Space Grotesk averages ~0.55em per character; content is 912px wide.
const CONTENT_WIDTH = 912;
const fitSize = (text: string, size: number, maxLines: number) => {
  const chars = text.replace(/\*/g, "").length;
  const fits = (CONTENT_WIDTH / (0.55 * size)) * maxLines;
  return chars > fits ? Math.floor((CONTENT_WIDTH * maxLines) / (0.55 * chars)) : size;
};

/** Headline with an optional *accent* phrase; words rise in one after another.
 * Long text shrinks to stay within `maxLines`; `still` skips the animation (covers). */
export const Headline: React.FC<{
  text: string;
  size?: number;
  delay?: number;
  align?: "left" | "center";
  maxLines?: number;
  still?: boolean;
}> = ({ text, size: requested = 92, delay = 0, align = "left", maxLines = 4, still = false }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const size = fitSize(text, requested, maxLines);
  const parts = text.split("*");
  let wordIndex = 0;
  return (
    <div
      style={{
        fontFamily: fonts.display,
        fontWeight: 700,
        fontSize: size,
        lineHeight: 1.05,
        letterSpacing: -2,
        color: colors.ink,
        textAlign: align,
      }}
    >
      {parts.map((part, i) =>
        part
          .split(" ")
          .filter(Boolean)
          .map((word) => {
            const p = still ? 1 : spring({ frame: frame - delay - wordIndex++ * 3, fps, config: { damping: 16 } });
            if (still) wordIndex++;
            return (
              <span
                key={`${i}-${wordIndex}`}
                style={{
                  display: "inline-block",
                  marginRight: size * 0.26,
                  color: i % 2 === 1 ? colors.accent : colors.ink,
                  opacity: p,
                  transform: `translateY(${interpolate(p, [0, 1], [40, 0])}px)`,
                }}
              >
                {word}
              </span>
            );
          }),
      )}
    </div>
  );
};

export const Mono: React.FC<{ children: React.ReactNode; size?: number; color?: string; style?: React.CSSProperties }> = ({
  children,
  size = 30,
  color = colors.muted,
  style,
}) => <div style={{ fontFamily: fonts.mono, fontSize: size, color, letterSpacing: 1, ...style }}>{children}</div>;

export const Content: React.FC<{ children: React.ReactNode; justify?: React.CSSProperties["justifyContent"] }> = ({
  children,
  justify = "center",
}) => (
  <div
    style={{
      position: "absolute",
      top: SAFE.top + 60,
      bottom: HEIGHT - SAFE.bottom,
      left: SAFE.side,
      right: SAFE.side,
      display: "flex",
      flexDirection: "column",
      justifyContent: justify,
      gap: 56,
    }}
  >
    {children}
  </div>
);
