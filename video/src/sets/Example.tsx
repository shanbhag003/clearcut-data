// An example set, written by hand: a river valley where a dam is built, the lake fills, the power station hums and
// the town lights up. The set designer is shown this file to learn the kit and the standard: a dense little world
// (a town of streets and towers, hills, trees, lamps, people), something new happening on every beat, the camera
// gliding between beats, labels pinned to exact spots, words only.
import React from "react";
import type { WorldProps } from "../worlds";
import { beatCam, type Bounds, type Cam, fitCam, grow, makeIso, mix, shade, since, Stage, until } from "./kit";

const BOUNDS: Bounds = { x0: 0, x1: 22, y0: 0, y1: 22, z1: 4 };
const WIDE = fitCam(BOUNDS, -8);
// One camera per beat. Close-ups keep the wide camera's cx/cy and zoom in on a spot.
const CAMS: Cam[] = [
  WIDE, // 0: the whole valley
  { x: 12, y: 9, zoom: WIDE.zoom * 2.1, yaw: -2, cx: 540, cy: 880 }, // 1: the river where the dam will go
  { x: 12, y: 10, zoom: WIDE.zoom * 1.7, yaw: 8, cx: 540, cy: 900 }, // 2: the dam rises, people cross it
  { x: 16, y: 13, zoom: WIDE.zoom * 1.4, yaw: 16, cx: 540, cy: 900 }, // 3: the lake fills behind it
  { x: 6, y: 6, zoom: WIDE.zoom * 2.0, yaw: 2, cx: 540, cy: 900 }, // 4: the town lights up
  WIDE, // 5: back to the opening shot, so the reel loops
];

export const Example: React.FC<WorldProps> = ({ index, into, frame }) => {
  const iso = makeIso(beatCam(CAMS, Math.min(index, CAMS.length - 1), into));
  const dam = since(index, into, 2, 40); // the wall rises during beat 2
  const lake = since(index, into, 3, 60); // the water fills during beat 3
  const night = since(index, into, 4, 30); // dusk falls and the lights come on during beat 4
  const water = mix("#1E4E7A", "#163A5E", lake);
  const ground = mix("#2F4B36", "#1B2A22", night);
  const items: { x: number; y: number; z?: number; el: React.ReactNode }[] = [];

  // The town: a grid of streets, mostly houses, some towers whose windows light up at dusk.
  items.push(...iso.city({ x: 1, y: 1, w: 8, d: 8, seed: "town", tall: 0.22, lit: 0.15 + 0.7 * night, skip: (x, y) => x > 4 && x < 6.2 && y > 4 && y < 6.2 }));
  // The square in the middle of town, with lamps and people.
  [[4.6, 4.6], [6.2, 4.6], [4.6, 6.2], [6.2, 6.2]].forEach(([x, y], i) => items.push({ x, y, el: iso.lamp({ x, y, on: night, key: `lamp${i}` }) }));
  iso.scatter(8, { x: 4.8, y: 4.8, w: 1.4, d: 1.4 }, "folk", 0.3).forEach(([x, y], i) =>
    items.push({ x, y, el: iso.figure({ x: x + Math.sin(frame / 40 + i) * 0.15, y, key: `f${i}` }) }));
  // Hills and a forest on the far bank.
  items.push({ x: 18, y: 3, el: iso.hill({ x: 18, y: 3, r: 2.6, h: 2.6, key: "hillA" }) });
  items.push({ x: 20, y: 7, el: iso.hill({ x: 20, y: 7, r: 1.8, h: 1.8, color: "#476F4E", key: "hillB" }) });
  iso.scatter(40, { x: 13.5, y: 1, w: 8, d: 7 }, "trees", 0.7).forEach(([x, y], i) => items.push({ x, y, el: iso.tree({ x, y, s: 0.6 + (i % 5) * 0.08, key: `t${i}` }) }));
  // The dam, with people walking along its top once it is built, and the power station below it.
  items.push({ x: 12, y: 10, el: iso.box({ x: 11.6, y: 8, w: 0.9, d: 4.6, h: 2.6 * dam, color: "#9AA3AD", key: "dam" }) });
  [0, 1, 2].forEach((i) => {
    const t = ((frame / 160 + i / 3) % 1) * 4.2;
    items.push({ x: 12, y: 8.2 + t, z: 2.6, el: iso.figure({ x: 12.05, y: 8.2 + t, z: 2.6 * dam, s: 0.9, opacity: dam, key: `walker${i}` }) });
  });
  items.push({ x: 10, y: 13.5, el: iso.tower({ x: 9.4, y: 13, w: 1.4, d: 1.2, h: 1.4, color: "#7E8794", lit: lake, key: "plant" }) });

  return (
    <Stage>
      {iso.slab({ x: 0, y: 0, w: 22, d: 22, color: ground })}
      {/* roads first, so everything stands on them */}
      {iso.ground([[0.6, 4.95], [9.4, 4.95], [9.4, 5.85], [0.6, 5.85]], 0.01, "#3A3A36")}
      {iso.ground([[4.95, 0.6], [5.85, 0.6], [5.85, 9.4], [4.95, 9.4]], 0.01, "#3A3A36")}
      {iso.water([[11, 0], [13, 0], [13, 22], [11, 22]], 0.02, frame, { color: water, key: "river" })}
      {lake > 0 ? iso.water([[12.5, 8], [21.6, 8 - 3 * lake], [21.6, 12.6 + 7 * lake], [12.5, 12.6]], 0.04 + lake * 1.8, frame, { color: water, key: "lake" }) : null}
      {/* the power line from the station to town lights up as the lake fills */}
      {iso.path([[10, 13.6, 1.5], [8, 11, 1.2], [6, 7.5, 1], [5.4, 5.4, 1]], { color: "#FFC145", width: 4, progress: lake, glow: true })}
      {iso.sort(items)}
      {night > 0 ? <rect x={0} y={0} width={1080} height={1920} fill="#05070C" opacity={night * 0.3} /> : null}
      {iso.label({ x: 12, y: 10, z: 2.6 * dam + 0.2, text: "The dam", sub: "Built here", opacity: dam * until(index, into, 4) })}
      {iso.label({ x: 17, y: 11, z: 1.8 * lake, text: "New lake", side: "left", accent: "#7CC6FF", opacity: grow(into, 30, 44) * (index === 3 ? 1 : 0) })}
      {iso.label({ x: 5.4, y: 5.4, z: 1.2, text: "Town", sub: "Lights on", accent: shade("#FFC145", 0.1), opacity: night * (index === 4 ? 1 : 0) })}
    </Stage>
  );
};
