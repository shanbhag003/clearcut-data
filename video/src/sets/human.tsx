// A finished anatomical figure for sets about the body and the senses: a person standing on the model, drawn with
// care (sets never build people out of rounded parts). Its organs light up, and nerve signals run from each organ
// to the brain, which glows as they arrive. Anchors give the screen point of any organ, for labels and wires.
import React from "react";
import { SILHOUETTE } from "../worlds/HumanBody";

export const ORGANS = ["brain", "eyes", "ears", "innerEar", "nose", "mouth", "skin", "muscles", "heart", "gut", "hands"] as const;
export type Organ = (typeof ORGANS)[number];
type Pt = [number, number];

// Figure coordinates: 600 wide, feet at y 1060, head centre at (300, 100).
const BRAIN: Pt = [300, 78];
const PATHS: Record<Organ, Pt[]> = {
  brain: [BRAIN],
  eyes: [[276, 126], [284, 104], [294, 84]],
  ears: [[236, 118], [258, 102], [288, 84]],
  innerEar: [[248, 116], [264, 100], [290, 84]],
  nose: [[300, 146], [300, 116], [300, 88]],
  mouth: [[300, 172], [306, 140], [302, 92]],
  skin: [[474, 452], [452, 402], [396, 252], [302, 236], [300, 140], [300, 92]],
  hands: [[502, 560], [474, 452], [396, 252], [302, 236], [300, 140], [300, 92]],
  muscles: [[236, 716], [240, 640], [300, 566], [300, 140], [300, 92]],
  heart: [[318, 306], [302, 250], [300, 140], [300, 92]],
  gut: [[300, 476], [300, 300], [300, 140], [300, 92]],
};
const NERVES: Pt[][] = [
  [[300, 92], [300, 566]], // spinal cord
  [[300, 236], [396, 252], [452, 402], [502, 560]], [[300, 236], [204, 252], [148, 402], [98, 560]], // arms
  [[300, 566], [240, 640], [238, 820], [234, 1030]], [[300, 566], [360, 640], [362, 820], [366, 1030]], // legs
];

const along = (pts: Pt[], t: number): Pt => {
  if (pts.length === 1) return pts[0];
  const lens = pts.slice(1).map(([x, y], i) => Math.hypot(x - pts[i][0], y - pts[i][1]));
  let left = lens.reduce((a, b) => a + b, 0) * Math.min(1, Math.max(0, t));
  for (let i = 0; i < lens.length; i++) {
    if (left <= lens[i]) {
      const f = left / (lens[i] || 1);
      return [pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f];
    }
    left -= lens[i];
  }
  return pts[pts.length - 1];
};
const d = (pts: Pt[]) => "M" + pts.map(([x, y]) => `${x},${y}`).join(" L");

export type HumanOpts = {
  /** Where its feet stand (screen point of the base) and its height on screen in pixels. */
  sx: number; sy: number; px: number;
  /** How lit each organ is, 0 to 1. */
  lit?: Partial<Record<Organ, number>>;
  /** Signals on their way to the brain: from an organ, t from 0 (leaving it) to 1 (arriving). */
  signals?: { from: Organ; t: number }[];
  /** The nervous system's visibility, 0 to 1 (show it when the story is about nerves). */
  nerves?: number;
  frame: number;
  accent?: string;
  key?: string;
  opacity?: number;
};

/** Screen point of an organ on a figure drawn with these options (for labels and wires). */
export const humanAt = (o: Pick<HumanOpts, "sx" | "sy" | "px">, organ: Organ): Pt => {
  const s = o.px / 1060;
  const [fx, fy] = PATHS[organ][0];
  return [o.sx + (fx - 300) * s, o.sy + (fy - 1060) * s];
};

export const Human: React.FC<HumanOpts> = (o) => {
  const s = o.px / 1060;
  const lit = (k: Organ) => Math.min(1, Math.max(0, o.lit?.[k] ?? 0));
  const accent = o.accent ?? "#FFD25E";
  const arriving = Math.max(0, ...(o.signals ?? []).map((g) => (g.t > 0.85 ? (g.t - 0.85) / 0.15 : 0)));
  const brain = Math.max(lit("brain"), arriving);
  const id = `hum-${o.key ?? "h"}`;
  const nerves = Math.max(o.nerves ?? 0, ...(o.signals ?? []).map(() => 0.6));
  const glow = (k: Organ, [x, y]: Pt, r: number, color = accent) => lit(k) > 0.01 ? (
    <g key={`g${k}${x}`}>
      <circle cx={x} cy={y} r={r * 2.4} fill={color} opacity={0.18 * lit(k) * (0.8 + 0.2 * Math.sin(o.frame / 6))} />
      <circle cx={x} cy={y} r={r * 1.3} fill="none" stroke={color} strokeWidth={4} opacity={0.9 * lit(k)} />
    </g>
  ) : null;
  return (
    <g key={o.key} opacity={o.opacity ?? 1}>
      <ellipse cx={o.sx + 20 * s} cy={o.sy} rx={190 * s} ry={46 * s} fill="#000" opacity={0.28} />
      <g transform={`translate(${o.sx - 300 * s} ${o.sy - 1060 * s}) scale(${s})`}>
        <defs>
          <linearGradient id={`${id}-skin`} x1="0" x2="1">
            <stop offset="0%" stopColor="#F2C7A9" /><stop offset="55%" stopColor="#E3AA88" /><stop offset="100%" stopColor="#B97C5E" />
          </linearGradient>
          <radialGradient id={`${id}-brain`} cx="40%" cy="35%"><stop offset="0%" stopColor="#FFE0E6" /><stop offset="100%" stopColor="#D47A93" /></radialGradient>
        </defs>
        {/* body */}
        <path d={SILHOUETTE} fill={`url(#${id}-skin)`} opacity={0.94} stroke="#FFF1E6" strokeOpacity={0.5} strokeWidth={3} />
        <rect x={274} y={160} width={52} height={30} fill="#E3AA88" opacity={0.94} />
        <ellipse cx={300} cy={100} rx={62} ry={78} fill={`url(#${id}-skin)`} stroke="#FFF1E6" strokeOpacity={0.5} strokeWidth={3} />
        {/* muscles, heart and gut, faint unless the story is about them */}
        <path d="M222,650 Q206,720 228,800 Q250,812 258,780 Q266,710 250,650 Z" fill="#C8504A" opacity={0.18 + 0.7 * lit("muscles")} />
        <path d="M378,650 Q394,720 372,800 Q350,812 342,780 Q334,710 350,650 Z" fill="#C8504A" opacity={0.18 + 0.7 * lit("muscles")} />
        <path d="M318,338 C282,312 286,276 306,278 C316,279 318,288 318,292 C318,288 322,279 332,278 C352,276 356,312 318,338 Z" fill="#D9473D" opacity={0.25 + 0.7 * lit("heart")} />
        <path d="M266,440 q34,-22 70,0 q14,22 -8,34 q-28,14 -56,0 q-20,-14 -6,-34" fill="#C77B55" opacity={0.2 + 0.7 * lit("gut")} />
        {/* skin sensors on the forearm */}
        {Array.from({ length: 9 }).map((_, i) => (
          <circle key={i} cx={462 + (i % 3) * 12} cy={436 + Math.floor(i / 3) * 14} r={4} fill={accent} opacity={0.15 + 0.85 * lit("skin")} />
        ))}
        {/* nerves */}
        {NERVES.map((n, i) => <path key={i} d={d(n)} fill="none" stroke="#FFE7A0" strokeWidth={5} strokeLinecap="round" strokeLinejoin="round" opacity={0.15 + 0.6 * nerves} />)}
        {(Object.keys(PATHS) as Organ[]).filter((k) => k !== "brain" && (lit(k) > 0.01 || (o.signals ?? []).some((g) => g.from === k))).map((k) => (
          <path key={`n${k}`} d={d(PATHS[k])} fill="none" stroke={accent} strokeWidth={6} strokeLinecap="round" strokeLinejoin="round" opacity={0.85} />
        ))}
        {/* brain, seen through the skull, lighting up as news arrives */}
        <ellipse cx={BRAIN[0]} cy={BRAIN[1]} rx={46 + 4 * brain} ry={36 + 3 * brain} fill={`url(#${id}-brain)`} opacity={0.85} />
        <path d="M300,44 L300,112 M276,58 q12,14 -2,26 q-10,10 4,22 M324,58 q-12,14 2,26 q10,10 -4,22" fill="none" stroke="#A9526B" strokeWidth={3} opacity={0.8} />
        {brain > 0.01 ? <ellipse cx={BRAIN[0]} cy={BRAIN[1]} rx={90} ry={74} fill={accent} opacity={0.22 * brain} /> : null}
        {/* face: eyes, ears (with the inner ear's balance canals), nose, mouth */}
        {[276, 324].map((x) => (
          <g key={x}>
            <ellipse cx={x} cy={126} rx={13} ry={8} fill="#FBF8F2" />
            <circle cx={x} cy={126} r={6} fill="#3E7CB8" /><circle cx={x} cy={126} r={2.8} fill="#111" />
          </g>
        ))}
        {[236, 364].map((x) => <ellipse key={x} cx={x} cy={118} rx={10} ry={18} fill="#D69A7A" stroke="#B97C5E" strokeWidth={2} />)}
        <g opacity={0.25 + 0.75 * lit("innerEar")}>
          <circle cx={250} cy={112} r={7} fill="none" stroke="#7CD3FF" strokeWidth={3} />
          <circle cx={244} cy={106} r={6} fill="none" stroke="#7CD3FF" strokeWidth={3} />
          <path d="M250,120 q-8,6 -2,12 q8,4 10,-4" fill="none" stroke="#7CD3FF" strokeWidth={3} />
        </g>
        <path d="M300,118 L292,150 Q300,156 308,150" fill="none" stroke="#B97C5E" strokeWidth={4} strokeLinecap="round" />
        <path d="M284,170 Q300,182 316,170" fill={lit("mouth") > 0.3 ? "#C8414B" : "none"} stroke="#9A5544" strokeWidth={4} strokeLinecap="round" />
        {glow("eyes", [300, 126], 30)}
        {glow("ears", [236, 118], 20)}
        {glow("innerEar", [248, 112], 16, "#7CD3FF")}
        {glow("nose", [300, 140], 16)}
        {glow("mouth", [300, 172], 18, "#FF6B57")}
        {glow("skin", [474, 450], 28)}
        {glow("hands", [502, 560], 26)}
        {glow("muscles", [236, 716], 40, "#FF6B57")}
        {glow("heart", [318, 306], 30, "#FF6B57")}
        {glow("gut", [300, 476], 34)}
        {/* signals running to the brain */}
        {(o.signals ?? []).map((g, i) => {
          const [x, y] = along(PATHS[g.from], g.t);
          return (
            <g key={`s${i}`}>
              <circle cx={x} cy={y} r={22} fill={accent} opacity={0.35} />
              <circle cx={x} cy={y} r={10} fill="#FFFBEA" />
            </g>
          );
        })}
      </g>
    </g>
  );
};
