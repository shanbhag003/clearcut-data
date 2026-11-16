// The body for story mode: a glowing figure with organs and blood flowing through it. The camera moves in on an
// organ, and a microscope lens opens to show cells close up.
//
// beat.world: focus (whole | brain | eyes | heart | lungs | gut | muscle | bone | blood | skin), flow 0-1 (blood
// moving), lens 0 or 1 (microscope open), red 0-1, bacteria 0-1, neurons 0-1 (what's in the lens), callout {label, sub}.
import React from "react";
import { interpolate, random } from "remotion";
import { colors, fonts } from "../theme";
import type { WorldProps } from "./index";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const inOut = (p: number) => (p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2);
type Pt = [number, number];

// Camera: where in the 600 x 1100 figure to look, and how close.
const CAM: Record<string, { x: number; y: number; z: number }> = {
  whole: { x: 300, y: 545, z: 0.7 },
  brain: { x: 300, y: 100, z: 2.6 },
  eyes: { x: 300, y: 120, z: 3.2 },
  heart: { x: 318, y: 310, z: 2.3 },
  lungs: { x: 300, y: 310, z: 1.9 },
  gut: { x: 300, y: 480, z: 2.1 },
  muscle: { x: 150, y: 380, z: 1.8 },
  bone: { x: 300, y: 545, z: 0.74 },
  blood: { x: 300, y: 350, z: 1.4 },
  skin: { x: 110, y: 480, z: 2.4 },
};

// A dense smooth line through the points (Catmull-Rom), so nothing in the figure has a hard corner.
const smooth = (pts: Pt[], closed = false): Pt[] => {
  const at = (i: number) => (closed ? pts[(i + pts.length) % pts.length] : pts[Math.max(0, Math.min(pts.length - 1, i))]);
  const out: Pt[] = [];
  for (let i = 0; i < (closed ? pts.length : pts.length - 1); i++) {
    const [a, b, c, d] = [at(i - 1), at(i), at(i + 1), at(i + 2)];
    for (let k = 0; k < 8; k++) {
      const t = k / 8;
      const f = (j: 0 | 1) => 0.5 * (2 * b[j] + (c[j] - a[j]) * t + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * t * t + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * t * t * t);
      out.push([f(0), f(1)]);
    }
  }
  if (!closed) out.push(pts[pts.length - 1]);
  return out;
};
const line = (pts: Pt[]) => "M" + pts.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" L");

// The right half of the body as offsets from the middle, from the neck round to the crotch; the left is its mirror.
const HALF: Pt[] = [[30, 168], [34, 196], [92, 220], [128, 262], [150, 330], [178, 400], [198, 470], [212, 540], [224, 585], [205, 598], [186, 550],
  [160, 470], [136, 410], [112, 340], [102, 300], [92, 370], [86, 440], [100, 530], [106, 620], [102, 720], [94, 810], [94, 900], [80, 1020],
  [110, 1058], [40, 1062], [38, 1020], [34, 900], [32, 810], [22, 720], [6, 625]];
export const SILHOUETTE = line(smooth([...HALF.map(([x, y]): Pt => [300 + x, y]), ...[...HALF].reverse().map(([x, y]): Pt => [300 - x, y])], true)) + " Z";
const ARMS_LEGS: [Pt, Pt, number][] = [
  [[208, 262], [150, 400], 44], [[150, 400], [104, 545], 32], [[392, 262], [450, 400], 44], [[450, 400], [496, 545], 32],
  [[236, 620], [240, 810], 58], [[240, 810], [240, 1010], 42], [[364, 620], [360, 810], 58], [[360, 810], [360, 1010], 42],
];
const VESSELS: Pt[][] = [
  [[318, 305], [305, 240], [210, 250], [150, 400], [104, 545]],
  [[318, 305], [305, 240], [390, 250], [450, 400], [496, 545]],
  [[318, 305], [305, 240], [300, 170], [300, 130]],
  [[318, 305], [302, 420], [300, 570], [240, 640], [240, 810], [240, 1020]],
  [[318, 305], [302, 420], [300, 570], [360, 640], [360, 810], [360, 1020]],
].map((v) => smooth(v as Pt[]));
const along = (pts: Pt[], t: number): Pt => {
  const seg = t * (pts.length - 1);
  const i = Math.min(Math.floor(seg), pts.length - 2);
  const f = seg - i;
  return [pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f];
};
const RIBS = [262, 288, 314, 340, 366, 392];
const NEURONS: Pt[] = [[395, 690], [650, 640], [810, 800], [520, 870], [300, 900], [690, 1020], [460, 1090]];
const SYNAPSES: [number, number][] = [[0, 1], [1, 2], [0, 3], [1, 3], [3, 4], [3, 5], [2, 5], [4, 6], [5, 6]];

const RedCell: React.FC<{ x: number; y: number; r: number; tilt: number; rot: number }> = ({ x, y, r, tilt, rot }) => (
  <g transform={`translate(${x} ${y}) rotate(${rot}) scale(1 ${tilt})`}>
    <circle r={r} fill="#B81E28" />
    <circle r={r * 0.86} fill="#E8434C" />
    <circle r={r * 0.5} fill="#A81A24" />
  </g>
);

// What the lens shows: clearly on or clearly off, and never an empty lens.
const inLens = (w: Record<string, any>) => {
  const top = Math.max(w.red ?? 0, w.bacteria ?? 0, w.neurons ?? 0);
  const on = (v?: number) => (top > 0 && (v ?? 0) / top >= 0.5 ? 1 : 0);
  return { red: on(w.red), bacteria: on(w.bacteria), neurons: on(w.neurons) };
};

export const HumanBody: React.FC<WorldProps> = ({ beats, index, into, frame }) => {
  const prev = (index > 0 ? beats[index - 1]?.world : { ...beats[0]?.world, focus: "whole" }) ?? {};
  const next = beats[index]?.world ?? {};
  const p = inOut(interpolate(into, [0, 30], [0, 1], clamp));
  const num = (k: string, d = 0) => (prev[k] ?? d) + ((next[k] ?? d) - (prev[k] ?? d)) * p;
  const a = CAM[String(prev.focus ?? "whole")] ?? CAM.whole;
  const b = CAM[String(next.focus ?? "whole")] ?? CAM.whole;
  const z = a.z + (b.z - a.z) * p;
  const cx = a.x + (b.x - a.x) * p;
  const cy = a.y + (b.y - a.y) * p;
  // The lens is either open or shut: half a lens only looks like a mistake.
  // An empty lens is a blank red disc, so a lens only opens when something is set to be inside it.
  const lensOf = (w: Record<string, any>) => (Math.round(w.lens ?? 0) && (w.red || w.bacteria || w.neurons) ? 1 : 0);
  const lens = lensOf(prev) + (lensOf(next) - lensOf(prev)) * p;
  const flow = num("flow", 0.6);
  const [ca, cb] = [inLens(prev), inLens(next)];
  const red = ca.red + (cb.red - ca.red) * p;
  const bacteria = ca.bacteria + (cb.bacteria - ca.bacteria) * p;
  const neurons = ca.neurons + (cb.neurons - ca.neurons) * p;
  const focus = String(next.focus ?? "whole");
  const lit = (id: string) => (focus === "whole" || focus === "blood" ? 0.7 : focus === id ? 1 : 0.3);
  const beat = 1 + Math.sin(frame / 7) * 0.06 * (0.4 + (focus === "heart" ? 0.8 : 0));
  const breath = 1 + Math.sin(frame / 34) * 0.05;
  const sway = Math.sin(frame / 90) * 1.2;
  const callout = next.callout as { label?: string; sub?: string } | undefined;
  const calloutIn = interpolate(into, [10, 24], [0, 1], clamp);
  const LX = 540;
  const LY = 880;
  // A big number sits above the world on some beats, so the lens makes room for it.
  const roomy = (i: number) => (beats[i]?.stat ? 262 : 330);
  const LR = (roomy(Math.max(index - 1, 0)) + (roomy(index) - roomy(Math.max(index - 1, 0))) * p) * lens;

  return (
    <div style={{ position: "absolute", inset: 0 }}>
      <svg width={1080} height={1920} style={{ position: "absolute", left: 0, top: 0 }}>
        <defs>
          <radialGradient id="stage" cx="50%" cy="46%" r="55%"><stop offset="0%" stopColor="#163A4A" stopOpacity="0.85" /><stop offset="100%" stopColor="#0E0F0B" stopOpacity="0" /></radialGradient>
          <linearGradient id="skinFill" x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stopColor="#12384A" /><stop offset="100%" stopColor="#0A1F2B" /></linearGradient>
          <radialGradient id="organ"><stop offset="0%" stopColor="#FFB08A" /><stop offset="100%" stopColor="#E0442E" /></radialGradient>
          <radialGradient id="lung"><stop offset="0%" stopColor="#F7B9C4" /><stop offset="100%" stopColor="#B85A73" /></radialGradient>
          <radialGradient id="brain"><stop offset="0%" stopColor="#FFD2D8" /><stop offset="100%" stopColor="#C4687F" /></radialGradient>
          <radialGradient id="stomach" cx="40%" cy="35%"><stop offset="0%" stopColor="#F2B48C" /><stop offset="100%" stopColor="#C4693F" /></radialGradient>
          <radialGradient id="lensRed" cx="40%" cy="35%" r="80%"><stop offset="0%" stopColor="#5B1A20" /><stop offset="100%" stopColor="#1C0709" /></radialGradient>
          <radialGradient id="lensGut" cx="40%" cy="35%" r="80%"><stop offset="0%" stopColor="#123F3A" /><stop offset="100%" stopColor="#051513" /></radialGradient>
          <radialGradient id="lensNerve" cx="40%" cy="35%" r="80%"><stop offset="0%" stopColor="#14306B" /><stop offset="100%" stopColor="#050B1E" /></radialGradient>
          <filter id="bglow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="9" /></filter>
          <clipPath id="lensClip"><circle cx={LX} cy={LY} r={Math.max(LR, 0.1)} /></clipPath>
        </defs>
        <rect x={0} y={300} width={1080} height={1200} fill="url(#stage)" />
        {Array.from({ length: 50 }).map((_, i) => {
          const y = 380 + ((random(`y${i}`) * 1000 - frame * (0.2 + random(`s${i}`) * 0.5)) % 1000 + 1000) % 1000;
          return <circle key={i} cx={random(`x${i}`) * 1080} cy={y} r={1 + random(`r${i}`) * 2.4} fill="#9AD4FF" opacity={0.1 + random(`o${i}`) * 0.25} />;
        })}

        <g transform={`translate(${540 + sway} 880) scale(${z}) translate(${-cx} ${-cy})`} opacity={1 - lens * 0.72}>
          {/* The figure: soft outer glow, then one smooth glassy body */}
          <g filter="url(#bglow)" opacity={0.6}>
            <ellipse cx={300} cy={100} rx={64} ry={80} fill="#4FB7E8" />
            <path d={SILHOUETTE} fill="#4FB7E8" />
          </g>
          <path d={SILHOUETTE} fill="url(#skinFill)" stroke="#BFEAFF" strokeOpacity={0.8} strokeWidth={2.5} strokeLinejoin="round" />
          <ellipse cx={300} cy={100} rx={62} ry={78} fill="#12384A" stroke="#BFEAFF" strokeOpacity={0.8} strokeWidth={2.5} />
          <rect x={272} y={160} width={56} height={24} fill="#12384A" />

          {focus === "muscle" ? ARMS_LEGS.map(([s, e, w], i) => (
            <line key={i} x1={s[0]} y1={s[1]} x2={e[0]} y2={e[1]} stroke="#D9534A" strokeWidth={w * (0.92 + Math.sin(frame / 15) * 0.06)} strokeLinecap="round" opacity={0.92} />
          )) : null}
          {focus === "bone" ? (
            <g stroke="#F4EFE0" strokeLinecap="round" fill="none">
              {ARMS_LEGS.map(([s, e], i) => <line key={i} x1={s[0]} y1={s[1]} x2={e[0]} y2={e[1]} strokeWidth={13} />)}
              {ARMS_LEGS.flatMap(([s, e]) => [s, e]).map(([x, y], i) => <circle key={i} cx={x} cy={y} r={11} fill="#F4EFE0" stroke="none" />)}
              <path d="M300,170 L300,570" strokeWidth={15} strokeDasharray="15 7" strokeLinecap="butt" />
              {RIBS.map((y, i) => <path key={y} d={`M300,${y - 14} Q${206 + i * 5},${y - 16} ${216 + i * 5},${y + 22} M300,${y - 14} Q${394 - i * 5},${y - 16} ${384 - i * 5},${y + 22}`} strokeWidth={7} />)}
              <path d="M208,262 Q300,232 392,262" strokeWidth={10} />
              <path d="M236,620 Q236,552 300,570 Q364,552 364,620 Q300,650 236,620 Z" strokeWidth={12} />
              <ellipse cx={300} cy={92} rx={50} ry={60} strokeWidth={9} />
              <circle cx={280} cy={98} r={11} fill="#F4EFE0" stroke="none" opacity={0.35} /><circle cx={320} cy={98} r={11} fill="#F4EFE0" stroke="none" opacity={0.35} />
            </g>
          ) : (
            <>
              {/* Brain */}
              <g opacity={lit("brain")}>
                <ellipse cx={300} cy={76} rx={50} ry={40} fill="url(#brain)" />
                <path d="M300,38 L300,114" stroke="#9C4A62" strokeWidth={2.5} />
                {[-32, -16, 16, 32].map((dx, i) => <path key={i} d={`M${300 + dx},${48 + (i % 2) * 5} q10,14 -3,26 q-8,12 4,24`} fill="none" stroke="#9C4A62" strokeWidth={2.5} />)}
              </g>
              <g opacity={focus === "eyes" ? 1 : 0.35}>
                <ellipse cx={276} cy={128} rx={11} ry={7} fill="#EAF6FF" /><ellipse cx={324} cy={128} rx={11} ry={7} fill="#EAF6FF" />
                <circle cx={276} cy={128} r={4.5} fill="#123" /><circle cx={324} cy={128} r={4.5} fill="#123" />
              </g>
              {/* Lungs breathe, heart beats */}
              <g opacity={lit("lungs")} transform={`translate(300 310) scale(${breath}) translate(-300 -310)`}>
                <path d="M286,245 C232,255 214,335 226,392 C254,400 286,376 286,335 Z" fill="url(#lung)" />
                <path d="M314,245 C368,255 386,335 374,392 C346,400 314,376 314,335 Z" fill="url(#lung)" />
              </g>
              <g opacity={Math.min(1, lit("heart") + 0.3)} transform={`translate(318 305) scale(${beat}) translate(-318 -305)`}>
                <path d="M318,342 C278,312 282,272 306,274 C316,275 318,284 318,288 C318,284 322,275 332,274 C356,272 358,312 318,342 Z" fill="url(#organ)" />
              </g>
              {/* Stomach and a coil of intestines */}
              <g opacity={lit("gut")}>
                <path d="M268,408 C290,396 318,404 338,398 C352,394 362,410 352,428 C342,450 300,462 276,450 C258,440 256,416 268,408 Z" fill="url(#stomach)" />
                <path d="M244,482 L356,482 C376,482 376,510 356,510 L244,510 C224,510 224,538 244,538 L356,538 C376,538 376,566 356,566 L262,566" fill="none" stroke="#D98A5E" strokeWidth={15} strokeLinecap="round" strokeLinejoin="round" />
              </g>
              {/* Blood */}
              {VESSELS.map((v, i) => <path key={i} d={line(v)} fill="none" stroke="#E0442E" strokeOpacity={focus === "blood" ? 0.85 : 0.42} strokeWidth={4} strokeLinejoin="round" />)}
              {VESSELS.map((pts, v) => Array.from({ length: 9 }).map((_, i) => {
                const t = ((frame * 0.006 * (0.4 + flow) + i / 9 + v * 0.13) % 1);
                const [x, y] = along(pts, t);
                return <circle key={`${v}-${i}`} cx={x} cy={y} r={4.5} fill="#FF7A6B" opacity={flow} />;
              }))}
            </>
          )}
        </g>

        {/* Microscope lens: its glass takes the colour of what's inside */}
        {lens > 0.01 ? (
          <g>
            <circle cx={LX} cy={LY} r={LR + 14} fill="none" stroke="#BFEAFF" strokeOpacity={0.35} strokeWidth={20} />
            <circle cx={LX} cy={LY} r={LR} fill={neurons > 0.5 ? "url(#lensNerve)" : bacteria > 0.5 && red < 0.5 ? "url(#lensGut)" : "url(#lensRed)"} />
            <g clipPath="url(#lensClip)">
              {red > 0.01 ? Array.from({ length: 36 }).map((_, i) => {
                const x = 170 + ((((i % 6) * 125 + random(`rx${i}`) * 90 + frame * (0.5 + random(`rs${i}`) * 0.5)) % 760) + 760) % 760;
                const y = 545 + (Math.floor(i / 6) * 118 + random(`ry${i}`) * 70) + Math.sin(frame / 30 + i) * 8;
                return <g key={i} opacity={red}><RedCell x={x} y={y} r={46 + random(`rr${i}`) * 10} tilt={0.55 + random(`rt${i}`) * 0.45} rot={random(`ro${i}`) * 180 + frame * 0.25} /></g>;
              }) : null}
              {bacteria > 0.01 ? Array.from({ length: 34 }).map((_, i) => {
                const x = 190 + (((i % 6) * 118 + random(`bx${i}`) * 90 - frame * (0.4 + random(`bs${i}`) * 0.5)) % 720 + 720) % 720;
                const y = 560 + Math.floor(i / 6) * 118 + random(`by${i}`) * 80 + Math.sin(frame / 22 + i) * 10;
                return (
                  <g key={i} opacity={bacteria} transform={`rotate(${random(`br${i}`) * 180 + frame * 0.5} ${x} ${y})`}>
                    <rect x={x - 21} y={y - 8} width={42} height={16} rx={8} fill="#7CE08A" stroke="#C9F7D0" strokeWidth={2} />
                    <path d={`M${x + 21},${y} q12,-7 20,0 t18,0`} fill="none" stroke="#7CE08A" strokeWidth={2.5} />
                  </g>
                );
              }) : null}
              {neurons > 0.01 ? (
                <g opacity={neurons}>
                  {SYNAPSES.map(([s, e], i) => {
                    const [x1, y1] = NEURONS[s];
                    const [x2, y2] = NEURONS[e];
                    const mx = (x1 + x2) / 2 + (i % 2 ? 40 : -40);
                    const my = (y1 + y2) / 2 + (i % 2 ? -30 : 30);
                    const t = ((frame * 0.02 + i * 0.37) % 1);
                    const u = 1 - t;
                    return (
                      <g key={i}>
                        <path d={`M${x1},${y1} Q${mx},${my} ${x2},${y2}`} fill="none" stroke="#7FB8FF" strokeOpacity={0.65} strokeWidth={4} />
                        <circle cx={u * u * x1 + 2 * u * t * mx + t * t * x2} cy={u * u * y1 + 2 * u * t * my + t * t * y2} r={8} fill="#FFF3B0" />
                      </g>
                    );
                  })}
                  {NEURONS.map(([x, y], i) => {
                    const pulse = (Math.sin(frame / 10 + i) + 1) / 2;
                    return (
                      <g key={i}>
                        {[0, 1, 2, 3].map((k) => {
                          const ang = random(`na${i}${k}`) * Math.PI * 2;
                          return <path key={k} d={`M${x},${y} q${Math.cos(ang) * 30 + 12},${Math.sin(ang) * 30} ${Math.cos(ang) * 62},${Math.sin(ang) * 62}`} fill="none" stroke="#9AD4FF" strokeOpacity={0.6} strokeWidth={3} />;
                        })}
                        <circle cx={x} cy={y} r={34} fill="#9AD4FF" opacity={0.2 + pulse * 0.2} />
                        <circle cx={x} cy={y} r={17} fill="#CFEFFF" />
                      </g>
                    );
                  })}
                </g>
              ) : null}
            </g>
          </g>
        ) : null}
      </svg>
      {callout?.label ? (
        <div style={{ position: "absolute", left: 84, right: 84, top: 990, display: "flex", justifyContent: "center", opacity: calloutIn, transform: `translateY(${(1 - calloutIn) * 18}px)` }}>
          <div style={{ background: "rgba(10,14,16,0.92)", border: `2px solid ${colors.accent}`, borderRadius: 16, padding: "12px 24px", textAlign: "center" }}>
            <div style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: 44, lineHeight: 1.05, color: colors.ink }}>{callout.label}</div>
            {callout.sub ? <div style={{ fontFamily: fonts.mono, fontSize: 28, color: colors.accent, marginTop: 6 }}>{callout.sub}</div> : null}
          </div>
        </div>
      ) : null}
    </div>
  );
};
