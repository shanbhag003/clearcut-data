// The set kit: a small isometric 3D toolkit for sets written per reel (video/src/sets/).
// A set is a detailed scene built for one topic, seen from above at an angle like a model on a table, that
// changes on every beat: things get built, fill up, light up, break or move, and the camera glides between them.
//
// World units: x to the right-back, y to the left-back, z up. The camera looks at (x, y, z) with a zoom
// (pixels per unit) and a yaw (degrees) to orbit. Everything is drawn back to front: use `iso.sort`.
import React from "react";
import { interpolate } from "remotion";

export type Cam = { x: number; y: number; z?: number; zoom: number; yaw?: number; cx?: number; cy?: number };
type P3 = [number, number, number];
type P2 = [number, number];

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
export const ease = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
export const easeOut = (t: number) => 1 - Math.pow(1 - Math.min(1, Math.max(0, t)), 3);
/** 0 to 1 over [from, to] frames, clamped and eased: `grow(into, 0, 30)`. */
export const grow = (frame: number, from: number, to: number) => easeOut(interpolate(frame, [from, to], [0, 1], clamp));

/** Lighten (k > 0) or darken (k < 0) a #rrggbb colour. */
export const shade = (hex: string, k: number) => {
  const n = parseInt(hex.replace("#", ""), 16);
  const f = (c: number) => Math.round(Math.min(255, Math.max(0, k >= 0 ? c + (255 - c) * k : c * (1 + k))));
  const r = f((n >> 16) & 255);
  const g = f((n >> 8) & 255);
  const b = f(n & 255);
  return `#${((1 << 24) + (r << 16) + (g << 8) + b).toString(16).slice(1)}`;
};
export const mix = (a: string, b: string, t: number) => {
  const pa = parseInt(a.replace("#", ""), 16);
  const pb = parseInt(b.replace("#", ""), 16);
  const ch = (s: number) => Math.round(((pa >> s) & 255) + (((pb >> s) & 255) - ((pa >> s) & 255)) * t);
  return `#${((1 << 24) + (ch(16) << 8 * 2) + (ch(8) << 8) + ch(0)).toString(16).slice(1)}`;
};

/** The camera for this moment: it glides from the previous beat's camera to this beat's over `glide` frames. */
export const beatCam = (cams: Cam[], index: number, into: number, glide = 34): Cam => {
  const a = cams[Math.max(0, index - 1)] ?? cams[0];
  const b = cams[index] ?? cams[cams.length - 1];
  const t = index === 0 ? 1 : ease(interpolate(into, [0, glide], [0, 1], clamp));
  const l = (u: number, v: number) => u + (v - u) * t;
  return { x: l(a.x, b.x), y: l(a.y, b.y), z: l(a.z ?? 0, b.z ?? 0), zoom: l(a.zoom, b.zoom), yaw: l(a.yaw ?? 0, b.yaw ?? 0),
    cx: l(a.cx ?? 540, b.cx ?? 540), cy: l(a.cy ?? 900, b.cy ?? 900) };
};

/** The model's extent in world units: everything you draw sits inside it. */
export type Bounds = { x0: number; x1: number; y0: number; y1: number; z1?: number };
/** Where the model may appear on screen: under a two-line headline, above the captions. */
export const SCENE = { left: 40, right: 1040, top: 500, bottom: 1240 };

/** A camera that frames the whole model inside the scene area (between the headline and the captions), from
 * this yaw. Use it for wide shots, and for the first and last beat. `margin` < 1 leaves breathing room. */
export const fitCam = (b: Bounds, yaw = 0, margin = 0.9): Cam => {
  const probe = makeIso({ x: 0, y: 0, zoom: 1, yaw, cx: 0, cy: 0 });
  const corners = [b.x0, b.x1].flatMap((x) => [b.y0, b.y1].flatMap((y) => [0, b.z1 ?? 2].map((z) => probe.p(x, y, z))));
  const xs = corners.map((c) => c[0]);
  const ys = corners.map((c) => c[1]);
  const [w, h] = [Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)];
  const zoom = Math.min((SCENE.right - SCENE.left) / w, (SCENE.bottom - SCENE.top) / h) * margin;
  const mx = (Math.max(...xs) + Math.min(...xs)) / 2;
  const my = (Math.max(...ys) + Math.min(...ys)) / 2;
  return { x: 0, y: 0, zoom, yaw, cx: (SCENE.left + SCENE.right) / 2 - mx * zoom, cy: (SCENE.top + SCENE.bottom) / 2 - my * zoom };
};

/** How far a thing that appears at beat `at` has come: 0 before that beat, easing to 1 during it, 1 after. */
export const since = (index: number, into: number, at: number, dur = 30) => (index > at ? 1 : index < at ? 0 : grow(into, 4, 4 + dur));
/** The reverse, for things that go away at beat `at`. */
export const until = (index: number, into: number, at: number, dur = 24) => 1 - since(index, into, at, dur);

export type Iso = ReturnType<typeof makeIso>;

export const makeIso = (cam: Cam) => {
  const yaw = ((cam.yaw ?? 0) * Math.PI) / 180;
  const cx = cam.cx ?? 540;
  const cy = cam.cy ?? 900;
  const C = Math.cos(Math.PI / 6);
  const S = Math.sin(Math.PI / 6);
  const rot = (x: number, y: number): P2 => {
    const dx = x - cam.x;
    const dy = y - cam.y;
    return [dx * Math.cos(yaw) - dy * Math.sin(yaw), dx * Math.sin(yaw) + dy * Math.cos(yaw)];
  };
  const p = (x: number, y: number, z = 0): P2 => {
    const [rx, ry] = rot(x, y);
    return [cx + (rx - ry) * C * cam.zoom, cy + ((rx + ry) * S - (z - (cam.z ?? 0))) * cam.zoom];
  };
  /** Back-to-front order: bigger is nearer the viewer. */
  const depth = (x: number, y: number, z = 0) => {
    const [rx, ry] = rot(x, y);
    return rx + ry + z * 0.01;
  };
  const pts = (list: P3[]) => list.map(([x, y, z]) => p(x, y, z).map((v) => v.toFixed(1)).join(",")).join(" ");
  // Light comes from the upper left of the screen.
  const lightOf = (nx: number, ny: number) => {
    const [rx, ry] = [nx * Math.cos(yaw) - ny * Math.sin(yaw), nx * Math.sin(yaw) + ny * Math.cos(yaw)];
    return rx > 0 && ry <= 0 ? -0.12 : ry > 0 && rx <= 0 ? -0.34 : rx + ry > 0 ? -0.42 : 0.06;
  };
  const faceVisible = (face: P3[]) => {
    const s = face.map(([x, y, z]) => p(x, y, z));
    let a = 0;
    for (let i = 0; i < s.length; i++) {
      const [x1, y1] = s[i];
      const [x2, y2] = s[(i + 1) % s.length];
      a += x1 * y2 - x2 * y1;
    }
    return a > 0;
  };

  /** A flat shape on the ground (or at height z): land, a road, a field. */
  const ground = (outline: P2[], z: number, fill: string, opts: { stroke?: string; opacity?: number; key?: string } = {}) => (
    <polygon key={opts.key} points={pts(outline.map(([x, y]) => [x, y, z] as P3))} fill={fill} stroke={opts.stroke ?? "none"} strokeWidth={1.5}
      opacity={opts.opacity ?? 1} />
  );

  /** Any footprint pulled up into a solid: a building, a wall segment, a hill block. h can animate from 0. */
  const prism = (o: { base: P2[]; z?: number; h: number; color: string; top?: string; key?: string; opacity?: number; edge?: string }) => {
    const z0 = o.z ?? 0;
    const z1 = z0 + Math.max(0.001, o.h);
    const sides: { d: number; el: React.ReactNode }[] = [];
    o.base.forEach(([x1, y1], i) => {
      const [x2, y2] = o.base[(i + 1) % o.base.length];
      const face: P3[] = [[x1, y1, z0], [x2, y2, z0], [x2, y2, z1], [x1, y1, z1]];
      if (!faceVisible(face)) return;
      const nx = y2 - y1;
      const ny = -(x2 - x1);
      sides.push({ d: depth((x1 + x2) / 2, (y1 + y2) / 2), el: <polygon key={i} points={pts(face)} fill={shade(o.color, lightOf(nx, ny))} stroke={o.edge ?? "rgba(0,0,0,0.25)"} strokeWidth={1} /> });
    });
    return (
      <g key={o.key} opacity={o.opacity ?? 1}>
        {sides.sort((a, b) => a.d - b.d).map((s) => s.el)}
        <polygon points={pts(o.base.map(([x, y]) => [x, y, z1] as P3))} fill={o.top ?? shade(o.color, 0.18)} stroke={o.edge ?? "rgba(0,0,0,0.2)"} strokeWidth={1} />
      </g>
    );
  };

  /** A box: x, y is its back corner, w along x, d along y, h up. */
  const box = (o: { x: number; y: number; z?: number; w: number; d: number; h: number; color: string; top?: string; key?: string; opacity?: number; edge?: string }) =>
    prism({ base: [[o.x, o.y], [o.x + o.w, o.y], [o.x + o.w, o.y + o.d], [o.x, o.y + o.d]], z: o.z, h: o.h, color: o.color, top: o.top, key: o.key, opacity: o.opacity, edge: o.edge });

  /** The board the whole scene sits on, with a thick edge, like a model on a table. */
  const slab = (o: { x: number; y: number; w: number; d: number; h?: number; color: string; key?: string }) =>
    box({ x: o.x, y: o.y, z: -(o.h ?? 1.2), w: o.w, d: o.d, h: o.h ?? 1.2, color: shade(o.color, -0.35), top: o.color, key: o.key, edge: "rgba(255,255,255,0.08)" });

  /** A house: a box with a pitched roof, ridge along x (or along y with `turn`). */
  const house = (o: { x: number; y: number; z?: number; w: number; d: number; h: number; roof?: number; color: string; roofColor?: string; turn?: boolean; key?: string; opacity?: number }) => {
    const z0 = (o.z ?? 0) + o.h;
    const r = o.roof ?? Math.min(o.w, o.d) * 0.5;
    const rc = o.roofColor ?? "#8C4A36";
    const [x0, y0, x1, y1] = [o.x, o.y, o.x + o.w, o.y + o.d];
    const faces: P3[][] = o.turn
      ? [[[x0, y0, z0], [x1, y0, z0], [(x0 + x1) / 2, y0, z0 + r]], [[x0, y1, z0], [x1, y1, z0], [(x0 + x1) / 2, y1, z0 + r]],
        [[x0, y0, z0], [x0, y1, z0], [(x0 + x1) / 2, y1, z0 + r], [(x0 + x1) / 2, y0, z0 + r]], [[x1, y0, z0], [x1, y1, z0], [(x0 + x1) / 2, y1, z0 + r], [(x0 + x1) / 2, y0, z0 + r]]]
      : [[[x0, y0, z0], [x0, y1, z0], [x0, (y0 + y1) / 2, z0 + r]], [[x1, y0, z0], [x1, y1, z0], [x1, (y0 + y1) / 2, z0 + r]],
        [[x0, y0, z0], [x1, y0, z0], [x1, (y0 + y1) / 2, z0 + r], [x0, (y0 + y1) / 2, z0 + r]], [[x0, y1, z0], [x1, y1, z0], [x1, (y0 + y1) / 2, z0 + r], [x0, (y0 + y1) / 2, z0 + r]]];
    const drawn = faces.map((f) => ({ f, d: depth(f.reduce((a, q) => a + q[0], 0) / f.length, f.reduce((a, q) => a + q[1], 0) / f.length) }))
      .sort((a, b) => a.d - b.d);
    return (
      <g key={o.key} opacity={o.opacity ?? 1}>
        {box({ x: o.x, y: o.y, z: o.z, w: o.w, d: o.d, h: o.h, color: o.color })}
        {drawn.map(({ f }, i) => <polygon key={i} points={pts(f)} fill={f.length === 3 ? shade(o.color, -0.15) : shade(rc, i % 2 ? -0.2 : 0.08)} stroke="rgba(0,0,0,0.25)" strokeWidth={1} />)}
      </g>
    );
  };

  /** An upright cylinder (a tower, a tank, a tree trunk); n sides. */
  const cylinder = (o: { x: number; y: number; z?: number; r: number; h: number; color: string; top?: string; n?: number; key?: string; opacity?: number }) => {
    const n = o.n ?? 18;
    const base: P2[] = Array.from({ length: n }, (_, i) => [o.x + Math.cos((i / n) * Math.PI * 2) * o.r, o.y + Math.sin((i / n) * Math.PI * 2) * o.r]);
    return prism({ base, z: o.z, h: o.h, color: o.color, top: o.top, key: o.key, opacity: o.opacity, edge: "none" });
  };

  /** A ball resting at (x, y, z): shaded, so it reads as round. */
  const ball = (o: { x: number; y: number; z?: number; r: number; color: string; key?: string; opacity?: number }) => {
    const [sx, sy] = p(o.x, o.y, (o.z ?? 0) + o.r);
    const R = o.r * cam.zoom;
    const id = `ball-${o.key ?? `${o.x}-${o.y}`}`.replace(/\W/g, "");
    return (
      <g key={o.key} opacity={o.opacity ?? 1}>
        <defs><radialGradient id={id} cx="35%" cy="30%" r="75%"><stop offset="0%" stopColor={shade(o.color, 0.35)} /><stop offset="100%" stopColor={shade(o.color, -0.45)} /></radialGradient></defs>
        <ellipse cx={p(o.x, o.y, o.z ?? 0)[0]} cy={p(o.x, o.y, o.z ?? 0)[1]} rx={R * 0.9} ry={R * 0.45} fill="#000" opacity={0.25} />
        <circle cx={sx} cy={sy} r={R} fill={`url(#${id})`} />
      </g>
    );
  };

  /** A tree: trunk plus a round crown. */
  const tree = (o: { x: number; y: number; z?: number; s?: number; color?: string; key?: string }) => {
    const s = o.s ?? 1;
    return (
      <g key={o.key}>
        {cylinder({ x: o.x, y: o.y, z: o.z, r: 0.12 * s, h: 0.6 * s, color: "#6B4A2E", n: 6 })}
        {ball({ x: o.x, y: o.y, z: (o.z ?? 0) + 0.45 * s, r: 0.5 * s, color: o.color ?? "#3F7A4A", key: `${o.key ?? `${o.x}${o.y}`}c` })}
      </g>
    );
  };

  /** Water with moving glints. */
  const water = (outline: P2[], z: number, frame: number, o: { color?: string; key?: string; opacity?: number } = {}) => {
    const color = o.color ?? "#1E4E7A";
    const xs = outline.map((q) => q[0]);
    const ys = outline.map((q) => q[1]);
    const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
    const id = `wclip-${o.key ?? "w"}`;
    return (
      <g key={o.key} opacity={o.opacity ?? 1}>
        <defs><clipPath id={id}><polygon points={pts(outline.map(([x, y]) => [x, y, z] as P3))} /></clipPath></defs>
        <polygon points={pts(outline.map(([x, y]) => [x, y, z] as P3))} fill={color} />
        <g clipPath={`url(#${id})`}>
          {Array.from({ length: 18 }).map((_, i) => {
            const gx = x0 + ((i * 0.618 * (x1 - x0) + frame * 0.03) % (x1 - x0 || 1));
            const gy = y0 + ((i * 0.382 * (y1 - y0)) % (y1 - y0 || 1));
            const [a, b] = [p(gx, gy, z), p(gx + 0.8, gy, z)];
            return <line key={i} x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]} stroke="#BFE3FF" strokeOpacity={0.25 + 0.2 * Math.sin(frame / 10 + i)} strokeWidth={2} strokeLinecap="round" />;
          })}
        </g>
      </g>
    );
  };

  /** A line through 3D points that draws itself as `progress` goes 0 to 1 (a route, a wire, a flow, an orbit). */
  const path = (points: P3[], o: { color: string; width?: number; progress?: number; dash?: string; glow?: boolean; key?: string; opacity?: number }) => {
    const s = points.map(([x, y, z]) => p(x, y, z));
    const lens = s.slice(1).map(([x, y], i) => Math.hypot(x - s[i][0], y - s[i][1]));
    const total = lens.reduce((a, b) => a + b, 0) || 1;
    let left = total * (o.progress ?? 1);
    const keep: P2[] = [s[0]];
    for (let i = 0; i < lens.length && left > 0; i++) {
      const f = Math.min(1, left / (lens[i] || 1));
      keep.push([s[i][0] + (s[i + 1][0] - s[i][0]) * f, s[i][1] + (s[i + 1][1] - s[i][1]) * f]);
      left -= lens[i];
    }
    const d = "M" + keep.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" L");
    return (
      <g key={o.key} opacity={o.opacity ?? 1}>
        {o.glow ? <path d={d} fill="none" stroke={o.color} strokeWidth={(o.width ?? 4) * 3.5} strokeOpacity={0.18} strokeLinecap="round" strokeLinejoin="round" /> : null}
        <path d={d} fill="none" stroke={o.color} strokeWidth={o.width ?? 4} strokeDasharray={o.dash} strokeLinecap="round" strokeLinejoin="round" />
      </g>
    );
  };

  /** A soft glow at a point (a light, heat, a signal). Pulse it with frame. */
  const glow = (o: { x: number; y: number; z?: number; r: number; color: string; opacity?: number; key?: string }) => {
    const [sx, sy] = p(o.x, o.y, o.z ?? 0);
    const id = `glow-${o.key ?? `${o.x}${o.y}`}`.replace(/\W/g, "");
    return (
      <g key={o.key}>
        <defs><radialGradient id={id}><stop offset="0%" stopColor={o.color} stopOpacity={0.9} /><stop offset="100%" stopColor={o.color} stopOpacity={0} /></radialGradient></defs>
        <circle cx={sx} cy={sy} r={o.r * cam.zoom} fill={`url(#${id})`} opacity={o.opacity ?? 1} />
      </g>
    );
  };

  /** A label pinned to a spot: a dot on the spot, a short leader, and a dark rounded tag (the reference's "Moat 1739").
   * Words only: numbers on screen come from the beat's stat or shot, never from the set. */
  const label = (o: { x: number; y: number; z?: number; text: string; sub?: string; side?: "left" | "right"; accent?: string; opacity?: number; key?: string }) => {
    const [sx, sy] = p(o.x, o.y, o.z ?? 0);
    const right = (o.side ?? "right") === "right";
    const w = Math.max(o.text.length * 21, (o.sub ?? "").length * 15) + 40;
    const lx = right ? sx + 46 : sx - 46 - w;
    const ly = sy - 74;
    const accent = o.accent ?? "#FFC145";
    return (
      <g key={o.key} opacity={o.opacity ?? 1}>
        <circle cx={sx} cy={sy} r={14} fill={accent} opacity={0.25} />
        <circle cx={sx} cy={sy} r={7} fill={accent} />
        <path d={`M${sx},${sy} L${right ? lx : lx + w},${ly + 26}`} stroke={accent} strokeWidth={2.5} />
        <rect x={lx} y={ly} width={w} height={o.sub ? 78 : 52} rx={14} fill="rgba(12,13,10,0.92)" stroke={accent} strokeWidth={2} />
        <text x={lx + 20} y={ly + 36} fill="#F3EEE3" fontFamily="Space Grotesk, Inter, sans-serif" fontWeight={700} fontSize={32}>{o.text}</text>
        {o.sub ? <text x={lx + 20} y={ly + 66} fill={accent} fontFamily="JetBrains Mono, monospace" fontSize={22} letterSpacing={1}>{o.sub.toUpperCase()}</text> : null}
      </g>
    );
  };

  /** Draw a list back to front: give each item its anchor point. */
  const sort = (items: { x: number; y: number; z?: number; el: React.ReactNode }[]) =>
    items.map((it) => ({ d: depth(it.x, it.y, it.z ?? 0), el: it.el })).sort((a, b) => a.d - b.d).map((it, i) => <React.Fragment key={i}>{it.el}</React.Fragment>);

  return { p, depth, ground, prism, box, house, slab, cylinder, ball, tree, water, path, glow, label, sort, zoom: cam.zoom };
};

/** The SVG every set draws into: full frame, with a soft table-top vignette under the scene. The model fades out
 * above the scene area and below it, so it can never sit behind the headline or the captions. */
export const Stage: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <svg width={1080} height={1920} style={{ position: "absolute", left: 0, top: 0 }}>
    <defs>
      <radialGradient id="stageFloor" cx="50%" cy="47%" r="52%"><stop offset="0%" stopColor="#1C2430" stopOpacity="0.9" /><stop offset="100%" stopColor="#0E0F0B" stopOpacity="0" /></radialGradient>
      <linearGradient id="stageFade" x1="0" x2="0" y1="0" y2="1920" gradientUnits="userSpaceOnUse">
        <stop offset={(SCENE.top - 90) / 1920} stopColor="#fff" stopOpacity="0" /><stop offset={(SCENE.top - 10) / 1920} stopColor="#fff" stopOpacity="1" />
        <stop offset={(SCENE.bottom + 20) / 1920} stopColor="#fff" stopOpacity="1" /><stop offset={(SCENE.bottom + 110) / 1920} stopColor="#fff" stopOpacity="0" />
      </linearGradient>
      <mask id="stageMask" maskUnits="userSpaceOnUse" x="0" y="0" width="1080" height="1920"><rect x="0" y="0" width="1080" height="1920" fill="url(#stageFade)" /></mask>
    </defs>
    <rect x={0} y={300} width={1080} height={1250} fill="url(#stageFloor)" />
    <g mask="url(#stageMask)">{children}</g>
  </svg>
);
