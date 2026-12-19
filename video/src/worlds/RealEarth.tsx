// A realistic Earth, like a documentary: NASA's Blue Marble satellite map on a turning globe, lit by the Sun, with
// glinting oceans, city lights on the night side, drifting clouds and a glowing atmosphere. Storms are spiral cloud
// systems seen from above, spinning the way they really do: anticlockwise in the north, clockwise in the south.
//
// beat.world: lon, lat (what faces the camera), zoom (1 = the whole planet, up to 4 close), clouds 0-1, night 0-1
// (turns the lit side away to show city lights), spin 0-1 (the planet visibly turning), storms [{lat, lon, size}]
// (spin direction comes from the hemisphere), equator 0-1 (equator line with North and South), axis 0-1 (the spin
// axis and an arrow showing which way Earth turns), deflect 0-1 (two winds curving the way Earth's spin bends them),
// pins [{lat, lon, label, sub}], callout {label, sub}.
//
// Every pixel is projected from the maps on a canvas, so it renders the same everywhere, no 3D hardware needed.
import React, { useEffect, useRef, useState } from "react";
import { continueRender, delayRender, interpolate, random, staticFile } from "remotion";
import { colors, fonts } from "../theme";
import type { WorldProps } from "./index";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const ease = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
const TOP = 300; // the canvas covers the frame from y 300 to 1560
const CW = 1080;
const CH = 1260;
const CX = 540;
const CY = 880;
const BASE_R = 380;
const D2R = Math.PI / 180;

type Tex = { w: number; h: number; d: Uint8ClampedArray };
const cache: { day?: Tex; night?: Tex; clouds?: Tex; loading?: Promise<void> } = {};

const loadTex = (src: string) =>
  new Promise<Tex>((resolve, reject) => {
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => {
      const c = document.createElement("canvas");
      c.width = img.width;
      c.height = img.height;
      const g = c.getContext("2d")!;
      g.drawImage(img, 0, 0);
      resolve({ w: img.width, h: img.height, d: g.getImageData(0, 0, img.width, img.height).data });
    };
    img.onerror = () => reject(new Error(`could not load ${src}`));
    img.src = src;
  });

const useTextures = () => {
  const [ready, setReady] = useState(Boolean(cache.day));
  useEffect(() => {
    if (ready) return;
    const handle = delayRender("Loading the Earth's maps");
    const loading = (cache.loading ??= Promise.all([loadTex(staticFile("earth/day.jpg")), loadTex(staticFile("earth/night.jpg")), loadTex(staticFile("earth/clouds.jpg"))])
      .then(([day, night, clouds]) => {
        Object.assign(cache, { day, night, clouds });
      }));
    loading.then(() => {
      setReady(true);
      continueRender(handle);
    }).catch((e) => {
      console.error(e);
      continueRender(handle);
    });
  }, [ready]);
  return ready;
};

type Storm = { lat: number; lon: number; size?: number };
type View = { lon: number; lat: number; zoom: number; clouds: number; night: number; storms: (Storm & { a: number })[]; frame: number };

// Point on the sphere (in view space, z towards the camera) -> latitude/longitude, for the view centred on (lon0, lat0).
const toGeo = (x: number, y: number, z: number, lon0: number, lat0: number): [number, number] => {
  const c = Math.cos(lat0 * D2R);
  const s = Math.sin(lat0 * D2R);
  const y1 = y * c + z * s;
  const z1 = -y * s + z * c;
  return [lon0 + Math.atan2(x, z1) / D2R, Math.asin(Math.max(-1, Math.min(1, y1))) / D2R];
};
// Latitude/longitude -> screen point, and whether it faces the camera.
export const project = (lon: number, lat: number, v: { lon: number; lat: number; zoom: number }): [number, number, boolean] => {
  const la = lat * D2R;
  const dl = (lon - v.lon) * D2R;
  const x = Math.cos(la) * Math.sin(dl);
  const y0 = Math.sin(la);
  const z0 = Math.cos(la) * Math.cos(dl);
  const c = Math.cos(v.lat * D2R);
  const s = Math.sin(v.lat * D2R);
  const y = y0 * c - z0 * s;
  const z = y0 * s + z0 * c;
  const R = BASE_R * v.zoom;
  return [CX + x * R, CY - y * R, z > 0];
};

const sample = (t: Tex, u: number, v: number, o: number) => {
  const x = ((Math.floor(u * t.w) % t.w) + t.w) % t.w;
  const y = Math.min(t.h - 1, Math.max(0, Math.floor(v * t.h)));
  return t.d[(y * t.w + x) * 4 + o];
};

const paint = (ctx: CanvasRenderingContext2D, v: View) => {
  const { day, night, clouds } = cache;
  const img = ctx.createImageData(CW, CH);
  const out = img.data;
  if (!day || !night || !clouds) return;
  const R = BASE_R * v.zoom;
  // The Sun sits up and to the left of the camera; "night" swings it round behind the planet.
  const sa = (-35 - v.night * 120) * D2R;
  const sun = [Math.sin(sa) * 0.75, 0.42, Math.cos(sa) * 0.75];
  const sl = Math.hypot(sun[0], sun[1], sun[2]);
  const [lx, ly, lz] = [sun[0] / sl, sun[1] / sl, sun[2] / sl];
  const hl = Math.hypot(lx, ly, lz + 1);
  const [hx, hy, hz] = [lx / hl, ly / hl, (lz + 1) / hl];
  const drift = v.frame * 0.00006;
  const stormVecs = v.storms.map((s) => {
    const la = s.lat * D2R;
    const lo = s.lon * D2R;
    return { ...s, cx: Math.cos(la) * Math.cos(lo), cy: Math.cos(la) * Math.sin(lo), cz: Math.sin(la), size: (s.size ?? 11) * D2R, spin: s.lat >= 0 ? -1 : 1 }; // checked on screen: anticlockwise in the north, clockwise in the south
  });
  const y0 = Math.max(0, Math.floor(CY - TOP - R));
  const y1 = Math.min(CH - 1, Math.ceil(CY - TOP + R));
  for (let py = y0; py <= y1; py++) {
    const y = -(py + TOP - CY) / R;
    const half = Math.sqrt(Math.max(0, 1 - y * y));
    const xa = Math.max(0, Math.floor(CX - half * R));
    const xb = Math.min(CW - 1, Math.ceil(CX + half * R));
    for (let px = xa; px <= xb; px++) {
      const x = (px - CX) / R;
      const zz = 1 - x * x - y * y;
      if (zz <= 0) continue;
      const z = Math.sqrt(zz);
      const [lon, lat] = toGeo(x, y, z, v.lon, v.lat);
      const u = (lon + 180) / 360;
      const tv = (90 - lat) / 180;
      let r = sample(day, u, tv, 0);
      let g = sample(day, u, tv, 1);
      let b = sample(day, u, tv, 2);
      const diffuse = x * lx + y * ly + z * lz;
      const light = Math.max(0, diffuse);
      const amb = 0.08;
      const shade = amb + light * 1.05;
      // ocean glint where the sunlight reflects
      const ocean = b > r + 18 && b > g ? 1 : 0;
      const spec = ocean ? Math.pow(Math.max(0, x * hx + y * hy + z * hz), 60) * 170 : 0;
      r = r * shade + spec;
      g = g * shade + spec;
      b = b * shade + spec * 1.05;
      // city lights on the dark side
      const dark = Math.min(1, Math.max(0, -diffuse * 4 + 0.15));
      if (dark > 0) {
        const n = sample(night, u, tv, 0);
        const city = n > 70 ? (n - 70) * 1.6 : 0;
        r += city * dark;
        g += city * 0.8 * dark;
        b += city * 0.45 * dark;
      }
      // clouds, drifting, plus any storms spiralling over the sea
      let c = (sample(clouds, u + drift, tv, 0) / 255) * v.clouds;
      if (stormVecs.length) {
        const la = lat * D2R;
        const lo = lon * D2R;
        const qx = Math.cos(la) * Math.cos(lo);
        const qy = Math.cos(la) * Math.sin(lo);
        const qz = Math.sin(la);
        for (const s of stormVecs) {
          const dot = qx * s.cx + qy * s.cy + qz * s.cz;
          const d = Math.acos(Math.min(1, dot));
          if (d > s.size * 2.2) continue;
          // bearing from the storm's eye, so the arms can curl around it
          const east = Math.atan2(qy * s.cx - qx * s.cy, 1e-9 + (qz - s.cz * dot) / Math.max(1e-6, Math.cos(Math.asin(s.cz))));
          const rr = d / s.size;
          const arm = 0.5 + 0.5 * Math.cos(2 * (east * s.spin - 2.6 * Math.log(rr + 0.05)) + v.frame * 0.06);
          const body = Math.min(1, Math.exp(-rr * rr * 1.3) * (0.7 + 0.5 * arm) * 1.15);
          const eye = rr < 0.12 ? 1 - Math.max(0, 1 - rr / 0.12) * 0.9 : 1;
          c = Math.max(c, body * eye * s.a);
        }
      }
      if (c > 0.01) {
        const cl = Math.min(1, c * 1.15);
        const lit = 40 + 225 * Math.min(1, 0.15 + light * 1.05);
        r = r + (lit - r) * cl;
        g = g + (lit - g) * cl;
        b = b + (lit + 6 - b) * cl;
      }
      // the rim darkens a little and turns blue with the atmosphere
      const rim = Math.pow(1 - z, 3);
      r = r * (1 - rim * 0.5) + 80 * rim * light;
      g = g * (1 - rim * 0.5) + 140 * rim * light;
      b = b * (1 - rim * 0.3) + 255 * rim * light;
      const i = (py * CW + px) * 4;
      // soft edge
      const edge = Math.min(1, (1 - Math.sqrt(x * x + y * y)) * R * 0.9);
      out[i] = r;
      out[i + 1] = g;
      out[i + 2] = b;
      out[i + 3] = 255 * Math.max(0, edge);
    }
  }
  ctx.putImageData(img, 0, 0);
};

const n = (w: Record<string, any>, k: string, d: number) => (typeof w?.[k] === "number" ? w[k] : d);

export const RealEarth: React.FC<WorldProps> = ({ beats, index, into, frame }) => {
  const ready = useTextures();
  const ref = useRef<HTMLCanvasElement>(null);
  const prev = (index > 0 ? beats[index - 1]?.world : { ...beats[0]?.world, zoom: 0.85 }) ?? {};
  const next = beats[index]?.world ?? {};
  // A beat about a marked place has to show it: thin clouds there, unless the view asks for its own.
  const sky = (w: Record<string, any>) => n(w, "clouds", w.pins?.length && !w.storms?.length ? 0.2 : 0.75);
  const p = ease(interpolate(into, [0, index === 0 ? 50 : 36], [0, 1], clamp));
  const mixN = (k: string, d: number) => n(prev, k, d) + (n(next, k, d) - n(prev, k, d)) * p;
  // the shorter way round the planet
  let dLon = n(next, "lon", 0) - n(prev, "lon", 0);
  dLon = ((dLon + 540) % 360) - 180;
  const spin = mixN("spin", 0);
  const view: View = {
    lon: n(prev, "lon", 0) + dLon * p - frame * 0.05 * spin - Math.sin(frame / 120) * 1.5,
    lat: mixN("lat", 15),
    zoom: mixN("zoom", 1),
    clouds: sky(prev) + (sky(next) - sky(prev)) * p,
    night: mixN("night", 0),
    frame,
    storms: [
      ...((prev.storms ?? []) as Storm[]).map((s) => ({ ...s, a: 1 - p })),
      ...((next.storms ?? []) as Storm[]).map((s) => ({ ...s, a: p })),
    ].filter((s) => s.a > 0.01),
  };
  useEffect(() => {
    const ctx = ref.current?.getContext("2d");
    if (ctx && ready) paint(ctx, view);
  });
  const equator = mixN("equator", 0);
  const axis = mixN("axis", 0);
  const deflect = mixN("deflect", 0);
  const R = BASE_R * view.zoom;
  const callout = next.callout as { label?: string; sub?: string } | undefined;
  const calloutIn = interpolate(into, [10, 24], [0, 1], clamp);
  const pins = ((next.pins ?? []) as { lat: number; lon: number; label: string; sub?: string }[]).slice(0, 2);
  const line = (pts: [number, number][]) => {
    const segs: string[] = [];
    let cur = "";
    for (const [lo, la] of pts) {
      const [x, y, front] = project(lo, la, view);
      if (front) cur += `${cur ? "L" : "M"}${x.toFixed(1)},${y.toFixed(1)} `;
      else if (cur) {
        segs.push(cur);
        cur = "";
      }
    }
    if (cur) segs.push(cur);
    return segs.join(" ");
  };
  // Earth's spin bends moving air: to the right in the north, to the left in the south (both curl east here).
  const windPath = (startLat: number, dir: 1 | -1, t: number) => {
    const pts: [number, number][] = [];
    for (let k = 0; k <= 30 * t; k++) {
      const f = k / 30;
      pts.push([view.lon - 18 + f * 40 * f, startLat + dir * f * 30]);
    }
    return line(pts);
  };
  const windT = interpolate(into, [8, 60], [0, 1], clamp) * deflect;
  return (
    <div style={{ position: "absolute", inset: 0 }}>
      <svg width={1080} height={1920} style={{ position: "absolute", left: 0, top: 0 }}>
        <defs>
          <radialGradient id="atmo"><stop offset="86%" stopColor="#6FB8FF" stopOpacity="0" /><stop offset="93%" stopColor="#6FB8FF" stopOpacity="0.45" /><stop offset="100%" stopColor="#6FB8FF" stopOpacity="0" /></radialGradient>
        </defs>
        {Array.from({ length: 220 }).map((_, i) => (
          <circle key={i} cx={random(`sx${i}`) * 1080} cy={300 + random(`sy${i}`) * 1250} r={0.5 + random(`sr${i}`) * 1.6} fill="#EAF2FF" opacity={0.15 + random(`so${i}`) * 0.6} />
        ))}
        <circle cx={CX} cy={CY} r={R * 1.12} fill="url(#atmo)" />
      </svg>
      <canvas ref={ref} width={CW} height={CH} style={{ position: "absolute", left: 0, top: TOP }} />
      <svg width={1080} height={1920} style={{ position: "absolute", left: 0, top: 0 }}>
        {equator > 0.01 ? (
          <g opacity={equator}>
            <path d={line(Array.from({ length: 73 }, (_, i) => [i * 5 - 180, 0] as [number, number]))} fill="none" stroke="#FFD25E" strokeWidth={3} strokeDasharray="10 8" />
            <text x={CX + R * 0.55} y={CY - R * 0.55} fill="#F3EEE3" fontFamily={fonts.mono} fontSize={30} letterSpacing={3}>NORTH</text>
            <text x={CX + R * 0.55} y={CY + R * 0.6} fill="#F3EEE3" fontFamily={fonts.mono} fontSize={30} letterSpacing={3}>SOUTH</text>
          </g>
        ) : null}
        {axis > 0.01 ? (() => {
          // A big arrow sweeping across the face of the planet, west to east: the way Earth turns.
          const sweep = interpolate(into, [6, 40], [0, 1], clamp);
          const pts = Array.from({ length: 25 }, (_, i) => [view.lon - 55 + i * (110 / 24) * sweep, 28] as [number, number]);
          const [ex, ey] = project(pts[pts.length - 1][0], 28, view);
          const [px2, py2] = project(pts[pts.length - 2][0], 28, view);
          const ang = Math.atan2(ey - py2, ex - px2);
          return (
            <g opacity={axis}>
              <line x1={CX} y1={CY - R * 1.08} x2={CX} y2={CY + R * 1.08} stroke="#F3EEE3" strokeOpacity={0.7} strokeWidth={3} strokeDasharray="6 8" />
              <path d={line(pts)} fill="none" stroke="#FFD25E" strokeWidth={10} strokeLinecap="round" />
              {sweep > 0.05 ? <path d={`M${ex + Math.cos(ang + 2.5) * 34},${ey + Math.sin(ang + 2.5) * 34} L${ex},${ey} L${ex + Math.cos(ang - 2.5) * 34},${ey + Math.sin(ang - 2.5) * 34}`}
                fill="none" stroke="#FFD25E" strokeWidth={10} strokeLinecap="round" strokeLinejoin="round" /> : null}
              <text x={CX - R * 0.55} y={CY - R * 0.62} fill="#FFD25E" fontFamily={fonts.mono} fontSize={28} letterSpacing={3}>EARTH TURNS</text>
            </g>
          );
        })() : null}
        {deflect > 0.01 ? (
          <g opacity={deflect}>
            <path d={windPath(12, 1, windT)} fill="none" stroke="#FF8A5B" strokeWidth={7} strokeLinecap="round" />
            <path d={windPath(-12, -1, windT)} fill="none" stroke="#7CD3FF" strokeWidth={7} strokeLinecap="round" />
          </g>
        ) : null}
        {pins.map((pin, i) => {
          const [x, y, front] = project(pin.lon, pin.lat, view);
          if (!front) return null;
          const right = x < 700;
          const bx = right ? x + 40 : x - 40 - 300;
          return (
            <g key={i} opacity={calloutIn}>
              <circle cx={x} cy={y} r={9} fill={colors.accent} /><circle cx={x} cy={y} r={20} fill="none" stroke={colors.accent} strokeWidth={3} />
              <path d={`M${x},${y} L${right ? bx : bx + 300},${y - 50}`} stroke={colors.accent} strokeWidth={2.5} />
              <rect x={bx} y={y - 90} width={300} height={pin.sub ? 80 : 54} rx={14} fill="rgba(10,12,16,0.9)" stroke={colors.accent} strokeWidth={2} />
              <text x={bx + 18} y={y - 54} fill="#F3EEE3" fontFamily={fonts.display} fontWeight={700} fontSize={32}>{pin.label}</text>
              {pin.sub ? <text x={bx + 18} y={y - 22} fill={colors.accent} fontFamily={fonts.mono} fontSize={22}>{pin.sub.toUpperCase()}</text> : null}
            </g>
          );
        })}
      </svg>
      {callout?.label ? (
        <div style={{ position: "absolute", left: 84, right: 84, top: 1110, display: "flex", justifyContent: "center", opacity: calloutIn }}>
          <div style={{ background: "rgba(10,12,16,0.9)", border: `2px solid ${colors.accent}`, borderRadius: 16, padding: "12px 24px", textAlign: "center" }}>
            <div style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: 44, color: colors.ink }}>{callout.label}</div>
            {callout.sub ? <div style={{ fontFamily: fonts.mono, fontSize: 28, color: colors.accent, marginTop: 6 }}>{callout.sub}</div> : null}
          </div>
        </div>
      ) : null}
    </div>
  );
};
