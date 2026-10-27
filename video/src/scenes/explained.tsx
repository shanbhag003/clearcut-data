// Scenes for EXPLAINED trade-offs: a balance of what's lost vs gained, and quotes from both sides.
import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { Content, counterText, Headline, Mono } from "../components/common";
import { colors, fonts } from "../theme";
import type { Counter, LedgerScene, PointScene, VoicesScene } from "../types";
import { Icon } from "./rich";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const ease = (p: number) => 1 - Math.pow(1 - p, 3);

const Column: React.FC<{ title: string; items: Counter[]; color: string; delay: number }> = ({ title, items, color, delay }) => {
  const frame = useCurrentFrame();
  return (
    <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 30 }}>
      <Mono size={34} color={color} style={{ letterSpacing: 4 }}>{title}</Mono>
      {items.map((item, i) => {
        const start = delay + i * 14;
        const p = ease(interpolate(frame, [start, start + 28], [0, 1], clamp));
        return (
          <div key={i} style={{ opacity: Math.min(1, p * 3), borderTop: `4px solid ${color}`, paddingTop: 14 }}>
            <div style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: 76, lineHeight: 1, color: colors.ink }}>
              {counterText(item, p)}
            </div>
            <Mono size={26} color={colors.ink} style={{ marginTop: 8 }}>{item.label}</Mono>
          </div>
        );
      })}
    </div>
  );
};

/** A balance beam that swings as each side loads, then settles level: neither side simply wins. */
export const Ledger: React.FC<{ scene: LedgerScene }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const gainedAt = 14 + scene.lost.length * 14;
  const tipLost = spring({ frame: frame - 14, fps, config: { damping: 10, mass: 0.8 } });
  const tipBack = spring({ frame: frame - gainedAt, fps, config: { damping: 10, mass: 0.8 } });
  const angle = 9 * tipLost - 9 * tipBack; // left pan drops, then the right side balances it
  const w = 912;
  const pivot = w / 2;
  const arm = 360;
  const pan = (side: -1 | 1, color: string) => {
    const rad = (angle * Math.PI) / 180;
    const x = pivot + side * arm * Math.cos(rad);
    const y = 60 + side * arm * Math.sin(rad) * -1;
    return (
      <g>
        <line x1={x} y1={y} x2={x - 56} y2={y + 70} stroke={colors.faint} strokeWidth={3} />
        <line x1={x} y1={y} x2={x + 56} y2={y + 70} stroke={colors.faint} strokeWidth={3} />
        <path d={`M ${x - 76} ${y + 70} Q ${x} ${y + 112} ${x + 76} ${y + 70} Z`} fill={color} opacity={0.9} />
      </g>
    );
  };
  const rad = (angle * Math.PI) / 180;
  return (
    <Content>
      <Headline text={scene.headline} size={84} />
      <svg width={w} height={240} style={{ marginTop: 6, overflow: "visible" }}>
        <path d={`M ${pivot - 34} 230 L ${pivot} 60 L ${pivot + 34} 230 Z`} fill={colors.panel} stroke={colors.faint} strokeWidth={3} />
        <line x1={pivot - arm * Math.cos(rad)} y1={60 + arm * Math.sin(rad)} x2={pivot + arm * Math.cos(rad)} y2={60 - arm * Math.sin(rad)}
          stroke={colors.ink} strokeWidth={8} strokeLinecap="round" />
        {pan(-1, colors.false)}
        {pan(1, colors.accent)}
        <circle cx={pivot} cy={60} r={12} fill={colors.ink} />
      </svg>
      <div style={{ display: "flex", gap: 48, marginTop: 10 }}>
        <Column title={scene.lostLabel} items={scene.lost} color={colors.false} delay={14} />
        <Column title={scene.gainedLabel} items={scene.gained} color={colors.accent} delay={gainedAt} />
      </div>
    </Content>
  );
};

/** Quotes from both sides, word for word, sliding in from opposite edges. */
export const Voices: React.FC<{ scene: VoicesScene }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const size = scene.voices.length > 2 ? 34 : 40;
  return (
    <Content>
      <Headline text={scene.headline} size={84} />
      <div style={{ display: "flex", flexDirection: "column", gap: 28, marginTop: 10 }}>
        {scene.voices.map((v, i) => {
          const s = spring({ frame: frame - 10 - i * 22, fps, config: { damping: 16, mass: 0.8 } });
          const color = v.side === "against" ? colors.false : colors.accent;
          const from = v.side === "against" ? 1 : -1;
          return (
            <div key={i} style={{
              opacity: Math.min(1, s * 2), transform: `translateX(${(1 - s) * 160 * from}px)`,
              background: colors.panel, borderRadius: 22, padding: "24px 30px 26px",
              borderLeft: `8px solid ${color}`, display: "flex", flexDirection: "column", gap: 14,
            }}>
              <Mono size={30} color={color} style={{ letterSpacing: 3 }}>{v.who} SAYS</Mono>
              <div style={{ fontFamily: fonts.display, fontWeight: 500, fontSize: size, lineHeight: 1.22, color: colors.ink }}>
                “{v.says}”
              </div>
              <Mono size={24} color={colors.muted}>{v.source}</Mono>
            </div>
          );
        })}
      </div>
    </Content>
  );
};

/** EXPLAINED: one point. The icon pops in, the sentence reveals word by word. */
export const Point: React.FC<{ scene: PointScene }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame: frame - 4, fps, config: { damping: 10, mass: 0.7 } });
  const words = scene.body.split(" ");
  const shown = interpolate(frame, [14, 14 + words.length * 2.2], [0, words.length], clamp);
  return (
    <Content justify="center">
      <div style={{ display: "flex", alignItems: "center", gap: 28 }}>
        <div style={{ transform: `scale(${pop}) rotate(${(1 - pop) * -30}deg)`, background: colors.panel, borderRadius: 28,
          padding: 22, border: `3px solid var(--accent)` }}>
          <Icon name={scene.icon} size={96} />
        </div>
        <Mono size={34} color={colors.accent} style={{ letterSpacing: 4 }}>{scene.kicker}</Mono>
      </div>
      <Headline text={scene.headline} size={96} delay={6} />
      <div style={{ fontFamily: fonts.display, fontWeight: 500, fontSize: 54, lineHeight: 1.25, color: colors.ink }}>
        {words.map((w, i) => (
          <span key={i} style={{ opacity: ease(Math.max(0, Math.min(1, shown - i))) }}>{w} </span>
        ))}
      </div>
      {scene.source ? <Mono size={26} color={colors.muted}>CHECKED ON {scene.source}</Mono> : null}
    </Content>
  );
};
