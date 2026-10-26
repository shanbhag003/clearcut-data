// Signature visuals (one per recipe) and alternative layouts for the common scenes.
import React from "react";
import { interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { Content, counterText, formatNumber, Headline, Mono } from "../components/common";
import { colors, fonts } from "../theme";
import type { BarsScene, CalendarScene, CountersScene, StatScene, StripesScene } from "../types";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const ease = (p: number) => 1 - Math.pow(1 - p, 3);

/** Climate: every week of every year, brighter = more qualifying days. Rows reveal top to bottom. */
export const Stripes: React.FC<{ scene: StripesScene }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  // A slow camera push-in on the squares only, so the year labels never get cropped.
  const drift = interpolate(frame, [0, durationInFrames], [1, 1.05]);
  const rows = scene.rows;
  const width = 912;
  const labelW = 100;
  const weeks = Math.max(...rows.map((r) => r.cells.length));
  const gridW = width - labelW;
  const cellW = gridW / weeks;
  const cellH = Math.min(22, 640 / rows.length);
  const gridH = rows.length * cellH;
  const shown = interpolate(frame, [8, 8 + 50], [0, rows.length], clamp);
  const labelRows = rows.map((r, i) => i).filter((i) => i % 10 === 0 || i === rows.length - 1);
  return (
    <Content>
      <Headline text={scene.headline} size={84} />
      <svg width={width} height={gridH + 36} style={{ marginTop: 12 }}>
        <g transform="translate(0 18)">
        <defs>
          <clipPath id="stripes-clip"><rect x={labelW} y={0} width={gridW} height={gridH} /></clipPath>
        </defs>
        {labelRows.map((r) => (
          <text key={r} x={labelW - 16} y={r * cellH + cellH / 2} textAnchor="end" dominantBaseline="middle"
            fill={colors.ink} fontFamily={fonts.mono} fontWeight={700} fontSize={28} opacity={Math.min(1, Math.max(0, shown - r))}>
            {rows[r].label}
          </text>
        ))}
        <g clipPath="url(#stripes-clip)">
          <g transform={`translate(${labelW + gridW / 2} ${gridH / 2}) scale(${drift}) translate(${-labelW - gridW / 2} ${-gridH / 2})`}>
            {rows.map((row, r) => {
              const visible = Math.min(1, Math.max(0, shown - r));
              return (
                <g key={r} opacity={visible}>
                  {row.cells.map((v, c) => (
                    <rect key={c} x={labelW + c * cellW} y={r * cellH} width={cellW - 1} height={cellH - 1}
                      fill={v > 0 ? colors.accent : colors.faint} opacity={v > 0 ? 0.4 + 0.6 * v : 0.7} />
                  ))}
                </g>
              );
            })}
          </g>
        </g>
        </g>
      </svg>
      <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
        <div style={{ width: 120, height: 18, borderRadius: 4, background: `linear-gradient(90deg, ${colors.faint}, ${colors.accent})` }} />
        <Mono size={28} color={colors.ink}>{scene.legend}</Mono>
      </div>
      {scene.note ? <Mono size={30} color={colors.ink}>{scene.note}</Mono> : null}
    </Content>
  );
};

/** Weekday claims: recent years as Mon–Sun × week grids; the claimed days are outlined. */
export const Calendar: React.FC<{ scene: CalendarScene }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const days = ["M", "T", "W", "T", "F", "S", "S"];
  const labelW = 44;
  return (
    <Content>
      <Headline text={scene.headline} size={84} />
      <div style={{ display: "flex", flexDirection: "column", gap: 30 }}>
        {scene.years.map((year, y) => {
          const weeks = year.days[0]?.length ?? 52;
          const cell = (912 - labelW) / weeks;
          const p = ease(interpolate(frame, [8 + y * 14, 8 + y * 14 + 30], [0, 1], clamp));
          return (
            <div key={y} style={{ opacity: Math.min(1, p * 2) }}>
              <Mono size={26} color={colors.ink} style={{ marginBottom: 8 }}>{year.label}</Mono>
              <svg width={912} height={7 * cell}>
                {year.days.map((row, d) => (
                  <g key={d}>
                    <text x={0} y={d * cell + cell * 0.8} fill={scene.highlightRows.includes(d) ? colors.accent : colors.muted}
                      fontFamily={fonts.mono} fontSize={Math.min(22, cell)}>{days[d]}</text>
                    {row.map((v, w) => (
                      <rect key={w} x={labelW + w * cell} y={d * cell} width={cell - 1.5} height={cell - 1.5} rx={2}
                        fill={v ? colors.accent : colors.faint}
                        opacity={w / weeks <= p ? (scene.highlightRows.includes(d) || !v ? 1 : 0.55) : 0} />
                    ))}
                  </g>
                ))}
              </svg>
            </div>
          );
        })}
      </div>
      <div style={{ display: "flex", gap: 36 }}>
        {[[colors.accent, scene.filledLabel], [colors.faint, scene.emptyLabel]].map(([c, l]) => (
          <div key={l} style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <div style={{ width: 26, height: 26, borderRadius: 5, background: c }} />
            <Mono size={28} color={colors.ink}>{l}</Mono>
          </div>
        ))}
      </div>
      {scene.note ? <Mono size={26}>{scene.note}</Mono> : null}
    </Content>
  );
};

/** Counters, variant 1: a grid of big numbers instead of a stacked list. */
export const CountersGrid: React.FC<{ scene: CountersScene }> = ({ scene }) => {
  const frame = useCurrentFrame();
  return (
    <Content>
      <Headline text={scene.headline} />
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 28, marginTop: 20 }}>
        {scene.items.map((item, i) => {
          const p = interpolate(frame, [14 + i * 12, 44 + i * 12], [0, 1], clamp);
          return (
            <div key={i} style={{ background: colors.panel, borderRadius: 24, padding: "30px 28px", opacity: Math.min(1, p * 3),
              gridColumn: scene.items.length % 2 === 1 && i === 0 ? "span 2" : undefined }}>
              <div style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: i === 0 ? 120 : 84, color: i === 0 ? colors.accent : colors.ink, lineHeight: 1 }}>
                {counterText(item, ease(p))}
              </div>
              <Mono size={28} style={{ marginTop: 10 }}>{item.label}</Mono>
            </div>
          );
        })}
      </div>
    </Content>
  );
};

/** Bars, variant 1: vertical columns rising from a baseline. */
export const BarsColumns: React.FC<{ scene: BarsScene }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const max = Math.max(...scene.bars.map((b) => b.value)) || 1;
  const height = 620;
  return (
    <Content>
      <Headline text={scene.headline} />
      <div style={{ display: "flex", alignItems: "flex-end", gap: 18, height: height + 130 }}>
        {scene.bars.map((bar, i) => {
          const p = ease(interpolate(frame, [12 + i * 5, 40 + i * 5], [0, 1], clamp));
          return (
            <div key={i} style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 12 }}>
              <span style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: scene.bars.length > 5 ? 34 : 44,
                color: bar.highlight ? colors.accent : colors.ink, opacity: p }}>
                {formatNumber(bar.value * p, scene.decimals ?? 0)}{scene.unit}
              </span>
              <div style={{ width: "100%", height: (bar.value / max) * height * p, borderRadius: "10px 10px 0 0",
                background: bar.highlight ? colors.accent : "rgba(243, 238, 227, 0.36)" }} />
              <Mono size={scene.bars.length > 5 ? 26 : 30} color={bar.highlight ? colors.ink : colors.muted}>{bar.label}</Mono>
            </div>
          );
        })}
      </div>
      {scene.note ? <Mono size={30}>{scene.note}</Mono> : null}
    </Content>
  );
};

/** Stat, variant 1: centred number inside a ring that fills as it counts. */
export const StatRing: React.FC<{ scene: StatScene }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const p = ease(interpolate(frame, [10, 50], [0, 1], clamp));
  const r = 330;
  const circ = 2 * Math.PI * r;
  // Fit the number inside the ring: ~0.58em per character, 540px of usable width.
  const text = counterText(scene.stat, 1);
  const size = Math.min(190, Math.floor(540 / (0.58 * Math.max(1, text.length))));
  return (
    <Content justify="center">
      <Headline text={scene.headline} size={80} align="center" />
      <div style={{ position: "relative", width: 760, height: 760, alignSelf: "center" }}>
        <svg width={760} height={760} style={{ position: "absolute", inset: 0 }}>
          <circle cx={380} cy={380} r={r} fill="none" stroke={colors.faint} strokeWidth={22} />
          <circle cx={380} cy={380} r={r} fill="none" stroke={colors.accent} strokeWidth={22} strokeLinecap="round"
            strokeDasharray={`${circ * p} ${circ}`} transform="rotate(-90 380 380)" />
        </svg>
        <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 16 }}>
          <div style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: size, letterSpacing: -4, color: colors.accent, lineHeight: 1 }}>
            {counterText(scene.stat, p)}
          </div>
          <Mono size={30} color={colors.ink} style={{ textAlign: "center", maxWidth: 520 }}>{scene.stat.label}</Mono>
        </div>
      </div>
    </Content>
  );
};
