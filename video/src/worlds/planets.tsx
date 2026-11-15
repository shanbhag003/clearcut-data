// Planet faces with their real looks, shared by the space world, the cut-away shot and the cover:
// Jupiter's bands and Great Red Spot, Saturn's pale bands, Earth's oceans and clouds, Mars's rust and polar cap,
// the Moon's and Mercury's craters, Venus's cloud swirls and the Sun's boiling surface. Everything drifts slowly,
// so a planet always looks alive, and sunlight comes from the upper left.
import React from "react";
import { random } from "remotion";

export const PLANETS = ["sun", "mercury", "venus", "earth", "moon", "mars", "jupiter", "saturn"] as const;

type Band = [number, number, string]; // centre (-1 top to 1 bottom), half-height, colour
const JUPITER: Band[] = [
  [-0.86, 0.14, "#B9A58C"], [-0.66, 0.07, "#E8D8BC"], [-0.55, 0.05, "#B48660"], [-0.42, 0.07, "#F1E2C4"], [-0.27, 0.09, "#A9714A"],
  [-0.1, 0.07, "#F4E6CB"], [0.04, 0.07, "#E2C49B"], [0.18, 0.08, "#9C6440"], [0.33, 0.06, "#EEDDBE"], [0.47, 0.07, "#B98C64"],
  [0.62, 0.07, "#E6D2B0"], [0.84, 0.16, "#AE9C86"],
];
const SATURN: Band[] = [
  [-0.8, 0.2, "#CDBB92"], [-0.5, 0.1, "#E9DAB0"], [-0.3, 0.1, "#D8C190"], [-0.08, 0.12, "#F2E5BF"], [0.16, 0.1, "#E2CE9E"],
  [0.38, 0.1, "#D3BC8A"], [0.62, 0.12, "#E5D4A6"], [0.86, 0.14, "#C4B088"],
];

export const PlanetFace: React.FC<{ id: string; x: number; y: number; r: number; frame: number; uid: string; lit?: boolean }> = ({ id, x, y, r, frame, uid, lit = true }) => {
  const clip = `pf-${uid}`;
  const drift = (speed: number, seed: number, span: number) => ((((frame * speed + seed * span) % span) + span) % span) - span / 2;
  const bands = (list: Band[], speed: number) =>
    list.map(([c, h, col], i) => (
      <g key={i}>
        <rect x={x - r} y={y + (c - h) * r} width={2 * r} height={2 * h * r + 1} fill={col} />
        {/* turbulent streaks riding each band */}
        {Array.from({ length: 3 }).map((_, k) => (
          <ellipse key={k} cx={x + drift(speed * (1 + (i % 3) * 0.3) * (i % 2 ? 1 : -1), random(`${id}${i}${k}`), 3 * r)} cy={y + (c + (k - 1) * h * 0.5) * r}
            rx={r * (0.25 + random(`w${i}${k}`) * 0.3)} ry={Math.max(1.2, h * r * 0.18)} fill={i % 2 ? "#FFFFFF" : "#6B4126"} opacity={0.16} />
        ))}
      </g>
    ));
  const spots = (n: number, base: string, dark: string, seed: string, speed = 0.15) =>
    Array.from({ length: n }).map((_, i) => {
      const sr = r * (0.05 + random(`${seed}r${i}`) * 0.14);
      return (
        <g key={i}>
          <circle cx={x + drift(speed, random(`${seed}x${i}`), 2.4 * r)} cy={y + (random(`${seed}y${i}`) * 1.7 - 0.85) * r} r={sr} fill={dark} opacity={0.45} />
          <circle cx={x + drift(speed, random(`${seed}x${i}`), 2.4 * r) - sr * 0.15} cy={y + (random(`${seed}y${i}`) * 1.7 - 0.85) * r - sr * 0.15} r={sr * 0.8} fill={base} opacity={0.5} />
        </g>
      );
    });

  let face: React.ReactNode;
  switch (id) {
    case "jupiter": {
      const gx = x + drift(0.35, 0.3, 2.6 * r);
      face = (
        <>
          <rect x={x - r} y={y - r} width={2 * r} height={2 * r} fill="#D9BC94" />
          {bands(JUPITER, 0.5)}
          {/* The Great Red Spot, a storm bigger than Earth */}
          <ellipse cx={gx} cy={y + 0.4 * r} rx={r * 0.24} ry={r * 0.13} fill="#E9B08A" />
          <ellipse cx={gx} cy={y + 0.4 * r} rx={r * 0.19} ry={r * 0.095} fill="#C4583A" />
          <ellipse cx={gx - r * 0.03} cy={y + 0.39 * r} rx={r * 0.09} ry={r * 0.045} fill="#A8442C" />
        </>
      );
      break;
    }
    case "saturn":
      face = <><rect x={x - r} y={y - r} width={2 * r} height={2 * r} fill="#E4D2A2" />{bands(SATURN, 0.3)}</>;
      break;
    case "earth":
      face = (
        <>
          <rect x={x - r} y={y - r} width={2 * r} height={2 * r} fill="#1F5FA8" />
          {[[0.1, -0.25, 0.42, 0.3], [0.55, 0.2, 0.3, 0.42], [0.95, -0.1, 0.36, 0.24], [1.5, 0.35, 0.28, 0.2], [1.9, -0.35, 0.4, 0.26]].map(([s, cy, w, h], i) => (
            <ellipse key={i} cx={x + drift(0.4, s, 2.6 * r)} cy={y + cy * r} rx={w * r} ry={h * r} fill={i % 2 ? "#6E8F4E" : "#8A9A5A"} />
          ))}
          <ellipse cx={x} cy={y - r * 0.93} rx={r * 0.6} ry={r * 0.14} fill="#F1F6FA" />
          <ellipse cx={x} cy={y + r * 0.95} rx={r * 0.7} ry={r * 0.12} fill="#F1F6FA" />
          {Array.from({ length: 7 }).map((_, i) => (
            <ellipse key={`c${i}`} cx={x + drift(0.7, random(`cl${i}`), 2.8 * r)} cy={y + (random(`cy${i}`) * 1.6 - 0.8) * r} rx={r * (0.2 + random(`cw${i}`) * 0.3)}
              ry={r * 0.045} fill="#FFFFFF" opacity={0.6} />
          ))}
        </>
      );
      break;
    case "mars":
      face = (
        <>
          <rect x={x - r} y={y - r} width={2 * r} height={2 * r} fill="#C1643A" />
          {[[0.2, 0.1, 0.5, 0.16], [0.9, -0.2, 0.34, 0.2], [1.6, 0.3, 0.42, 0.14]].map(([s, cy, w, h], i) => (
            <ellipse key={i} cx={x + drift(0.3, s, 2.6 * r)} cy={y + cy * r} rx={w * r} ry={h * r} fill="#7A3A22" opacity={0.6} />
          ))}
          <ellipse cx={x} cy={y - r * 0.92} rx={r * 0.42} ry={r * 0.13} fill="#F6EEE6" />
        </>
      );
      break;
    case "moon":
    case "mercury":
      face = (
        <>
          <rect x={x - r} y={y - r} width={2 * r} height={2 * r} fill={id === "moon" ? "#BDB8AE" : "#A9A29A"} />
          {id === "moon" ? [[-0.2, -0.3, 0.32], [0.25, 0.05, 0.24], [-0.3, 0.3, 0.2]].map(([cx, cy, s], i) => (
            <ellipse key={i} cx={x + cx * r} cy={y + cy * r} rx={s * r} ry={s * r * 0.8} fill="#8D887F" opacity={0.7} />
          )) : null}
          {spots(14, "#D2CDC4", "#6E6A63", id, 0.12)}
        </>
      );
      break;
    case "venus":
      face = (
        <>
          <rect x={x - r} y={y - r} width={2 * r} height={2 * r} fill="#E9D3A0" />
          {Array.from({ length: 6 }).map((_, i) => (
            <path key={i} d={`M${x - r + drift(0.3, random(`v${i}`), 0.8 * r)},${y + (i / 3 - 0.85) * r} q${r * 0.5},${-r * 0.15} ${r},0 t${r},0`}
              fill="none" stroke="#C9A96B" strokeWidth={r * 0.06} opacity={0.5} />
          ))}
        </>
      );
      break;
    case "sun":
      face = (
        <>
          <rect x={x - r} y={y - r} width={2 * r} height={2 * r} fill="#FFB938" />
          <circle cx={x - r * 0.15} cy={y - r * 0.15} r={r * 0.85} fill="#FFD25E" opacity={0.6} />
          {/* fine boiling granules, too small to read as spots */}
          {Array.from({ length: 220 }).map((_, i) => {
            const a = random(`sa${i}`) * Math.PI * 2;
            const d = Math.sqrt(random(`sd${i}`)) * r;
            return <circle key={i} cx={x + Math.cos(a) * d} cy={y + Math.sin(a) * d} r={r * (0.012 + random(`ss${i}`) * 0.018) * (1 + Math.sin(frame / 7 + i) * 0.3)}
              fill={i % 3 ? "#FFF0B0" : "#E8781A"} opacity={0.45} />;
          })}
        </>
      );
      break;
    default:
      face = <rect x={x - r} y={y - r} width={2 * r} height={2 * r} fill="#9DA7B3" />;
  }
  return (
    <g>
      <defs>
        <clipPath id={clip}><circle cx={x} cy={y} r={r} /></clipPath>
        <radialGradient id={`${clip}-limb`} cx="50%" cy="50%" r="50%">
          <stop offset="60%" stopColor="#000" stopOpacity="0" /><stop offset="100%" stopColor="#000" stopOpacity={id === "sun" ? 0.25 : 0.55} />
        </radialGradient>
        <radialGradient id={`${clip}-light`} cx="28%" cy="26%" r="95%">
          <stop offset="0%" stopColor="#FFF" stopOpacity="0.28" /><stop offset="45%" stopColor="#FFF" stopOpacity="0" />
          <stop offset="75%" stopColor="#000" stopOpacity={lit && id !== "sun" ? 0.35 : 0} /><stop offset="100%" stopColor="#000" stopOpacity={lit && id !== "sun" ? 0.75 : 0} />
        </radialGradient>
      </defs>
      <g clipPath={`url(#${clip})`}>
        {face}
        <circle cx={x} cy={y} r={r} fill={`url(#${clip}-limb)`} />
        <circle cx={x} cy={y} r={r} fill={`url(#${clip}-light)`} />
      </g>
    </g>
  );
};

// What each body is made of, outside in, when a reel cuts it open. Gas giants have no hard edges between layers.
export const INSIDES: Record<string, { colors: string[]; gas: boolean }> = {
  jupiter: { colors: ["#EAD2A8", "#C9935F", "#6F8FC4", "#3F5E9A", "#C98A5A"], gas: true },
  saturn: { colors: ["#F0E0B4", "#CDAE78", "#7E9AC8", "#46659E", "#B98A60"], gas: true },
  earth: { colors: ["#7A5C3E", "#C9532C", "#F08A2C", "#FFD36A", "#FFF3C4"], gas: false },
  mars: { colors: ["#A8552E", "#C96A3A", "#E29A52", "#F7D08A"], gas: false },
  moon: { colors: ["#A9A49B", "#8A6F58", "#C77C45", "#F2C06A"], gas: false },
  sun: { colors: ["#FF9A2E", "#FFB84D", "#FFD670", "#FFF0A8", "#FFFFFF"], gas: true },
};
