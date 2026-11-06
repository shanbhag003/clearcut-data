// Space for story mode: stars with depth, planets on tilted orbits, the Sun, a black hole with a glowing disk,
// and a warped space-time grid for gravity. The camera flies between objects; everything glides.
//
// beat.world: focus (sun | mercury | venus | earth | moon | mars | jupiter | saturn | blackhole), zoom (1 = the
// whole system, 4 = close up), orbits 0-1, grid 0-1 (warped space-time around the focus), pull 0-1 (matter
// falling toward the focus), swap 0-1 (the Sun replaced by a black hole), callout {label, sub}.
import React from "react";
import { interpolate, random } from "remotion";
import { colors, fonts } from "../theme";
import type { WorldProps } from "./index";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const inOut = (p: number) => (p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2);
const CX = 540;
const CY = 880;
const TILT = 0.34;

type Body = { id: string; orbit: number; speed: number; r: number; light: string; dark: string; parent?: string; rings?: boolean };
const BODIES: Body[] = [
  { id: "sun", orbit: 0, speed: 0, r: 62, light: "#FFF3B0", dark: "#FF9A2E" },
  { id: "mercury", orbit: 110, speed: 1.6, r: 8, light: "#CFC6BA", dark: "#5C544B" },
  { id: "venus", orbit: 165, speed: 1.2, r: 15, light: "#F4DDA6", dark: "#8A6A35" },
  { id: "earth", orbit: 235, speed: 1, r: 16, light: "#7CC6FF", dark: "#0E3B66" },
  { id: "moon", orbit: 30, speed: 5, r: 5, light: "#E8E6E0", dark: "#6B6A66", parent: "earth" },
  { id: "mars", orbit: 305, speed: 0.8, r: 11, light: "#FF9C6B", dark: "#7A2E12" },
  { id: "jupiter", orbit: 400, speed: 0.45, r: 38, light: "#F2D2A8", dark: "#7D5230" },
  { id: "saturn", orbit: 500, speed: 0.33, r: 31, light: "#F4E2B4", dark: "#80683A", rings: true },
  { id: "blackhole", orbit: 720, speed: 0.1, r: 52, light: "#000000", dark: "#000000" },
];

const place = (b: Body, frame: number): [number, number] => {
  const a = (BODIES.indexOf(b) * 137 * Math.PI) / 180 + (frame / 900) * b.speed;
  const [px, pz] = b.parent ? place(BODIES.find((x) => x.id === b.parent) as Body, frame) : [0, 0];
  return [px + Math.cos(a) * b.orbit, pz + Math.sin(a) * b.orbit];
};

export const Cosmos: React.FC<WorldProps> = ({ beats, index, into, frame }) => {
  const prev = (index > 0 ? beats[index - 1]?.world : { ...beats[0]?.world, zoom: 0.55, focus: "sun" }) ?? {};
  const next = beats[index]?.world ?? {};
  const p = inOut(interpolate(into, [0, index === 0 ? 50 : 32], [0, 1], clamp));
  const num = (k: string, d: number) => (prev[k] ?? d) + ((next[k] ?? d) - (prev[k] ?? d)) * p;
  const zoom = num("zoom", 1);
  const orbits = num("orbits", 1);
  const grid = num("grid", 0);
  const pull = num("pull", 0);
  const byId = (id?: string) => BODIES.find((b) => b.id === id) ?? BODIES[0];
  const [ax, az] = place(byId(prev.focus), frame);
  const [bx, bz] = place(byId(next.focus), frame);
  const fx = ax + (bx - ax) * p;
  const fz = az + (bz - az) * p;
  const screen = (x: number, z: number): [number, number] => [CX + (x - fx) * zoom, CY + (z - fz) * zoom * TILT];
  const focus = byId(next.focus);
  const [sx, sy] = screen(...place(focus, frame));

  // Far things first, so nearer planets pass in front.
  const order = [...BODIES].sort((a, b) => place(a, frame)[1] - place(b, frame)[1]);

  // Space-time grid: a sheet that sinks around the focus.
  const well = (x: number, y: number) => {
    const d2 = ((x - sx) ** 2 + ((y - sy) / TILT) ** 2) / (150 + 60 * zoom) ** 2;
    return (170 * grid) / (1 + d2 * 2.2);
  };
  const gridLines: string[] = [];
  if (grid > 0.01) {
    for (let i = -8; i <= 8; i++) {
      const horiz: string[] = [];
      const vert: string[] = [];
      for (let j = -14; j <= 14; j++) {
        const hx = CX + j * 80;
        const hy = CY + i * 80 * TILT * 1.3;
        horiz.push(`${hx},${hy + well(hx, hy)}`);
        const vx = CX + i * 110;
        const vy = CY + j * 40 * TILT * 2;
        vert.push(`${vx},${vy + well(vx, vy)}`);
      }
      gridLines.push(horiz.join(" "), vert.join(" "));
    }
  }
  const callout = next.callout as { label?: string; sub?: string } | undefined;
  const calloutIn = interpolate(into, [10, 24], [0, 1], clamp);
  const r = (b: Body) => b.r * Math.pow(zoom, 0.82);
  const big = r(focus) > 90;
  const swap = num("swap", 0);
  const isHole = (w: Record<string, any>) => (w.focus === "blackhole" ? 1 : 0);
  const away = isHole(prev) + (isHole(next) - isHole(prev)) * p; // 1 = at the black hole, with the planets far behind
  const hole = (key: string, x: number, y: number, size: number) => {
    const spin = frame * 1.4;
    return (
      <g key={key}>
                <ellipse cx={x} cy={y} rx={size * 3.4} ry={size * 3.4} fill="url(#corona)" opacity={0.22} />
                <ellipse cx={x} cy={y} rx={size * 2.7} ry={size * 0.9} fill="none" stroke="#FF8A3D" strokeWidth={size * 0.7} opacity={0.5} filter="url(#soft)" />
                <path d={`M${x - size * 2.7},${y} A${size * 2.7},${size * 0.9} 0 0 1 ${x + size * 2.7},${y}`} fill="none" stroke="url(#disk)" strokeWidth={size * 0.42} />
                <circle cx={x} cy={y} r={size * 1.16} fill="none" stroke="#FFE7A8" strokeWidth={Math.max(2, size * 0.09)} />
                <circle cx={x} cy={y} r={size * 1.08} fill="#000" />
                <path d={`M${x - size * 2.7},${y} A${size * 2.7},${size * 0.9} 0 0 0 ${x + size * 2.7},${y}`} fill="none" stroke="url(#disk)" strokeWidth={size * 0.42} />
                {Array.from({ length: 10 }).map((_, i) => {
                  const a = ((spin + i * 36) * Math.PI) / 180;
                  return <circle key={i} cx={x + Math.cos(a) * size * 2.7} cy={y + Math.sin(a) * size * 0.9} r={Math.max(1.5, size * 0.05)} fill="#FFF6D6" opacity={Math.sin(a) > 0 ? 0.95 : 0.3} />;
                })}
              </g>
    );
  };

  return (
    <div style={{ position: "absolute", inset: 0 }}>
      <svg width={1080} height={1920} style={{ position: "absolute", left: 0, top: 0 }}>
        <defs>
          <radialGradient id="nebula"><stop offset="0%" stopColor="#3B4F9E" stopOpacity="0.32" /><stop offset="100%" stopColor="#3B4F9E" stopOpacity="0" /></radialGradient>
          <radialGradient id="nebula2"><stop offset="0%" stopColor="#8A3B8F" stopOpacity="0.22" /><stop offset="100%" stopColor="#8A3B8F" stopOpacity="0" /></radialGradient>
          <radialGradient id="corona"><stop offset="35%" stopColor="#FFB84D" stopOpacity="0.85" /><stop offset="100%" stopColor="#FF7A1A" stopOpacity="0" /></radialGradient>
          <linearGradient id="disk" x1="0" x2="1"><stop offset="0%" stopColor="#FF6A2B" /><stop offset="50%" stopColor="#FFE7A8" /><stop offset="100%" stopColor="#FF6A2B" /></linearGradient>
          {BODIES.filter((b) => b.id !== "blackhole").map((b) => (
            <radialGradient key={b.id} id={`p-${b.id}`} cx={b.id === "sun" ? "50%" : "34%"} cy={b.id === "sun" ? "50%" : "30%"} r="75%">
              <stop offset="0%" stopColor={b.light} /><stop offset="100%" stopColor={b.dark} />
            </radialGradient>
          ))}
          <filter id="soft"><feGaussianBlur stdDeviation="10" /></filter>
        </defs>
        <ellipse cx={300 - fx * 0.03} cy={700 - fz * 0.02} rx={520} ry={360} fill="url(#nebula)" />
        <ellipse cx={820 - fx * 0.05} cy={1080 - fz * 0.03} rx={460} ry={320} fill="url(#nebula2)" />
        {Array.from({ length: 260 }).map((_, i) => {
          const depth = 0.1 + random(`d${i}`) * 0.5;
          const x = ((random(`x${i}`) * 1500 - fx * depth + frame * 0.03 * depth) % 1500 + 1500) % 1500 - 200;
          const y = 340 + random(`y${i}`) * 1100 - fz * depth * 0.1;
          return <circle key={i} cx={x} cy={y} r={0.5 + depth * 3} fill="#EFF6FF" opacity={0.2 + random(`o${i}`) * 0.7} />;
        })}

        {gridLines.map((pts, i) => (
          <polyline key={i} points={pts} fill="none" stroke="#7CC6FF" strokeOpacity={0.3 * grid} strokeWidth={1.4} />
        ))}

        {BODIES.filter((b) => b.orbit > 0 && !b.parent && b.id !== "blackhole").map((b) => {
          const [ox, oy] = screen(0, 0);
          return <ellipse key={b.id} cx={ox} cy={oy} rx={b.orbit * zoom} ry={b.orbit * zoom * TILT} fill="none" stroke="#DCE9FF" strokeOpacity={0.22 * orbits * (1 - away)} strokeWidth={1.2} />;
        })}

        {order.map((b) => {
          const [x, y] = screen(...place(b, frame));
          const size = r(b);
          if (x < -400 || x > 1480 || y < -200 || y > 2100) return null;
          if (b.id === "blackhole") return away > 0.01 ? <g key={b.id} opacity={away}>{hole("far", x, y, size)}</g> : null;
          if (away > 0.99) return null;
          return (
            <g key={b.id} opacity={1 - away}>
              {b.id === "sun" && swap > 0.01 ? <g opacity={swap}>{hole("swap", x, y, size * 0.62)}</g> : null}
              <g opacity={b.id === "sun" ? 1 - swap : 1}>
              {b.id === "sun" ? <circle cx={x} cy={y} r={size * (2.5 + Math.sin(frame / 18) * 0.08)} fill="url(#corona)" /> : null}
              {b.rings ? <ellipse cx={x} cy={y} rx={size * 2.1} ry={size * 0.62} fill="none" stroke="#E9D9A8" strokeOpacity={0.75} strokeWidth={Math.max(2, size * 0.2)} /> : null}
              <circle cx={x} cy={y} r={size} fill={`url(#p-${b.id})`} />
              {b.id === "earth" && size > 24 ? (
                <g opacity={0.8}>
                  <ellipse cx={x - size * 0.25} cy={y - size * 0.2} rx={size * 0.34} ry={size * 0.24} fill="#5C8F58" />
                  <ellipse cx={x + size * 0.34} cy={y + size * 0.28} rx={size * 0.24} ry={size * 0.32} fill="#5C8F58" />
                </g>
              ) : null}
              {b.id === "jupiter" ? [-0.4, -0.1, 0.25, 0.55].map((f) => (
                <ellipse key={f} cx={x} cy={y + f * size} rx={size * Math.sqrt(1 - f * f) * 0.98} ry={size * 0.07} fill="#8C5A32" opacity={0.42} />
              )) : null}
              {b.rings ? <path d={`M${x - size * 2.1},${y} A${size * 2.1},${size * 0.62} 0 0 0 ${x + size * 2.1},${y}`} fill="none" stroke="#F1E3B8" strokeWidth={Math.max(2, size * 0.2)} /> : null}
              </g>
            </g>
          );
        })}

        {/* Matter falling toward the focus */}
        {pull > 0.01 ? Array.from({ length: 46 }).map((_, i) => {
          const t = ((frame * 0.012 + random(`t${i}`)) % 1);
          const a = random(`a${i}`) * Math.PI * 2 + t * 5;
          const d = (1 - t) * (340 + random(`r${i}`) * 180) + r(focus) * 1.2;
          const dx = Math.cos(a) * d;
          const dy = Math.sin(a) * d * 0.55;
          if (Math.hypot(dx, dy) < r(focus) * 1.2) return null;
          return <circle key={i} cx={sx + dx} cy={sy + dy} r={1.5 + t * 3} fill="#FFE7A8" opacity={pull * t} />;
        }) : null}
      </svg>
      {callout?.label ? (
        <>
          {!big ? (
            <svg width={1080} height={1920} style={{ position: "absolute", left: 0, top: 0, opacity: calloutIn }}>
              <path d={`M${sx},${sy} L${Math.min(sx + 170, 740)},${sy - 150}`} stroke={colors.accent} strokeWidth={2.5} />
            </svg>
          ) : null}
          <div style={{ position: "absolute", left: big ? 540 - 188 : Math.min(sx + 120, 620), top: big ? Math.min(sy + r(focus) * 1.5 + 30, 1040) : Math.max(sy - 240, 500), maxWidth: 376, textAlign: big ? "center" : "left", opacity: calloutIn, background: "rgba(10,14,16,0.9)",
            border: `2px solid ${colors.accent}`, borderRadius: 16, padding: "12px 20px", transform: `translateY(${(1 - calloutIn) * 18}px)` }}>
            <div style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: 44, lineHeight: 1.05, color: colors.ink }}>{callout.label}</div>
            {callout.sub ? <div style={{ fontFamily: fonts.mono, fontSize: 28, color: colors.accent, marginTop: 6 }}>{callout.sub}</div> : null}
          </div>
        </>
      ) : null}
    </div>
  );
};
