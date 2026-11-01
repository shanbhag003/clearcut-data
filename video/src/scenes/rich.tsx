// Richer scenes: the animated map, flip-in cards, icons and the illustrated opening.
import React from "react";
import { Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Content, counterText, Headline, Mono } from "../components/common";
import { colors, fonts } from "../theme";
import type { CardsScene, HookScene, MapScene } from "../types";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const ease = (p: number) => 1 - Math.pow(1 - p, 3);

export const Icon: React.FC<{ name: string; size?: number; color?: string }> = ({ name, size = 64, color = colors.accent }) => {
  const s = { width: size, height: size };
  switch (name) {
    case "sun":
      return (
        <svg viewBox="0 0 64 64" style={s}>
          <circle cx="32" cy="32" r="12" fill={color} />
          {Array.from({ length: 8 }).map((_, i) => (
            <rect key={i} x="30" y="4" width="4" height="11" rx="2" fill={color} transform={`rotate(${i * 45} 32 32)`} />
          ))}
        </svg>
      );
    case "thermometer":
      return (
        <svg viewBox="0 0 64 64" style={s}>
          <rect x="26" y="6" width="12" height="38" rx="6" fill="none" stroke={color} strokeWidth="4" />
          <circle cx="32" cy="48" r="10" fill={color} />
          <rect x="29.5" y="20" width="5" height="26" rx="2.5" fill={color} />
        </svg>
      );
    case "rain":
      return (
        <svg viewBox="0 0 64 64" style={s}>
          <path d="M18 34a12 12 0 0 1 2-23 15 15 0 0 1 28 5 9 9 0 0 1-2 18z" fill={color} />
          {[20, 32, 44].map((x) => (
            <rect key={x} x={x} y="40" width="4" height="14" rx="2" fill={color} transform={`rotate(15 ${x} 47)`} />
          ))}
        </svg>
      );
    case "snow":
      return (
        <svg viewBox="0 0 64 64" style={s}>
          {[0, 60, 120].map((r) => (
            <rect key={r} x="30" y="6" width="4" height="52" rx="2" fill={color} transform={`rotate(${r} 32 32)`} />
          ))}
        </svg>
      );
    case "person":
      return (
        <svg viewBox="0 0 64 64" style={s}>
          <circle cx="32" cy="22" r="11" fill={color} />
          <path d="M12 58a20 20 0 0 1 40 0z" fill={color} />
        </svg>
      );
    case "building":
      return (
        <svg viewBox="0 0 64 64" style={s}>
          <rect x="14" y="8" width="36" height="50" rx="3" fill="none" stroke={color} strokeWidth="4" />
          {[18, 30, 42].map((y) => [22, 36].map((x) => <rect key={`${x}${y}`} x={x} y={y} width="6" height="6" fill={color} />))}
        </svg>
      );
    case "money":
      return (
        <svg viewBox="0 0 64 64" style={s}>
          <rect x="6" y="18" width="52" height="30" rx="5" fill="none" stroke={color} strokeWidth="4" />
          <circle cx="32" cy="33" r="8" fill={color} />
        </svg>
      );
    case "globe":
      return (
        <svg viewBox="0 0 64 64" style={s} fill="none" stroke={color} strokeWidth="4">
          <circle cx="32" cy="32" r="24" />
          <ellipse cx="32" cy="32" rx="10" ry="24" />
          <path d="M8 32h48M12 20h40M12 44h40" />
        </svg>
      );
    case "robot":
      return (
        <svg viewBox="0 0 64 64" style={s}>
          <rect x="12" y="18" width="40" height="32" rx="8" fill="none" stroke={color} strokeWidth="4" />
          <circle cx="24" cy="34" r="4" fill={color} /><circle cx="40" cy="34" r="4" fill={color} />
          <rect x="30" y="6" width="4" height="12" fill={color} /><circle cx="32" cy="6" r="4" fill={color} />
        </svg>
      );
    case "search":
      return (
        <svg viewBox="0 0 64 64" style={s} fill="none" stroke={color} strokeWidth="5" strokeLinecap="round">
          <circle cx="27" cy="27" r="16" /><path d="M39 39l16 16" />
        </svg>
      );
    case "link":
      return (
        <svg viewBox="0 0 64 64" style={s} fill="none" stroke={color} strokeWidth="5" strokeLinecap="round">
          <path d="M28 36a10 10 0 0 0 14 0l9-9a10 10 0 0 0-14-14l-4 4" />
          <path d="M36 28a10 10 0 0 0-14 0l-9 9a10 10 0 0 0 14 14l4-4" />
        </svg>
      );
    case "spark":
      return (
        <svg viewBox="0 0 64 64" style={s}>
          <path d="M32 4l6 20 20 8-20 8-6 20-6-20-20-8 20-8z" fill={color} />
        </svg>
      );
    default:
      return <svg viewBox="0 0 64 64" style={s}><circle cx="32" cy="32" r="20" fill={color} /></svg>;
  }
};

/** Hook with an illustration: slow push-in on the art, headline over a dark fade. */
export const IllustratedHook: React.FC<{ scene: HookScene }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const zoom = interpolate(frame, [0, durationInFrames], [1.04, 1.14]);
  const fade = interpolate(frame, [0, 12], [0, 1], clamp);
  return (
    <>
      {/* The art fades out to transparent (a mask), so the background grid shows through: no box edge. */}
      <div style={{ position: "absolute", top: 0, left: 0, width: 1080, height: 1300, overflow: "hidden", opacity: fade,
        WebkitMaskImage: "linear-gradient(180deg, transparent 0%, black 14%, black 48%, transparent 80%)", maskImage: "linear-gradient(180deg, transparent 0%, black 14%, black 48%, transparent 80%)" }}>
        <Img src={staticFile(scene.image!)} style={{ width: 1080, height: 1080, objectFit: "cover", transform: `scale(${zoom}) translateY(110px)` }} />
        <div style={{ position: "absolute", inset: 0, background: "linear-gradient(180deg, rgba(14,15,11,0) 40%, rgba(14,15,11,0.55) 75%)" }} />
      </div>
      <div style={{ position: "absolute", left: 84, right: 84, top: 1000, display: "flex", flexDirection: "column", gap: 24 }}>
        <Mono size={34} color={colors.accent} style={{ letterSpacing: 4, opacity: fade }}>{scene.kicker.toUpperCase()}</Mono>
        <Headline text={scene.headline} size={100} delay={8} maxLines={3} />
      </div>
      <Mono size={26} color={colors.ink} style={{ position: "absolute", right: 84, top: 230, opacity: fade,
        background: "rgba(14,15,11,0.8)", padding: "6px 12px", borderRadius: 8, letterSpacing: 2 }}>ILLUSTRATION</Mono>
    </>
  );
};

/** The country draws itself, the camera flies to the city, a heat/rain glow pulses there. */
// Fixed height that never shrinks: with a two-line headline a flexible box got squeezed and its hidden
// overflow cropped tall countries (India's southern tip). The map is scaled to fit inside it.
const MAP_BOX_H = 760;

export const MapView: React.FC<{ scene: MapScene }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const m = scene.map;
  const draw = ease(interpolate(frame, [4, 34], [0, 1], clamp));
  const fill = interpolate(frame, [24, 40], [0, 1], clamp);
  // Exponential-feeling zoom: fast out of the country view, gentle as it settles on the city.
  const fly = ease(interpolate(frame, [34, 88], [0, 1], clamp));
  // Zoom so the true-scale 25 km square ends up ~110px on screen (2.4x-18x; the coastline near the
  // city is drawn from 1:10m data, so it stays detailed this close in).
  const display = Math.min(912 / m.width, MAP_BOX_H / m.height);
  const square = 25 * (m.kmPx ?? 0.3);
  // Without a grid square (non-weather claims) a moderate zoom is enough to show the place.
  const target = m.kmPx ? Math.min(26, Math.max(2.4, 150 / (square * display))) : 4;
  const zoom = Math.pow(target, fly);
  const boxIn = interpolate(frame, [76, 92], [0, 1], clamp);
  const [cx, cy] = m.city;
  // Keep the camera locked on the city as it zooms: its on-screen offset from the centre shrinks
  // smoothly to zero (with an exponential zoom, a plain linear pan would fling it to the edge).
  const viewX = cx - (cx - m.width / 2) * (1 - fly) / zoom;
  const viewY = cy - (cy - m.height / 2) * (1 - fly) / zoom;
  const pin = spring({ frame: frame - 40, fps, config: { damping: 10 } });
  const pulse = (frame % 30) / 30;
  const label = interpolate(frame, [64, 78], [0, 1], clamp);
  // Detail fades in as the camera arrives, so the close-up isn't a blank box with a dot.
  const detail = interpolate(fly, [0.5, 0.9], [0, 1], clamp);
  const px = (n: number) => n / (display * zoom); // screen pixels -> map units at the current zoom
  const scaleBar = m.scaleKm && m.unitsPerKm ? m.scaleKm * m.unitsPerKm * display * zoom : 0;
  return (
    <Content>
      <Headline text={scene.headline} size={84} />
      <div style={{ position: "relative", width: 912, height: MAP_BOX_H, flexShrink: 0, overflow: "hidden", borderRadius: 24, background: colors.panel }}>
        <svg width={912} height={MAP_BOX_H} viewBox={`0 0 ${m.width} ${m.height}`} preserveAspectRatio="xMidYMid meet">
          <defs>
            <radialGradient id="glow">
              <stop offset="0%" stopColor="var(--accent)" stopOpacity="0.85" />
              <stop offset="100%" stopColor="var(--accent)" stopOpacity="0" />
            </radialGradient>
          </defs>
          <g transform={`translate(${m.width / 2} ${m.height / 2}) scale(${zoom}) translate(${-viewX} ${-viewY})`}>
            {m.neighbours.map((d, i) => (
              <path key={i} d={d} fill="rgba(243,238,227,0.07)" opacity={fill} stroke={colors.muted} strokeOpacity={0.35} strokeWidth={1} vectorEffect="non-scaling-stroke" />
            ))}
            <path d={m.country} fill="rgba(243,238,227,0.2)" fillOpacity={fill} stroke={colors.ink} strokeWidth={2.4}
              vectorEffect="non-scaling-stroke" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - draw} />
            {(m.lakes ?? []).map((d, i) => (
              <path key={`l${i}`} d={d} fill="#5DB8FF" fillOpacity={0.28 * detail} stroke="#5DB8FF" strokeOpacity={0.5 * detail}
                strokeWidth={1} vectorEffect="non-scaling-stroke" />
            ))}
            {(m.rivers ?? []).map((d, i) => (
              <path key={`r${i}`} d={d} fill="none" stroke="#5DB8FF" strokeOpacity={0.7 * detail} strokeWidth={2.5}
                strokeLinecap="round" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
            ))}
            {(m.countryLabels ?? []).map((c, i) => (
              <text key={`c${i}`} x={c.x} y={c.y} textAnchor="middle" fontFamily={fonts.mono} fontWeight={700} fontSize={px(30)}
                letterSpacing={px(8)} fill={colors.ink} opacity={0.42 * detail}>{c.name}</text>
            ))}
            {(m.places ?? []).map((p, i) => (
              <g key={`p${i}`} opacity={detail}>
                <circle cx={p.x} cy={p.y} r={px(6)} fill={colors.ink} />
                <text x={p.x + px(12)} y={p.y + px(9)} fontFamily={fonts.mono} fontSize={px(24)} fill={colors.ink}
                  stroke={colors.panel} strokeWidth={px(5)} paintOrder="stroke">{p.name}</text>
              </g>
            ))}
            <circle cx={cx} cy={cy} r={(40 + 30 * pulse) / zoom} fill="url(#glow)" opacity={pin * (1 - pulse * 0.6) * (1 - 0.8 * boxIn)} />
            <circle cx={cx} cy={cy} r={(10 + 40 * pulse) / zoom} fill="none" stroke="var(--accent)" strokeWidth={3 / zoom} opacity={pin * (1 - pulse) * (1 - boxIn)} />
            {m.kmPx ? <rect x={cx - (square * (0.6 + 0.4 * boxIn)) / 2} y={cy - (square * (0.6 + 0.4 * boxIn)) / 2}
              width={square * (0.6 + 0.4 * boxIn)} height={square * (0.6 + 0.4 * boxIn)} fill="var(--accent)" fillOpacity={0.2 * boxIn}
              stroke="var(--accent)" strokeOpacity={boxIn} strokeWidth={4} vectorEffect="non-scaling-stroke" /> : null}
            <circle cx={cx} cy={cy} r={(14 - 9 * boxIn) / zoom * pin} fill="var(--accent)" stroke={colors.bg} strokeWidth={3 / zoom} />
          </g>
        </svg>
        {scaleBar > 20 && scaleBar < 700 ? (
          <div style={{ position: "absolute", right: 32, bottom: 32, opacity: detail, display: "flex", flexDirection: "column", alignItems: "flex-end", gap: 8 }}>
            <Mono size={24} color={colors.ink}>{m.scaleKm} KM</Mono>
            <div style={{ width: scaleBar, height: 8, borderLeft: `3px solid ${colors.ink}`, borderRight: `3px solid ${colors.ink}`,
              borderBottom: `3px solid ${colors.ink}` }} />
          </div>
        ) : null}
        <div style={{ position: "absolute", right: 32, top: 28, opacity: interpolate(frame, [20, 32, 46, 56], [0, 1, 1, 0], clamp) }}>
          <Mono size={34} color={colors.ink} style={{ letterSpacing: 6 }}>{m.countryName.toUpperCase()}</Mono>
        </div>
        <div style={{ position: "absolute", left: 28, bottom: 28, opacity: label, transform: `translateY(${(1 - label) * 20}px)`,
          background: "rgba(14,15,11,0.85)", border: `2px solid var(--accent)`, borderRadius: 16, padding: "16px 22px" }}>
          <div style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: 44, color: colors.ink }}>{scene.cityLabel}</div>
          <Mono size={28} color={colors.ink}>{scene.coordLabel}</Mono>
        </div>
      </div>
      {scene.note ? <Mono size={30} color={colors.ink}>{scene.note}</Mono> : null}
    </Content>
  );
};

/** Cards that flip in one after another, like match or weather cards. */
export const Cards: React.FC<{ scene: CardsScene }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const compact = scene.cards.length > 4; // three rows must fit above the subtitles
  return (
    <Content>
      <Headline text={scene.headline} size={compact ? 72 : 84} />
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: compact ? 18 : 24, perspective: 1600 }}>
        {scene.cards.map((card, i) => {
          const flip = spring({ frame: frame - 12 - i * 9, fps, config: { damping: 14, mass: 0.8 } });
          const count = ease(interpolate(frame, [16 + i * 9, 46 + i * 9], [0, 1], clamp));
          return (
            <div key={i} style={{
              transform: `rotateY(${(1 - flip) * 90}deg)`, opacity: flip > 0.05 ? 1 : 0,
              background: colors.panel, borderRadius: 24, padding: compact ? "18px 22px 20px" : "26px 26px 30px",
              border: card.highlight ? `3px solid var(--accent)` : `2px solid ${colors.faint}`,
              display: "flex", flexDirection: "column", gap: compact ? 8 : 14,
            }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <Mono size={34} color={colors.ink}>{card.title}</Mono>
                <Icon name={card.icon} size={compact ? 40 : 56} color={card.highlight ? "var(--accent)" : colors.muted} />
              </div>
              <div style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: compact ? 80 : 104, lineHeight: 1, color: card.highlight ? "var(--accent)" : colors.ink }}>
                {counterText({ value: card.value, decimals: card.decimals ?? 0, label: "" }, count)}
              </div>
              <Mono size={compact ? 26 : 30} color={colors.ink}>{card.unit}</Mono>
            </div>
          );
        })}
      </div>
      {scene.note ? <Mono size={30} color={colors.ink}>{scene.note}</Mono> : null}
    </Content>
  );
};
