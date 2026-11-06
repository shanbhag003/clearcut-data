import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { colors, fonts } from "../theme";
import type {
  BarsScene,
  Confidence,
  CountersScene,
  CtaScene,
  HookScene,
  Scene,
  StatScene,
  Verdict,
  VerdictScene,
  WaffleScene,
} from "../types";
import { Content, counterText, formatNumber, Headline, Mono, useEnter } from "../components/common";
import { BarsColumns, Calendar, CountersGrid, StatRing, Stripes } from "./extra";
import { Cards, IllustratedHook, MapView } from "./rich";
import { Ledger, Point, Voices } from "./explained";
import { CustomView } from "./custom";

const Hook: React.FC<{ scene: HookScene }> = ({ scene }) => {
  const k = useEnter(0);
  return (
    <Content justify="center">
      <Mono size={34} color={colors.accent} style={{ opacity: k, letterSpacing: 4 }}>
        {scene.kicker.toUpperCase()}
      </Mono>
      <Headline text={scene.headline} size={118} delay={6} />
    </Content>
  );
};

const Counters: React.FC<{ scene: CountersScene }> = ({ scene }) => {
  const frame = useCurrentFrame();
  return (
    <Content>
      <Headline text={scene.headline} />
      <div style={{ display: "flex", flexDirection: "column", gap: 44, marginTop: 30 }}>
        {scene.items.map((item, i) => {
          const start = 14 + i * 16;
          const p = interpolate(frame, [start, start + 30], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
          const eased = 1 - Math.pow(1 - p, 3);
          return (
            <div key={i} style={{ opacity: Math.min(1, p * 3), borderLeft: `6px solid ${colors.accent}`, paddingLeft: 32 }}>
              <div style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: 130, color: colors.ink, lineHeight: 1 }}>
                {counterText(item, eased)}
              </div>
              <Mono size={34} style={{ marginTop: 8 }}>{item.label}</Mono>
            </div>
          );
        })}
      </div>
    </Content>
  );
};

const Bars: React.FC<{ scene: BarsScene }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const max = Math.max(...scene.bars.map((b) => b.value)) || 1;
  const few = scene.bars.length <= 3; // two or three bars: make them big so the chart fills the scene
  const span = scene.unit.length > 4 ? 56 : 72; // leave room for long units like "INR/kWh" on one line
  return (
    <Content>
      <Headline text={scene.headline} />
      <div style={{ display: "flex", flexDirection: "column", gap: few ? 48 : 26, marginTop: few ? 40 : 10 }}>
        {scene.bars.map((bar, i) => {
          const start = 12 + i * 5;
          const p = interpolate(frame, [start, start + 28], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
          const eased = 1 - Math.pow(1 - p, 3);
          const color = bar.highlight ? colors.accent : "rgba(243, 238, 227, 0.36)";
          return (
            <div key={i} style={{ display: "flex", alignItems: "center", gap: 24, opacity: Math.min(1, p * 4) }}>
              <Mono size={30} color={colors.ink} style={{ width: few ? 230 : 150, opacity: bar.highlight ? 1 : 0.85 }}>
                {bar.label}
              </Mono>
              <div style={{ flex: 1, height: few ? 120 : 70, display: "flex", alignItems: "center" }}>
                <div style={{ width: `${Math.max((bar.value / max) * span, 1.5) * eased}%`, height: "100%", background: color, borderRadius: 8 }} />
                <span
                  style={{
                    marginLeft: 18,
                    fontFamily: fonts.display,
                    fontWeight: 700,
                    fontSize: 46,
                    whiteSpace: "nowrap",
                    color: bar.highlight ? colors.accent : colors.ink,
                  }}
                >
                  {formatNumber(bar.value * eased, scene.decimals ?? 0)}
                  {scene.unit}
                </span>
              </div>
            </div>
          );
        })}
      </div>
      {scene.note ? <Mono size={30}>{scene.note}</Mono> : null}
    </Content>
  );
};

const Waffle: React.FC<{ scene: WaffleScene }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const cols = 10;
  const cells = Array.from({ length: Math.min(scene.total, 200) });
  const fillProgress = interpolate(frame, [15, 15 + 40], [0, scene.filled], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const cell = 64;
  return (
    <Content>
      <Headline text={scene.headline} />
      <div style={{ display: "grid", gridTemplateColumns: `repeat(${cols}, ${cell}px)`, gap: 14, alignSelf: "center" }}>
        {cells.map((_, i) => {
          const appear = interpolate(frame, [4 + i * 0.25, 10 + i * 0.25], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
          const filled = i < Math.round(fillProgress);
          return (
            <div
              key={i}
              style={{
                width: cell,
                height: cell,
                borderRadius: 14,
                background: filled ? colors.accent : colors.faint,
                opacity: appear,
                transform: `scale(${0.6 + 0.4 * appear})`,
              }}
            />
          );
        })}
      </div>
      <div style={{ display: "flex", gap: 40 }}>
        <Legend color={colors.accent} label={scene.filledLabel} />
        <Legend color={colors.faint} label={scene.emptyLabel} />
      </div>
      {scene.note ? <Mono size={30}>{scene.note}</Mono> : null}
    </Content>
  );
};

const Legend: React.FC<{ color: string; label: string }> = ({ color, label }) => (
  <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
    <div style={{ width: 30, height: 30, borderRadius: 6, background: color }} />
    <Mono size={30} color={colors.ink}>{label}</Mono>
  </div>
);

const Stat: React.FC<{ scene: StatScene }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const p = interpolate(frame, [12, 50], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const eased = 1 - Math.pow(1 - p, 4);
  return (
    <Content justify="center">
      <Headline text={scene.headline} size={84} />
      <div
        style={{
          fontFamily: fonts.display,
          fontWeight: 700,
          fontSize: 260,
          lineHeight: 1,
          letterSpacing: -8,
          color: colors.accent,
          opacity: Math.min(1, p * 4),
          whiteSpace: "nowrap",
        }}
      >
        {/* The unit rides small next to the number, so "+36 days" never wraps. */}
        {counterText({ ...scene.stat, suffix: "" }, eased)}
        {scene.stat.suffix ? <span style={{ fontSize: "0.4em", letterSpacing: -1, marginLeft: 12 }}>{scene.stat.suffix.trim()}</span> : null}
      </div>
      <Mono size={38} color={colors.ink}>{scene.stat.label}</Mono>
    </Content>
  );
};

const verdictColor: Record<Verdict, string> = {
  TRUE: colors.accent,
  "MOSTLY TRUE": colors.accent,
  MYTH: colors.false,
  INCONCLUSIVE: colors.unsure,
  "TRADE-OFF": colors.unsure,
  EXPLAINED: colors.accent,
};
const confidenceLevel: Record<Confidence, number> = { LOW: 1, MEDIUM: 2, HIGH: 3 };

const VerdictCard: React.FC<{ scene: VerdictScene }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const stamp = spring({ frame: frame - 6, fps, config: { damping: 9, mass: 0.6 } });
  const rest = useEnter(22);
  const color = verdictColor[scene.verdict];
  const level = confidenceLevel[scene.confidence];
  return (
    <Content justify="center">
      <Mono size={34} style={{ letterSpacing: 4 }}>{scene.kicker ?? "VERDICT"}</Mono>
      <div
        style={{
          alignSelf: "flex-start",
          border: `10px solid ${color}`,
          borderRadius: 24,
          padding: "18px 40px",
          fontFamily: fonts.display,
          fontWeight: 700,
          fontSize: scene.verdict.length > 8 ? 112 : scene.verdict.length > 6 ? 120 : 170,
          letterSpacing: -4,
          color,
          opacity: Math.min(1, stamp * 2),
          transform: `scale(${interpolate(stamp, [0, 1], [1.8, 1])}) rotate(${interpolate(stamp, [0, 1], [-14, -4])}deg)`,
        }}
      >
        {scene.verdict}
      </div>
      <div style={{ opacity: rest, display: "flex", flexDirection: "column", gap: 40 }}>
        <Headline text={scene.headline} size={66} delay={24} />
        {scene.verdict === "TRADE-OFF" || scene.verdict === "EXPLAINED" ? null : <div>
          <Mono size={30}>CONFIDENCE · {scene.confidence}</Mono>
          <div style={{ display: "flex", gap: 12, marginTop: 14 }}>
            {[1, 2, 3].map((n) => (
              <div key={n} style={{ width: 120, height: 18, borderRadius: 9, background: n <= level ? color : colors.faint }} />
            ))}
          </div>
        </div>}
        <Mono size={32} color={colors.ink}>{scene.sample}</Mono>
        <Mono size={30} color={colors.ink}>SOURCE · {scene.source}</Mono>
      </div>
    </Content>
  );
};

const Cta: React.FC<{ scene: CtaScene }> = ({ scene }) => {
  const sub = useEnter(30);
  const follow = useEnter(48);
  return (
    <Content justify="center">
      <Headline text={scene.headline} size={104} />
      <Mono size={36} color={colors.ink} style={{ opacity: sub }}>
        {scene.subline}
      </Mono>
      {scene.follow ? (
        <div style={{ alignSelf: "flex-start", opacity: follow, transform: `translateY(${(1 - follow) * 20}px)`,
          background: colors.accent, color: colors.bg, borderRadius: 14, padding: "14px 24px",
          fontFamily: fonts.mono, fontWeight: 700, fontSize: 32, letterSpacing: 2 }}>
          {scene.follow}
        </div>
      ) : null}
    </Content>
  );
};

export const SceneView: React.FC<{ scene: Scene }> = ({ scene }) => {
  switch (scene.type) {
    case "hook":
      return scene.image ? <IllustratedHook scene={scene} /> : <Hook scene={scene} />;
    case "counters":
      return scene.variant === 1 ? <CountersGrid scene={scene} /> : <Counters scene={scene} />;
    case "bars":
      return scene.variant === 1 && scene.bars.length <= 8 ? <BarsColumns scene={scene} /> : <Bars scene={scene} />;
    case "waffle":
      return <Waffle scene={scene} />;
    case "stat":
      return scene.variant === 1 ? <StatRing scene={scene} /> : <Stat scene={scene} />;
    case "verdict":
      return <VerdictCard scene={scene} />;
    case "cta":
      return <Cta scene={scene} />;
    case "stripes":
      return <Stripes scene={scene} />;
    case "calendar":
      return <Calendar scene={scene} />;
    case "map":
      return <MapView scene={scene} />;
    case "cards":
      return <Cards scene={scene} />;
    case "ledger":
      return <Ledger scene={scene} />;
    case "voices":
      return <Voices scene={scene} />;
    case "point":
      return <Point scene={scene} />;
    case "custom":
      return <CustomView scene={scene} />;
    case "beat":
      return null; // drawn by StoryReel
  }
};
