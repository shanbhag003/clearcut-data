// A real 3D Earth for story mode: orthographic globe with lighting, atmosphere and stars. The camera flies
// from place to place; heat and cold spread across the surface; spikes rise off it; pins call out places
// with leader lines. Each beat's `world` says where things should be and everything glides there, so the
// reel is one continuous shot. Works for any topic about the Earth.
//
// beat.world: lon, lat, zoom (camera); heat 0-1, warm 0-1 (bubble's position, western Pacific to South
// America), cool 0-1 (cold tongue), winds 0-1, spikes (how many stand), pins (ids), highlight (country name).
import { geoCircle, geoGraticule10, geoOrthographic, geoPath } from "d3-geo";
import React, { useMemo } from "react";
import { interpolate, random } from "remotion";
import { colors, fonts } from "../theme";
import type { WorldProps } from "./index";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const inOut = (p: number) => (p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2);
const CX = 540;
const CY = 900;
const R = 410;

type Cam = { lon: number; lat: number; zoom: number; heat: number; warm: number; cool: number; winds: number; spikes: number };
const DEFAULT: Cam = { lon: 180, lat: 8, zoom: 1, heat: 0.3, warm: 0, cool: 0, winds: 1, spikes: 0 };
const stateOf = (w?: Record<string, any>): Cam => ({ ...DEFAULT, ...(w ?? {}) });
const shortest = (a: number, b: number) => ((b - a + 540) % 360) - 180;

const Stars: React.FC<{ drift: number }> = ({ drift }) => (
  <g>
    {Array.from({ length: 150 }).map((_, i) => {
      const x = (random(`sx${i}`) * 1400 + drift * (0.4 + random(`sd${i}`))) % 1400 - 160;
      const y = 380 + random(`sy${i}`) * 1100;
      const r = 0.6 + random(`sr${i}`) * 1.8;
      return <circle key={i} cx={x} cy={y} r={r} fill="#EAF4FF" opacity={0.15 + random(`so${i}`) * 0.6} />;
    })}
  </g>
);

export const EarthGlobe: React.FC<WorldProps> = ({ beats, index, into, frame, data }) => {
  const prev = stateOf(index > 0 ? beats[index - 1]?.world : { ...beats[0]?.world, lon: (beats[0]?.world?.lon ?? 180) - 70, zoom: 0.72 });
  const next = stateOf(beats[index]?.world);
  const p = inOut(interpolate(into, [0, index === 0 ? 50 : 30], [0, 1], clamp));
  const mix = (k: keyof Cam) => prev[k] + (next[k] - prev[k]) * p;
  // The camera never quite stops: a slow drift keeps the planet alive.
  const lon = prev.lon + shortest(prev.lon, next.lon) * p + Math.sin(frame / 80) * 2.5;
  const lat = mix("lat") + Math.sin(frame / 130) * 0.8;
  const zoom = mix("zoom");
  const heat = mix("heat");
  const warm = mix("warm");
  const cool = mix("cool");
  const winds = mix("winds");
  const spikes = mix("spikes");
  const radius = R * zoom;
  // Big words take the stage: spikes fade while a stat or stamp is on screen.
  const busy = (b?: any) => (b?.stat || b?.stamp ? 1 : 0);
  const spikeOpacity = 1 - (busy(beats[index - 1]) + (busy(beats[index]) - busy(beats[index - 1])) * p);

  const projection = useMemo(() => geoOrthographic().clipAngle(90), []);
  projection.rotate([-lon, -lat, 0]).scale(radius).translate([CX, CY]);
  const path = geoPath(projection);
  const toScreen = (lo: number, la: number) => {
    const rad = Math.PI / 180;
    const [l0, p0] = [lon * rad, lat * rad];
    const cosC = Math.sin(p0) * Math.sin(la * rad) + Math.cos(p0) * Math.cos(la * rad) * Math.cos(lo * rad - l0);
    const s = projection([lo, la]);
    return { x: s ? s[0] : 0, y: s ? s[1] : 0, front: cosC > 0.02, cosC };
  };

  const land: { name: string; geometry: any }[] = data.land ?? [];
  const highlight = beats[index]?.world?.highlight as string | undefined;
  const pinIds: string[] = (beats[index]?.world?.pins as string[]) ?? [];
  const pinList: { id: string; lon: number; lat: number; label: string; sub?: string }[] = data.pins ?? [];
  const towers: { label: string; value: number; lon: number; lat: number }[] = data.spikes ?? [];

  // Heat: overlapping soft circles along the equator, wrapped on to the sphere by the projection.
  const heatLon = 135 + (262 - 135) * warm;
  const blobs = (centre: number, spread: number, size: number, n: number) =>
    Array.from({ length: n }).map((_, i) => {
      const f = n === 1 ? 0 : i / (n - 1) - 0.5;
      return path(geoCircle().center([centre + f * spread, f * -1.5]).radius(size * (1 - Math.abs(f) * 0.7)).precision(4)()) ?? "";
    });
  const breathing = 1 + Math.sin(frame / 16) * 0.04;
  const tongueOuter = blobs(heatLon, 30 + 55 * heat, (13 + 11 * heat) * breathing, 16);
  const tongueMiddle = blobs(heatLon, 24 + 45 * heat, (8 + 8 * heat) * breathing, 14);
  const tongueInner = blobs(heatLon, 16 + 32 * heat, (3.5 + 4 * heat) * breathing, 12);
  const pool = path(geoCircle().center([135, 2]).radius(20).precision(4)()) ?? "";
  const cold = blobs(245, 62, 10, 14);

  // Trade winds: arcs sliding west along the equator.
  const arrows = Array.from({ length: 8 }).map((_, i) => {
    const base = 280 - (((frame * 0.5 + i * 22) % 176));
    const la = -8 + (i % 3) * 8;
    return { line: path({ type: "LineString", coordinates: [[base + 9, la], [base, la]] } as any) ?? "", tip: toScreen(base, la), tail: toScreen(base + 2.5, la) };
  });

  const globeOpacity = 1;
  const year = /^\d{4}$/.test(beats[index]?.tag ?? "") && !beats[index]?.stat ? beats[index].tag : "";

  return (
    <div style={{ position: "absolute", inset: 0 }}>
      <svg width={1080} height={1920} style={{ position: "absolute", left: 0, top: 0 }}>
        <defs>
          <radialGradient id="glowAtmos" cx="50%" cy="50%" r="50%">
            <stop offset="82%" stopColor="#6EC6FF" stopOpacity="0.55" />
            <stop offset="90%" stopColor="#4FA8E8" stopOpacity="0.22" />
            <stop offset="100%" stopColor="#4FA8E8" stopOpacity="0" />
          </radialGradient>
          <radialGradient id="ocean" cx="36%" cy="30%" r="80%">
            <stop offset="0%" stopColor="#1F5B7E" />
            <stop offset="55%" stopColor="#0E3047" />
            <stop offset="100%" stopColor="#05121C" />
          </radialGradient>
          <radialGradient id="shade" cx="36%" cy="30%" r="78%">
            <stop offset="45%" stopColor="#000" stopOpacity="0" />
            <stop offset="82%" stopColor="#000" stopOpacity="0.45" />
            <stop offset="100%" stopColor="#000" stopOpacity="0.82" />
          </radialGradient>
          <radialGradient id="spec" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.22" />
            <stop offset="100%" stopColor="#FFFFFF" stopOpacity="0" />
          </radialGradient>
          <linearGradient id="spike" x1="0" y1="1" x2="0" y2="0">
            <stop offset="0%" stopColor="#FF6B3D" />
            <stop offset="100%" stopColor="#FFE9A8" />
          </linearGradient>
          <filter id="blur1" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation={16 * zoom} /></filter>
          <filter id="blur2" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation={13 * zoom} /></filter>
          <clipPath id="sphere"><circle cx={CX} cy={CY} r={radius} /></clipPath>
        </defs>

        <Stars drift={frame * 0.15 - lon * 2} />
        {year ? (
          <text x={CX} y={560} textAnchor="middle" fontFamily={fonts.display} fontWeight={700} fontSize={290} letterSpacing={-8}
            fill="none" stroke={colors.ink} strokeOpacity={interpolate(into, [0, 10], [0, 0.16], clamp)} strokeWidth={2}>{year}</text>
        ) : null}

        <circle cx={CX} cy={CY} r={radius * 1.16} fill="url(#glowAtmos)" opacity={globeOpacity} />
        <circle cx={CX} cy={CY} r={radius} fill="url(#ocean)" />
        <path d={path(geoGraticule10()) ?? ""} fill="none" stroke="#9AD4FF" strokeOpacity={0.09} strokeWidth={1} />

        <g clipPath="url(#sphere)">
          <path d={pool} fill="#FF8A4C" opacity={0.28 * (1 - warm)} filter="url(#blur1)" />
          <g filter="url(#blur1)" opacity={0.3 + 0.7 * heat}>
            {tongueOuter.map((d, i) => <path key={i} d={d} fill="#D93A26" />)}
          </g>
          <g filter="url(#blur2)" opacity={0.25 + 0.75 * heat}>
            {tongueMiddle.map((d, i) => <path key={i} d={d} fill="#FF8A3C" />)}
          </g>
          <g filter="url(#blur2)" opacity={0.2 + 0.8 * heat}>
            {tongueInner.map((d, i) => <path key={i} d={d} fill="#FFE3A0" />)}
          </g>
          <g filter="url(#blur1)" opacity={cool}>
            {cold.map((d, i) => <path key={i} d={d} fill="#58BDFF" />)}
          </g>
        </g>

        {/* A piece of land can't fill most of the visible globe: if one does, its outline flipped inside-out here. */}
        {land.filter((c) => path.area(c.geometry) < Math.PI * radius * radius * 0.55).map((c, i) => (
          <path key={i} d={path(c.geometry) ?? ""} fill={c.name === highlight ? "#FF8A4C" : "#4C5444"} fillOpacity={c.name === highlight ? 0.9 : 0.96}
            stroke="#E9EEDD" strokeOpacity={c.name === highlight ? 0.95 : 0.34} strokeWidth={c.name === highlight ? 2 : 0.8} strokeLinejoin="round" />
        ))}

        <g opacity={winds * 0.9}>
          {arrows.map((a, i) => (a.tip.front ? (
            <g key={i}>
              <path d={a.line} fill="none" stroke="#F4FAFF" strokeWidth={3} strokeLinecap="round" />
              <circle cx={a.tip.x} cy={a.tip.y} r={5} fill="#F4FAFF" />
            </g>
          ) : null))}
        </g>

        <circle cx={CX} cy={CY} r={radius} fill="url(#shade)" />
        <ellipse cx={CX - radius * 0.34} cy={CY - radius * 0.42} rx={radius * 0.42} ry={radius * 0.28} fill="url(#spec)" />
        <circle cx={CX} cy={CY} r={radius} fill="none" stroke="#9AD4FF" strokeOpacity={0.35} strokeWidth={1.5} />

        {/* Spikes rise straight out of the surface, one per event */}
        {towers.map((t, i) => {
          const show = inOut(interpolate(spikes, [i, i + 1], [0, 1], clamp));
          const b = toScreen(t.lon, t.lat);
          if (show <= 0 || !b.front || zoom > 1.45) return null;
          const dx = b.x - CX;
          const dy = b.y - CY;
          const len = Math.hypot(dx, dy) || 1;
          const height = (t.value / 2.4) * 190 * zoom * show;
          const tip = { x: b.x + (dx / len) * height, y: b.y + (dy / len) * height };
          const w = 13 * zoom;
          const nx = (-dy / len) * w;
          const ny = (dx / len) * w;
          return (
            <g key={t.label} opacity={spikeOpacity}>
              <path d={`M${b.x + nx},${b.y + ny} L${tip.x + nx * 0.45},${tip.y + ny * 0.45} L${tip.x - nx * 0.45},${tip.y - ny * 0.45} L${b.x - nx},${b.y - ny} Z`}
                fill="url(#spike)" stroke="#FFE9A8" strokeWidth={1} />
              <ellipse cx={b.x} cy={b.y} rx={w * 1.5} ry={w * 0.7} fill="#FFB36B" opacity={0.5} />
            </g>
          );
        })}

        {/* Pins: a pulsing dot on the place */}
        {pinList.filter((x) => pinIds.includes(x.id)).map((x) => {
          const s = toScreen(x.lon, x.lat);
          if (!s.front) return null;
          const t = ((frame % 40) / 40);
          return (
            <g key={x.id}>
              <circle cx={s.x} cy={s.y} r={10 + 34 * t} fill="none" stroke={colors.accent} strokeOpacity={1 - t} strokeWidth={3} />
              <circle cx={s.x} cy={s.y} r={9} fill={colors.accent} stroke={colors.bg} strokeWidth={3} />
            </g>
          );
        })}
      </svg>

      {/* Labels stay flat and sharp, above the globe */}
      {towers.map((t, i) => {
        const show = interpolate(spikes, [i + 0.4, i + 1], [0, 1], clamp);
        const b = toScreen(t.lon, t.lat);
        if (show <= 0 || !b.front || zoom > 1.45 || beats[index]?.stat || beats[index]?.stamp) return null;
        const len = Math.hypot(b.x - CX, b.y - CY) || 1;
        const height = (t.value / 2.4) * 190 * zoom + 56;
        const x = b.x + ((b.x - CX) / len) * height;
        const y = b.y + ((b.y - CY) / len) * height;
        return (
          <div key={t.label} style={{ position: "absolute", left: x - 80, top: Math.max(y - 52, 500), width: 160, textAlign: "center", opacity: show }}>
            <div style={{ fontFamily: fonts.mono, fontWeight: 700, fontSize: 28, color: colors.ink, textShadow: "0 2px 10px #000" }}>{t.label}</div>
            <div style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: 38, color: "#FFE9A8", textShadow: "0 2px 10px #000" }}>+{t.value.toFixed(1)}°</div>
          </div>
        );
      })}
      {pinList.filter((x) => pinIds.includes(x.id)).map((x) => {
        const s = toScreen(x.lon, x.lat);
        const a = interpolate(into, [12, 24], [0, 1], clamp);
        if (!s.front) return null;
        const width = Math.max(x.label.length * 29, (x.sub ?? "").length * 20) + 44;
        const left = Math.min(Math.max(84, s.x + 44), 1080 - 84 - width);
        const top = s.y - 150;
        return (
          <React.Fragment key={x.id}>
            <svg width={1080} height={1920} style={{ position: "absolute", left: 0, top: 0, opacity: a }}>
              <path d={`M${s.x},${s.y} L${left + 30},${top + 100}`} stroke={colors.accent} strokeWidth={2.5} fill="none" />
            </svg>
            <div style={{ position: "absolute", left, top, width, opacity: a, transform: `translateY(${(1 - a) * 18}px)`, background: "rgba(10,14,16,0.9)",
              border: `2px solid ${colors.accent}`, borderRadius: 16, padding: "12px 20px", boxSizing: "border-box" }}>
              <div style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: 46, lineHeight: 1.05, color: colors.ink }}>{x.label}</div>
              {x.sub ? <div style={{ fontFamily: fonts.mono, fontSize: 30, color: colors.accent, marginTop: 6 }}>{x.sub}</div> : null}
            </div>
          </React.Fragment>
        );
      })}
    </div>
  );
};
