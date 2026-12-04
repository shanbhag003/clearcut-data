// The set kit: a small isometric 3D toolkit for sets written per reel (video/src/sets/).
// A set is a detailed scene built for one topic, seen from above at an angle like a model on a table, that
// changes on every beat: things get built, fill up, light up, break or move, and the camera glides between them.
//
// World units: x to the right-back, y to the left-back, z up. The camera looks at (x, y, z) with a zoom
// (pixels per unit) and a yaw (degrees) to orbit. Everything is drawn back to front: use `iso.sort`.
import React from "react";
import { interpolate, random, useCurrentFrame } from "remotion";
import { Human, humanAt, type Organ } from "./human";
import { PlanetFace } from "../worlds/planets";
import { RealEarth } from "../worlds/RealEarth";
import { fonts } from "../theme";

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
export const SCENE = { left: 40, right: 1040, top: 490, bottom: 1290 };

/** A camera that frames the whole model inside the scene area (between the headline and the captions), from
 * this yaw. Use it for wide shots, and for the first and last beat. `margin` < 1 leaves breathing room. */
export const fitCam = (b: Bounds, yaw = 0, margin = 0.97): Cam => {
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

/** Where a label's tag goes: on the asked-for side of its pin if it fits, else the other side, and never off screen.
 * The width is measured generously (the reel's bold font is wide), so a long name never runs past the edge. */
const placeLabel = (sx: number, text: string, sub?: string, side?: "left" | "right") => {
  const w = Math.min(1080 - 48, Math.max(text.length * 22.5, (sub ?? "").length * 15.5) + 48);
  const fitsRight = sx + 46 + w <= 1080 - 24;
  const fitsLeft = sx - 46 - w >= 24;
  const right = (side ?? "right") === "right" ? fitsRight || !fitsLeft : !(fitsLeft || !fitsRight);
  const lx = Math.min(1080 - 24 - w, Math.max(24, right ? sx + 46 : sx - 46 - w));
  return { right, w, lx };
};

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
  type Windows = { lit?: number; seed?: string; color?: string; size?: number };
  /** Rows of windows on one wall; `lit` of them glow (0 = dark, 1 = all lit). */
  const windowsOn = (face: P3[], h: number, w: Windows, base: string, key: string) => {
    const [a, b] = [face[0], face[1]];
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
    const size = w.size ?? 0.42;
    const cols = Math.max(1, Math.floor(len / size));
    const rows = Math.max(1, Math.floor(h / (size * 1.25)));
    const out: React.ReactNode[] = [];
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const u0 = (c + 0.25) / cols;
        const u1 = (c + 0.75) / cols;
        const v0 = a[2] + (r + 0.3) * (h / rows);
        const v1 = a[2] + (r + 0.75) * (h / rows);
        const at = (u: number, z: number): P3 => [a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, z];
        const on = random(`${w.seed ?? key}${r}-${c}`) < (w.lit ?? 0.6);
        out.push(<polygon key={`${key}w${r}-${c}`} points={pts([at(u0, v0), at(u1, v0), at(u1, v1), at(u0, v1)])}
          fill={on ? w.color ?? "#FFD27A" : shade(base, -0.55)} opacity={on ? 0.95 : 0.7} />);
      }
    }
    return out;
  };

  const prism = (o: { base: P2[]; z?: number; h: number; color: string; top?: string; key?: string; opacity?: number; edge?: string;
    windows?: Windows; shadow?: boolean }) => {
    const z0 = o.z ?? 0;
    const z1 = z0 + Math.max(0.001, o.h);
    const sides: { d: number; el: React.ReactNode }[] = [];
    o.base.forEach(([x1, y1], i) => {
      const [x2, y2] = o.base[(i + 1) % o.base.length];
      const face: P3[] = [[x1, y1, z0], [x2, y2, z0], [x2, y2, z1], [x1, y1, z1]];
      if (!faceVisible(face)) return;
      const nx = y2 - y1;
      const ny = -(x2 - x1);
      const fill = shade(o.color, lightOf(nx, ny));
      sides.push({ d: depth((x1 + x2) / 2, (y1 + y2) / 2), el: (
        <g key={i}>
          <polygon points={pts(face)} fill={fill} stroke={o.edge ?? "rgba(0,0,0,0.25)"} strokeWidth={1} />
          {o.windows && o.h > 0.5 ? windowsOn(face, o.h, o.windows, fill, `${o.key ?? "p"}${i}`) : null}
        </g>
      ) });
    });
    // A soft shadow falls to the lower right of anything standing on the ground.
    const shadow = (o.shadow ?? true) && z0 <= 0.05 && o.h > 0.15
      ? <polygon points={pts(o.base.map(([x, y]) => [x + o.h * 0.45, y - o.h * 0.1, z0 + 0.01] as P3))} fill="#000" opacity={0.22} /> : null;
    const top = o.base.map(([x, y]) => [x, y, z1] as P3);
    return (
      <g key={o.key} opacity={o.opacity ?? 1}>
        {shadow}
        {sides.sort((a, b) => a.d - b.d).map((s) => s.el)}
        <polygon points={pts(top)} fill={o.top ?? shade(o.color, 0.18)} stroke={o.edge ?? "rgba(0,0,0,0.2)"} strokeWidth={1} />
        {/* a thin lit rim along the top, so solids read crisply against a dark board */}
        <polygon points={pts(top)} fill="none" stroke="#FFFFFF" strokeOpacity={0.14} strokeWidth={1.2} />
      </g>
    );
  };

  /** A box: x, y is its back corner, w along x, d along y, h up. */
  const box = (o: { x: number; y: number; z?: number; w: number; d: number; h: number; color: string; top?: string; key?: string; opacity?: number; edge?: string;
    windows?: Windows; shadow?: boolean }) =>
    prism({ base: [[o.x, o.y], [o.x + o.w, o.y], [o.x + o.w, o.y + o.d], [o.x, o.y + o.d]], z: o.z, h: o.h, color: o.color, top: o.top, key: o.key,
      opacity: o.opacity, edge: o.edge, windows: o.windows, shadow: o.shadow });

  /** The board the whole scene sits on, with a thick edge, like a model on a table. */
  const slab = (o: { x: number; y: number; w: number; d: number; h?: number; color: string; key?: string }) =>
    box({ x: o.x, y: o.y, z: -(o.h ?? 1.2), w: o.w, d: o.d, h: o.h ?? 1.2, color: shade(o.color, -0.35), top: o.color, key: o.key, edge: "rgba(255,255,255,0.08)", shadow: false });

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
    const { right, w, lx } = placeLabel(sx, o.text, o.sub, o.side)
    const ly = sy - 74;
    const accent = o.accent ?? "#FFC145";
    return (
      <g key={o.key} opacity={o.opacity ?? 1}>
        <circle cx={sx} cy={sy} r={14} fill={accent} opacity={0.25} />
        <circle cx={sx} cy={sy} r={7} fill={accent} />
        <path d={`M${sx},${sy} L${right ? lx : lx + w},${ly + 26}`} stroke={accent} strokeWidth={2.5} />
        <rect x={lx} y={ly} width={w} height={o.sub ? 78 : 52} rx={14} fill="rgba(12,13,10,0.92)" stroke={accent} strokeWidth={2} />
        <text x={lx + 20} y={ly + 36} fill="#F3EEE3" fontFamily={fonts.display} fontWeight={700} fontSize={32}>{o.text}</text>
        {o.sub ? <text x={lx + 20} y={ly + 66} fill={accent} fontFamily={fonts.mono} fontSize={22} letterSpacing={1}>{o.sub.toUpperCase()}</text> : null}
      </g>
    );
  };

  /** A tall building with lit windows and a roof cap: towers, labs, offices, hospitals. */
  const tower = (o: { x: number; y: number; z?: number; w: number; d: number; h: number; color: string; lit?: number; seed?: string; cap?: string; key?: string; opacity?: number }) => (
    <g key={o.key} opacity={o.opacity ?? 1}>
      {box({ x: o.x, y: o.y, z: o.z, w: o.w, d: o.d, h: o.h, color: o.color, windows: { lit: o.lit ?? 0.6, seed: o.seed ?? o.key }, key: `${o.key}b` })}
      {box({ x: o.x + o.w * 0.15, y: o.y + o.d * 0.15, z: (o.z ?? 0) + o.h, w: o.w * 0.7, d: o.d * 0.7, h: 0.18, color: o.cap ?? shade(o.color, -0.2), shadow: false, key: `${o.key}c` })}
    </g>
  );

  /** A whole neighbourhood: a grid of blocks with streets between, each lot a house or a tower. Returns items for
   * `sort` (spread it into your list), so it mixes correctly with everything else. */
  const city = (o: { x: number; y: number; w: number; d: number; seed: string; lot?: number; street?: number; tall?: number; lit?: number;
    colors?: string[]; roofColor?: string; height?: number; skip?: (x: number, y: number) => boolean }) => {
    const lot = o.lot ?? 1.1;
    const street = o.street ?? 0.35;
    const colors = o.colors ?? ["#C9B79C", "#B8A28A", "#D6C7AE", "#A99582"];
    const items: { x: number; y: number; el: React.ReactNode }[] = [];
    for (let gx = o.x; gx + lot <= o.x + o.w + 1e-6; gx += lot + street) {
      for (let gy = o.y; gy + lot <= o.y + o.d + 1e-6; gy += lot + street) {
        if (o.skip?.(gx, gy)) continue;
        const r = random(`${o.seed}${gx.toFixed(2)}-${gy.toFixed(2)}`);
        const color = colors[Math.floor(r * 97) % colors.length];
        const k = `${o.seed}${gx.toFixed(1)}-${gy.toFixed(1)}`;
        const el = r < (o.tall ?? 0.2)
          ? tower({ x: gx + 0.08, y: gy + 0.08, w: lot - 0.16, d: lot - 0.16, h: (o.height ?? 1) * (1.6 + r * 2.4), color, lit: o.lit, key: k })
          : house({ x: gx + 0.1, y: gy + 0.12, w: lot - 0.2, d: lot - 0.3, h: (o.height ?? 1) * (0.45 + r * 0.5), color, roofColor: o.roofColor, turn: r > 0.55, key: k });
        items.push({ x: gx + lot / 2, y: gy + lot / 2, el });
      }
    }
    return items;
  };

  /** A tiny person (a body and a head), for scale and life. Animate x/y to make them walk. */
  const figure = (o: { x: number; y: number; z?: number; color?: string; s?: number; key?: string; opacity?: number }) => {
    const s = o.s ?? 1;
    return (
      <g key={o.key} opacity={o.opacity ?? 1}>
        {cylinder({ x: o.x, y: o.y, z: o.z, r: 0.09 * s, h: 0.32 * s, color: o.color ?? "#E8E1D3", n: 8 })}
        {ball({ x: o.x, y: o.y, z: (o.z ?? 0) + 0.32 * s, r: 0.08 * s, color: "#F1D6B8", key: `${o.key ?? `${o.x}${o.y}`}hd` })}
      </g>
    );
  };

  /** A hill or mountain: stacked tiers, darker at the bottom. */
  const hill = (o: { x: number; y: number; r: number; h: number; color?: string; tiers?: number; key?: string }) => {
    const n = o.tiers ?? 4;
    const c = o.color ?? "#3E6B47";
    return (
      <g key={o.key}>
        {Array.from({ length: n }, (_, i) => cylinder({ x: o.x, y: o.y, z: (o.h / n) * i, r: o.r * (1 - i / (n + 0.6)), h: o.h / n, color: shade(c, i * 0.07), n: 14, key: `${o.key}t${i}` }))}
      </g>
    );
  };

  /** A street lamp with a warm glow; `on` 0 to 1. */
  const lamp = (o: { x: number; y: number; z?: number; on?: number; key?: string }) => (
    <g key={o.key}>
      {cylinder({ x: o.x, y: o.y, z: o.z, r: 0.04, h: 0.9, color: "#3A3F48", n: 6 })}
      {glow({ x: o.x, y: o.y, z: (o.z ?? 0) + 0.95, r: 0.7, color: "#FFC86B", opacity: o.on ?? 1, key: `${o.key}g` })}
    </g>
  );

  /** A low fence or wall along a line of points. */
  const fence = (points: P2[], o: { h?: number; color?: string; z?: number; key?: string } = {}) => (
    <g key={o.key}>
      {points.slice(1).map(([x2, y2], i) => {
        const [x1, y1] = points[i];
        const len = Math.hypot(x2 - x1, y2 - y1) || 1;
        const [nx, ny] = [(-(y2 - y1) / len) * 0.06, ((x2 - x1) / len) * 0.06];
        return <React.Fragment key={i}>{prism({ base: [[x1 - nx, y1 - ny], [x2 - nx, y2 - ny], [x2 + nx, y2 + ny], [x1 + nx, y1 + ny]], z: o.z, h: o.h ?? 0.3, color: o.color ?? "#8A7A66", shadow: false })}</React.Fragment>;
      })}
    </g>
  );

  /** Scatter: n positions inside a rectangle, deterministic, with a little minimum spacing. */
  const scatter = (n: number, area: { x: number; y: number; w: number; d: number }, seed: string, gap = 0.5): P2[] => {
    const out: P2[] = [];
    for (let i = 0; out.length < n && i < n * 12; i++) {
      const q: P2 = [area.x + random(`${seed}x${i}`) * area.w, area.y + random(`${seed}y${i}`) * area.d];
      if (out.every(([x, y]) => Math.hypot(x - q[0], y - q[1]) >= gap)) out.push(q);
    }
    return out;
  };

  /** A rounded solid (an organ, a head, a cloud, a body part): an ellipsoid with radii rx (along x), ry (along y),
   * rz (up), resting with its bottom at z. `glow` 0 to 1 makes it light up from inside. */
  const ellipsoid = (o: { x: number; y: number; z?: number; rx: number; ry: number; rz: number; color: string; glow?: number; key?: string; opacity?: number; shadow?: boolean }) => {
    const zc = (o.z ?? 0) + o.rz;
    const [sx, sy] = p(o.x, o.y, zc);
    const hx = Math.hypot(o.rx, o.ry) * C * cam.zoom;
    const hy = Math.hypot((o.rx + o.ry) * 0.5 * S, o.rz) * cam.zoom;
    const id = `ell-${o.key ?? `${o.x}-${o.y}-${o.z ?? 0}`}`.replace(/\W/g, "");
    const lit = o.glow ?? 0;
    const [gx, gy] = p(o.x, o.y, o.z ?? 0);
    return (
      <g key={o.key} opacity={o.opacity ?? 1}>
        <defs>
          <radialGradient id={id} cx="36%" cy="30%" r="80%">
            <stop offset="0%" stopColor={shade(o.color, 0.45 + lit * 0.3)} />
            <stop offset="55%" stopColor={shade(o.color, lit * 0.2)} />
            <stop offset="100%" stopColor={shade(o.color, -0.5 + lit * 0.3)} />
          </radialGradient>
        </defs>
        {(o.shadow ?? (o.z ?? 0) <= 0.05) ? <ellipse cx={gx + hx * 0.25} cy={gy} rx={hx * 0.95} ry={hx * 0.42} fill="#000" opacity={0.22} /> : null}
        {lit > 0.01 ? <ellipse cx={sx} cy={sy} rx={hx * 1.5} ry={hy * 1.5} fill={o.color} opacity={0.25 * lit} /> : null}
        <ellipse cx={sx} cy={sy} rx={hx} ry={hy} fill={`url(#${id})`} stroke="rgba(0,0,0,0.25)" strokeWidth={1} />
      </g>
    );
  };

  /** A round tube through 3D points: a nerve, a pipe, a vein, a cable. It draws itself with `progress`, and
   * `pulse` (0 to 1, e.g. (frame % 60) / 60) sends a bright signal along it. */
  const tube = (points: P3[], o: { color: string; width?: number; progress?: number; pulse?: number; key?: string; opacity?: number }) => {
    const w = (o.width ?? 0.12) * cam.zoom;
    const s2 = points.map(([x, y, z]) => p(x, y, z));
    const lens = s2.slice(1).map(([x, y], i) => Math.hypot(x - s2[i][0], y - s2[i][1]));
    const total = lens.reduce((a, b) => a + b, 0) || 1;
    const at = (t: number): P2 => {
      let left = total * Math.min(1, Math.max(0, t));
      for (let i = 0; i < lens.length; i++) {
        if (left <= lens[i]) {
          const f = left / (lens[i] || 1);
          return [s2[i][0] + (s2[i + 1][0] - s2[i][0]) * f, s2[i][1] + (s2[i + 1][1] - s2[i][1]) * f];
        }
        left -= lens[i];
      }
      return s2[s2.length - 1];
    };
    const n = 40;
    const prog = o.progress ?? 1;
    const d = "M" + Array.from({ length: n + 1 }, (_, i) => at((i / n) * prog).map((v) => v.toFixed(1)).join(",")).join(" L");
    const sig = o.pulse !== undefined && prog > 0.99 ? at(o.pulse) : null;
    return (
      <g key={o.key} opacity={o.opacity ?? 1}>
        <path d={d} fill="none" stroke={shade(o.color, -0.5)} strokeWidth={w + 3} strokeLinecap="round" strokeLinejoin="round" />
        <path d={d} fill="none" stroke={o.color} strokeWidth={w} strokeLinecap="round" strokeLinejoin="round" />
        <path d={d} fill="none" stroke={shade(o.color, 0.5)} strokeWidth={Math.max(1, w * 0.3)} strokeLinecap="round" strokeLinejoin="round" opacity={0.7}
          transform="translate(-1 -1)" />
        {sig ? <circle cx={sig[0]} cy={sig[1]} r={w * 1.3 + 4} fill="#FFF6C8" opacity={0.95} /> : null}
        {sig ? <circle cx={sig[0]} cy={sig[1]} r={w * 3 + 10} fill={o.color} opacity={0.35} /> : null}
      </g>
    );
  };

  /** An upright display panel standing in the model (like a museum plaque), with a detailed flat drawing on it.
   * `draw(W, H)` returns plain SVG drawn in the panel's own flat coordinates: 0..W across, 0..H down, where W and H
   * are the panel's size in units times 100. Use it for cut-aways and cross-sections (an eye, an ear's balance
   * canals, the layers of skin) that need fine detail. The panel turns to face the camera. */
  const panel = (o: { x: number; y: number; z?: number; w: number; h: number; along?: "x" | "y"; color?: string; key?: string; opacity?: number;
    draw: (W: number, H: number) => React.ReactNode }) => {
    const z0 = o.z ?? 0;
    // Stand the panel along whichever axis shows its face widest from this camera, so it is never seen edge-on.
    const wideX = Math.abs(p(o.x + o.w, o.y, z0)[0] - p(o.x, o.y, z0)[0]);
    const wideY = Math.abs(p(o.x, o.y + o.w, z0)[0] - p(o.x, o.y, z0)[0]);
    const alongX = o.along ? (o.along === "x" ? wideX >= wideY * 0.6 : wideY < wideX * 0.6) : wideX >= wideY;
    let start: P3 = [o.x, o.y, z0 + o.h];
    let end: P3 = alongX ? [o.x + o.w, o.y, z0 + o.h] : [o.x, o.y + o.w, z0 + o.h];
    const sA = p(...start);
    const sB = p(...end);
    if (sB[0] < sA[0]) [start, end] = [end, start]; // always read left to right
    const O = p(...start);
    const U = p(...end);
    const V = p(start[0], start[1], start[2] - 1);
    const W = o.w * 100;
    const H = o.h * 100;
    const a = (U[0] - O[0]) / W;
    const b = (U[1] - O[1]) / W;
    const c = (V[0] - O[0]) / 100;
    const d = (V[1] - O[1]) / 100;
    const frame = o.color ?? "#20262E";
    const base: P2[] = alongX ? [[o.x, o.y - 0.08], [o.x + o.w, o.y - 0.08], [o.x + o.w, o.y + 0.08], [o.x, o.y + 0.08]]
      : [[o.x - 0.08, o.y], [o.x + 0.08, o.y], [o.x + 0.08, o.y + o.w], [o.x - 0.08, o.y + o.w]];
    return (
      <g key={o.key} opacity={o.opacity ?? 1}>
        {prism({ base, z: z0, h: o.h, color: frame, shadow: true })}
        <g transform={`matrix(${a} ${b} ${c} ${d} ${O[0]} ${O[1]})`}>
          <rect x={6} y={6} width={W - 12} height={H - 12} rx={10} fill="#0E1116" />
          {o.draw(W, H)}
        </g>
      </g>
    );
  };

  /** A person on the model, drawn properly (never build people from rounded parts): standing at (x, y, z), h units
   * tall. Light up organs with `lit` ({ eyes: 1, innerEar: 0.5, ... }), send nerve signals to the brain with
   * `signals` ([{ from: "skin", t: (frame % 50) / 50 }]), show the nervous system with `nerves`. Organs: brain,
   * eyes, ears, innerEar, nose, mouth, skin, muscles, heart, gut, hands. Use `organAt` to pin a label on one. */
  const human = (o: { x: number; y: number; z?: number; h: number; lit?: Partial<Record<Organ, number>>; signals?: { from: Organ; t: number }[];
    nerves?: number; frame: number; accent?: string; key?: string; opacity?: number }) => {
    const [sx, sy] = p(o.x, o.y, o.z ?? 0);
    return <Human key={o.key} sx={sx} sy={sy} px={o.h * cam.zoom} lit={o.lit} signals={o.signals} nerves={o.nerves} frame={o.frame} accent={o.accent} opacity={o.opacity} />;
  };
  /** The screen point of an organ on a figure placed with `human`: pass the same x, y, z, h. */
  const organAt = (o: { x: number; y: number; z?: number; h: number }, organ: Organ) => {
    const [sx, sy] = p(o.x, o.y, o.z ?? 0);
    return humanAt({ sx, sy, px: o.h * cam.zoom }, organ);
  };

  /** The same label, pinned to a screen point (for example an organ from `organAt`). */
  const labelAt = (o: { sx: number; sy: number; text: string; sub?: string; side?: "left" | "right"; accent?: string; opacity?: number; key?: string }) => {
    const { sx, sy } = o;
    const { right, w, lx } = placeLabel(sx, o.text, o.sub, o.side)
    const ly = sy - 74;
    const accent = o.accent ?? "#FFC145";
    return (
      <g key={o.key} opacity={o.opacity ?? 1}>
        <circle cx={sx} cy={sy} r={14} fill={accent} opacity={0.25} />
        <circle cx={sx} cy={sy} r={7} fill={accent} />
        <path d={`M${sx},${sy} L${right ? lx : lx + w},${ly + 26}`} stroke={accent} strokeWidth={2.5} />
        <rect x={lx} y={ly} width={w} height={o.sub ? 78 : 52} rx={14} fill="rgba(12,13,10,0.92)" stroke={accent} strokeWidth={2} />
        <text x={lx + 20} y={ly + 36} fill="#F3EEE3" fontFamily={fonts.display} fontWeight={700} fontSize={32}>{o.text}</text>
        {o.sub ? <text x={lx + 20} y={ly + 66} fill={accent} fontFamily={fonts.mono} fontSize={22} letterSpacing={1}>{o.sub.toUpperCase()}</text> : null}
      </g>
    );
  };
  /** A planet, moon or the Sun with its real look (Earth's oceans and clouds, Jupiter's bands, the Sun's boiling
   * surface), floating with its centre at (x, y, z) and radius r units. id: sun, mercury, venus, earth, moon, mars,
   * jupiter, saturn. It turns slowly with frame. Never build a planet from plain rounded shapes. */
  const planet = (o: { id: string; x: number; y: number; z?: number; r: number; frame: number; glow?: string; key?: string; opacity?: number }) => {
    const [sx, sy] = p(o.x, o.y, o.z ?? 0);
    const R = o.r * cam.zoom;
    return (
      <g key={o.key} opacity={o.opacity ?? 1}>
        {o.id === "sun" || o.glow ? <circle cx={sx} cy={sy} r={R * 1.6} fill={o.glow ?? "#FFB84D"} opacity={0.22} /> : null}
        <PlanetFace id={o.id} x={sx} y={sy} r={R} frame={o.frame} uid={`set-${o.key ?? o.id}`} />
      </g>
    );
  };

  /** Draw a list back to front: give each item its anchor point. */
  const sort = (items: { x: number; y: number; z?: number; el: React.ReactNode }[]) =>
    items.map((it) => ({ d: depth(it.x, it.y, it.z ?? 0), el: it.el })).sort((a, b) => a.d - b.d).map((it, i) => <React.Fragment key={i}>{it.el}</React.Fragment>);

  return { p, depth, ground, prism, box, house, tower, city, figure, hill, lamp, fence, scatter, ellipsoid, tube, panel, human, organAt, labelAt, planet, slab, cylinder, ball, tree, water, path, glow, label, sort, zoom: cam.zoom };
};

/** The SVG every set draws into: full frame, with a soft table-top vignette under the scene. The model fades out
 * above the scene area and below it, so it can never sit behind the headline or the captions. */
export const Stage: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  // Like a camera operator's hands: the whole set always drifts and breathes a little, so no frame is ever still.
  const frame = useCurrentFrame();
  const z = 1.035 + 0.035 * Math.sin(frame / 95);
  const dx = 14 * Math.sin(frame / 140);
  const dy = 8 * Math.sin(frame / 115 + 1);
  return (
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
    <g mask="url(#stageMask)"><g transform={`translate(${540 + dx} ${900 + dy}) scale(${z}) translate(-540 -900)`}>{children}</g></g>
  </svg>
  );
};

/** The realistic Earth (NASA's satellite map, clouds, storms, city lights) behind a set, for the beats that happen at
 * the scale of the planet. `views` has one entry per beat: a RealEarth view ({ lon, lat, zoom, storms, axis,
 * equator, deflect, night, spin, pins }) to show the planet on that beat, or null to hide it there. It fades in and
 * out between beats. Put it before <Stage>, and fade your own model out on the beats where the Earth is shown:
 *   <><EarthBackdrop views={VIEWS} index={index} into={into} frame={frame} /><Stage>...</Stage></> */
export const EarthBackdrop: React.FC<{ views: (Record<string, any> | null)[]; index: number; into: number; frame: number }> = ({ views, index, into, frame }) => {
  const on = (i: number) => (views[i] ? 1 : 0);
  const t = index === 0 ? 1 : easeOut(interpolate(into, [0, 20], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }));
  const opacity = on(Math.max(0, index - 1)) + (on(index) - on(Math.max(0, index - 1))) * t;
  if (opacity < 0.01) return null;
  const fill = views.find(Boolean) ?? {};
  // Hidden beats keep the nearest shown view, so the camera doesn't jump when the planet comes back.
  const world = views.map((v, i) => v ?? views.slice(0, i).reverse().find(Boolean) ?? fill);
  const beats = world.map((w) => ({ type: "beat", chapter: "", tag: "", headline: "", narration: "", world: w })) as any;
  return (
    <div style={{ position: "absolute", inset: 0, opacity }}>
      <RealEarth beats={beats} index={index} into={into} frame={frame} data={{}} />
    </div>
  );
};
