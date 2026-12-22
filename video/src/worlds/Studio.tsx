// A plain backdrop for reels whose subject has no shared world (a company): soft moving light, a faint grid and
// slow dust, so the cards, charts and numbers on top carry the story. Used when a reel's own 3D set isn't available.
import React from "react";
import { interpolate, random } from "remotion";
import type { WorldProps } from "./index";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

export const Studio: React.FC<WorldProps> = ({ index, into, frame }) => {
  // the light drifts to a new spot on every beat, so each cut feels like a camera move
  const spot = (i: number) => [300 + random(`sx${i}`) * 480, 560 + random(`sy${i}`) * 560];
  const [ax, ay] = spot(Math.max(0, index - 1));
  const [bx, by] = spot(index);
  const p = interpolate(into, [0, 30], [0, 1], clamp);
  const x = ax + (bx - ax) * p + Math.sin(frame / 90) * 40;
  const y = ay + (by - ay) * p + Math.cos(frame / 110) * 30;
  const shift = (frame * 0.4) % 90;
  return (
    <div style={{ position: "absolute", inset: 0, background: "#0E0F0B", overflow: "hidden" }}>
      <div style={{ position: "absolute", left: x - 700, top: y - 700, width: 1400, height: 1400,
        background: "radial-gradient(circle, rgba(76,214,138,0.16) 0%, rgba(76,214,138,0.05) 38%, rgba(0,0,0,0) 68%)" }} />
      <div style={{ position: "absolute", left: 1080 - x - 500, top: 1900 - y - 300, width: 1000, height: 1000,
        background: "radial-gradient(circle, rgba(255,196,110,0.08) 0%, rgba(0,0,0,0) 65%)" }} />
      <svg width={1080} height={1920} style={{ position: "absolute", inset: 0, opacity: 0.22 }}>
        {Array.from({ length: 14 }).map((_, i) => (
          <line key={`v${i}`} x1={i * 90 - shift} y1={300} x2={i * 90 - shift} y2={1560} stroke="#2A3A30" strokeWidth={1.5} />
        ))}
        {Array.from({ length: 15 }).map((_, i) => (
          <line key={`h${i}`} x1={0} y1={300 + i * 90} x2={1080} y2={300 + i * 90} stroke="#2A3A30" strokeWidth={1.5} />
        ))}
        {Array.from({ length: 50 }).map((_, i) => {
          const px = random(`dx${i}`) * 1080;
          const py = 300 + ((random(`dy${i}`) * 1260 - frame * (0.3 + random(`ds${i}`) * 0.5)) % 1260 + 1260) % 1260;
          return <circle key={i} cx={px} cy={py} r={1.5 + random(`dr${i}`) * 2.5} fill="#CFE9D8" opacity={0.5} />;
        })}
      </svg>
    </div>
  );
};
