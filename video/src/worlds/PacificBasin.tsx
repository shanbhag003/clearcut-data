// The Pacific as a tilted 3D slab: real coastlines, a heat bubble that slides across, trade winds that
// fade, a cold tongue that follows, and pillars that rise for each super El Nino. Each beat's `world`
// sets where things should be; everything glides there, so the reel feels like one continuous shot.
import React from "react";
import { interpolate, spring, useVideoConfig } from "remotion";
import { colors, fonts } from "../theme";
import type { WorldProps } from "./index";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const W = 1040;
const H = 560;
const CAMS: Record<string, { fx: number; fy: number; z: number; rz: number }> = {
  wide: { fx: 520, fy: 280, z: 0.86, rz: -24 },
  center: { fx: 560, fy: 280, z: 1.1, rz: -20 },
  west: { fx: 340, fy: 300, z: 1.3, rz: -14 },
  east: { fx: 800, fy: 290, z: 1.3, rz: -30 },
  india: { fx: 130, fy: 200, z: 1.6, rz: -10 },
  reef: { fx: 370, fy: 400, z: 1.6, rz: -16 },
  pillars: { fx: 610, fy: 330, z: 1.0, rz: -26 },
};
type State = { warm: number; heat: number; cool: number; winds: number; pillars: number };
const DEFAULT: State = { warm: 0, heat: 0.3, cool: 0, winds: 1, pillars: 0 };

const stateOf = (w: any): State => ({ ...DEFAULT, ...(w ?? {}) });
const ease = (p: number) => 1 - Math.pow(1 - p, 3);

export const PacificBasin: React.FC<WorldProps> = ({ beats, index, into, frame, data }) => {
  const { fps } = useVideoConfig();
  const p = ease(interpolate(into, [0, 26], [0, 1], clamp));
  const prev = stateOf(beats[Math.max(0, index - 1)]?.world);
  const next = stateOf(beats[index]?.world);
  const mix = (k: keyof State) => prev[k] + (next[k] - prev[k]) * p;
  const warm = mix("warm");
  const heat = mix("heat");
  const cool = mix("cool");
  const winds = mix("winds");
  const pillars = mix("pillars");
  const camA = CAMS[String(beats[Math.max(0, index - 1)]?.world?.cam ?? "wide")] ?? CAMS.wide;
  const camB = CAMS[String(beats[index]?.world?.cam ?? "wide")] ?? CAMS.wide;
  const cam = {
    fx: camA.fx + (camB.fx - camA.fx) * p,
    fy: camA.fy + (camB.fy - camA.fy) * p,
    z: camA.z + (camB.z - camA.z) * p,
    rz: camA.rz + (camB.rz - camA.rz) * p + Math.sin(frame / 110) * 1.6,
  };
  const tilt = 56;
  const unspin = `rotateZ(${-cam.rz}deg) rotateX(${-tilt}deg)`; // billboards face the camera

  const heatX = 250 + (800 - 250) * warm; // the bubble slides from the western pool to South America
  const pins: { id: string; x: number; y: number; label: string; sub?: string }[] = data.pins ?? [];
  const activePins: string[] = (beats[index]?.world?.pins as string[]) ?? [];
  const towers: { label: string; value: number; x: number; y: number }[] = data.pillars ?? [];
  const pulse = 1 + Math.sin(frame / 14) * 0.03;

  return (
    <div style={{ position: "absolute", left: 0, right: 0, top: 560, height: 800, perspective: 1700, perspectiveOrigin: "50% 40%" }}>
      <div style={{ position: "absolute", left: 540, top: 380, width: 0, height: 0, transformStyle: "preserve-3d",
        transform: `rotateX(${tilt}deg) rotateZ(${cam.rz}deg) scale(${cam.z}) translate(${-cam.fx}px, ${-cam.fy}px)` }}>
        {/* The slab's thickness */}
        <div style={{ position: "absolute", left: 0, top: H, width: W, height: 70, background: "linear-gradient(180deg,#2b4250,#0a0f12)", borderTop: "2px solid rgba(243,238,227,0.35)", transformOrigin: "top", transform: "rotateX(-90deg)" }} />
        <div style={{ position: "absolute", left: W, top: 0, width: 70, height: H, background: "linear-gradient(90deg,#20323d,#0a0f12)", transformOrigin: "left", transform: "rotateY(90deg)" }} />
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute", left: 0, top: 0, borderRadius: 6, boxShadow: "0 0 0 2px rgba(243,238,227,0.25)" }}>
          <defs>
            <radialGradient id="heat"><stop offset="0%" stopColor="#FFE08A" /><stop offset="35%" stopColor="#FF8A4C" /><stop offset="70%" stopColor="#E0442E" stopOpacity="0.55" /><stop offset="100%" stopColor="#E0442E" stopOpacity="0" /></radialGradient>
            <radialGradient id="cold"><stop offset="0%" stopColor="#D6F4FF" /><stop offset="45%" stopColor="#5DB8FF" stopOpacity="0.75" /><stop offset="100%" stopColor="#5DB8FF" stopOpacity="0" /></radialGradient>
            <filter id="soft"><feGaussianBlur stdDeviation="9" /></filter>
            <clipPath id="sea"><rect width={W} height={H} /></clipPath>
          </defs>
          <rect width={W} height={H} fill="#0c1a22" />
          {Array.from({ length: 13 }).map((_, i) => <line key={`v${i}`} x1={(i * W) / 12} y1={0} x2={(i * W) / 12} y2={H} stroke="#5DB8FF" strokeOpacity={0.09} />)}
          {Array.from({ length: 7 }).map((_, i) => <line key={`h${i}`} x1={0} y1={(i * H) / 6} x2={W} y2={(i * H) / 6} stroke="#5DB8FF" strokeOpacity={0.09} />)}
          <g clipPath="url(#sea)">
            {/* The warm pool that's always in the west, and the bubble that leaves it */}
            <ellipse cx={250} cy={H / 2 + 10} rx={170} ry={95} fill="url(#heat)" opacity={0.5 * (1 - warm) + 0.1} filter="url(#soft)" />
            <ellipse cx={heatX} cy={H / 2 + 6} rx={(130 + 230 * heat) * pulse} ry={(55 + 45 * heat) * pulse} fill="url(#heat)" opacity={0.25 + 0.75 * heat} filter="url(#soft)" />
            {[0, 1, 2].map((i) => {
              const t = ((frame + i * 30) % 90) / 90;
              return <ellipse key={i} cx={heatX} cy={H / 2 + 6} rx={(90 + 220 * t) * (0.5 + heat)} ry={(36 + 80 * t) * (0.5 + heat)} fill="none" stroke="#FFD08A" strokeOpacity={(1 - t) * 0.5 * heat} strokeWidth={2} />;
            })}
            <ellipse cx={760} cy={H / 2 + 8} rx={260} ry={60} fill="url(#cold)" opacity={cool} filter="url(#soft)" />
            {(data.land ?? []).map((d: string, i: number) => (
              <path key={i} d={d} fill="#05090c" opacity={0.55} transform="translate(5 7)" />
            ))}
            {/* Equator, and trade winds blowing west along it */}
            <line x1={0} y1={H / 2} x2={W} y2={H / 2} stroke={colors.ink} strokeOpacity={0.3} strokeDasharray="4 8" />
            {[0, 1, 2, 3, 4, 5].map((i) => {
              const x = W - (((frame * 2.2 + i * 150) % 800) + 120);
              return (
                <g key={i} opacity={winds * 0.85} transform={`translate(${x} ${H / 2 - 44 + (i % 3) * 40})`}>
                  <path d="M60 0 L6 0 M18 -9 L6 0 L18 9" stroke={colors.ink} strokeWidth={3} fill="none" strokeLinecap="round" />
                </g>
              );
            })}
          </g>
        </svg>

        {/* Land stands a little proud of the sea, so the slab reads as a model */}
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute", left: 0, top: 0, transform: "translateZ(7px)" }}>
          <clipPath id="landclip"><rect width={W} height={H} /></clipPath>
          <g clipPath="url(#landclip)">
            {(data.land ?? []).map((d: string, i: number) => (
              <path key={i} d={d} fill="#3a3d31" stroke="rgba(243,238,227,0.7)" strokeWidth={1.3} />
            ))}
          </g>
        </svg>

        {/* Pillars: one for each event, standing up out of the sea */}
        {towers.map((t, i) => {
          const show = interpolate(pillars, [i, i + 1], [0, 1], clamp);
          if (show <= 0) return null;
          const grow = spring({ frame: Math.round(show * 26), fps, config: { damping: 12 } }) * show;
          const h = t.value * 74 * grow;
          const last = i === towers.length - 1;
          const c = last ? colors.false : "#FF8A4C";
          return (
            <div key={t.label} style={{ position: "absolute", left: t.x, top: t.y, transformStyle: "preserve-3d" }}>
              <div style={{ position: "absolute", left: -24, top: -48, width: 48, height: 48, background: c, opacity: 0.35 }} />
              <div style={{ position: "absolute", left: -24, bottom: 0, width: 48, height: h, background: `linear-gradient(0deg, ${c}, #FFE08A)`, transformOrigin: "bottom", transform: "rotateX(-90deg)" }} />
              <div style={{ position: "absolute", left: 24, bottom: 0, width: 48, height: h, background: c, filter: "brightness(0.7)", transformOrigin: "bottom left", transform: "rotateX(-90deg) rotateY(90deg)" }} />
              <div style={{ position: "absolute", left: -90, top: -30, width: 180, textAlign: "center", opacity: beats[index]?.stat ? 0 : grow,
                transform: `translateZ(${h + 46}px) ${unspin}`, transformOrigin: "bottom center" }}>
                <div style={{ fontFamily: fonts.mono, fontWeight: 700, fontSize: 30, color: colors.ink, textShadow: "0 2px 10px #000" }}>{t.label}</div>
                <div style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: 40, color: "#FFE08A", textShadow: "0 2px 10px #000" }}>+{t.value.toFixed(1)}°</div>
              </div>
            </div>
          );
        })}

        {/* Pins: places that feel it */}
        {pins.filter((x) => activePins.includes(x.id)).map((x) => {
          const s = spring({ frame: into - 8, fps, config: { damping: 13 } });
          return (
            <div key={x.id} style={{ position: "absolute", left: x.x, top: x.y, transformStyle: "preserve-3d" }}>
              <div style={{ position: "absolute", left: -9, top: -9, width: 18, height: 18, borderRadius: 9, background: colors.accent, boxShadow: `0 0 0 ${6 * s}px rgba(255,138,76,0.3)` }} />
              <div style={{ position: "absolute", left: 14, top: -60, opacity: s, transform: `translateZ(30px) ${unspin} scale(${(0.7 + 0.3 * s) / cam.z})`, transformOrigin: "left bottom",
                background: "rgba(14,15,11,0.92)", border: `2px solid ${colors.faint}`, borderRadius: 14, padding: "10px 16px", whiteSpace: "nowrap" }}>
                <div style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: 32, color: colors.ink }}>{x.label}</div>
                {x.sub ? <div style={{ fontFamily: fonts.mono, fontSize: 24, color: colors.accent }}>{x.sub}</div> : null}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
