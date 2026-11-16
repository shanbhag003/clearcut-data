// An example set, written by hand: a river valley where a dam is built, the lake fills and the town lights up.
// The set designer is shown this file to learn the kit and the standard: a detailed little world, something new
// happening on every beat, the camera gliding between beats, labels pinned to exact spots, words only.
import React from "react";
import { random } from "remotion";
import type { WorldProps } from "../worlds";
import { beatCam, type Bounds, type Cam, fitCam, grow, makeIso, mix, shade, since, Stage, until } from "./kit";

// The model's extent: a 20 x 20 board, nothing taller than the dam.
const BOUNDS: Bounds = { x0: 0, x1: 20, y0: 0, y1: 20, z1: 3 };
const WIDE = fitCam(BOUNDS, -8);
// One camera per beat (beats run 0..n-1; extra beats reuse the last camera).
const CAMS: Cam[] = [
  WIDE, // 0: the whole valley
  { x: 10, y: 7, zoom: 58, yaw: 0 }, // 1: close on the river where the dam will go
  { x: 9, y: 9, zoom: 46, yaw: 10 }, // 2: the dam rises
  { x: 12, y: 13, zoom: 40, yaw: 18 }, // 3: the lake fills behind it
  { x: 6, y: 6, zoom: 64, yaw: 4 }, // 4: the town at night
  WIDE, // 5: back to the opening shot
];

const HOUSES = Array.from({ length: 22 }, (_, i) => ({
  x: 2 + random(`hx${i}`) * 6, y: 1.5 + random(`hy${i}`) * 5, w: 0.6 + random(`hw${i}`) * 0.5, h: 0.5 + random(`hh${i}`) * 0.9,
}));
const TREES = Array.from({ length: 34 }, (_, i) => ({ x: 12 + random(`tx${i}`) * 7, y: 1 + random(`ty${i}`) * 7, s: 0.6 + random(`ts${i}`) * 0.5 }));

export const Example: React.FC<WorldProps> = ({ beats, index, into, frame }) => {
  const iso = makeIso(beatCam(CAMS, Math.min(index, CAMS.length - 1), into));
  const dam = since(index, into, 2, 40); // the wall rises during beat 2
  const lake = since(index, into, 3, 60); // the water fills during beat 3
  const night = since(index, into, 4, 30); // the lights come on during beat 4
  const water = mix("#1E4E7A", "#163A5E", lake);
  const items: { x: number; y: number; z?: number; el: React.ReactNode }[] = [];
  HOUSES.forEach((h, i) =>
    items.push({ x: h.x, y: h.y, el: (
      <g key={`h${i}`}>
        {iso.house({ x: h.x, y: h.y, w: h.w, d: h.w * 1.3, h: h.h, color: "#C9B79C", turn: i % 2 === 0 })}
        {night > 0 ? iso.glow({ x: h.x + h.w / 2, y: h.y + h.w / 2, z: h.h, r: 0.8, color: "#FFC145", opacity: night * (0.6 + 0.3 * Math.sin(frame / 9 + i)) }) : null}
      </g>
    ) }));
  TREES.forEach((t, i) => items.push({ x: t.x, y: t.y, el: iso.tree({ x: t.x, y: t.y, s: t.s, key: `t${i}` }) }));
  items.push({ x: 10, y: 10, el: iso.box({ x: 9.6, y: 8, w: 0.8, d: 4.4, h: 2.4 * dam, color: "#9AA3AD", key: "dam" }) });
  return (
    <Stage>
      {iso.slab({ x: 0, y: 0, w: 20, d: 20, color: mix("#2E4A34", "#1A2620", night) })}
      {/* the river, then the lake that grows behind the dam */}
      {iso.water([[9, 0], [11, 0], [11, 20], [9, 20]], 0.02, frame, { color: water, key: "river" })}
      {lake > 0 ? iso.water([[10.4, 8], [19.8, 8 - 2 * lake], [19.8, 12.4 + 6 * lake], [10.4, 12.4]], 0.04 + lake * 1.6, frame, { color: water, key: "lake" }) : null}
      {iso.sort(items)}
      {iso.label({ x: 10, y: 10, z: 2.4 * dam + 0.2, text: "The dam", sub: "Built here", opacity: dam * until(index, into, 4) })}
      {iso.label({ x: 15, y: 10, z: 1.6 * lake, text: "New lake", side: "left", accent: "#7CC6FF", opacity: grow(into, 30, 44) * (index === 3 ? 1 : 0) })}
      {night > 0 ? <rect x={0} y={0} width={1080} height={1920} fill="#05070C" opacity={night * 0.35} /> : null}
      {iso.label({ x: 5, y: 4, z: 1.4, text: "Town", sub: "Lights on", accent: shade("#FFC145", 0.1), opacity: night })}
    </Stage>
  );
};
