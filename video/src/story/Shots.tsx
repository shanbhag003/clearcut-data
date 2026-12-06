// Shots: animated explainers that take over the middle of the screen for one beat, while the world dims behind.
// Each one builds itself in (bars grow, dots pop, lines draw) and keeps moving gently until the beat ends.
// Every number shown arrives already checked and formatted ("text") from the story recipe.
import React from "react";
import { Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { colors, fonts } from "../theme";
import { Icon } from "../scenes/rich";
import { INSIDES, PlanetFace, PLANETS } from "../worlds/planets";
import type { Shot } from "../types";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const ease = (p: number) => 1 - Math.pow(1 - p, 3);
const TOP = 540; // the area shots live in: under a two-line headline, above the captions
const H = 620;
const L = 84;
const W = 912;
const CARD = "rgba(20,23,20,0.92)";

const useIn = (delay = 0, damping = 14) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return spring({ frame: frame - delay, fps, config: { damping, mass: 0.7 } });
};

// Line icons: what the shots need beyond the older set in scenes/rich.
export const ShotIcon: React.FC<{ name: string; size?: number; color?: string }> = ({ name, size = 96, color = colors.accent }) => {
  const s = { width: size, height: size };
  const line = { fill: "none", stroke: color, strokeWidth: 4, strokeLinecap: "round" as const, strokeLinejoin: "round" as const };
  const icons: Record<string, React.ReactNode> = {
    lightning: <path d="M36 4 L14 36 H30 L26 60 L50 26 H34 Z" fill={color} />,
    sound: <g {...line}><path d="M10 26 H20 L32 14 V50 L20 38 H10 Z" fill={color} /><path d="M40 22 Q48 32 40 42" /><path d="M46 14 Q60 32 46 50" /></g>,
    eye: <g {...line}><path d="M4 32 Q32 6 60 32 Q32 58 4 32 Z" /><circle cx="32" cy="32" r="9" fill={color} /></g>,
    ear: <g {...line}><path d="M20 26 Q20 8 36 8 Q52 8 50 28 Q48 38 40 42 Q34 46 34 54 Q32 60 24 58" /><path d="M28 26 Q30 18 38 20 Q44 24 38 32" /></g>,
    nose: <g {...line}><path d="M30 8 Q26 30 18 42 Q16 50 26 50 Q30 54 36 50 Q46 50 44 42 Q36 30 34 8" /></g>,
    tongue: <g {...line}><path d="M12 22 H52" /><path d="M18 22 V36 Q18 56 32 56 Q46 56 46 36 V22" /><path d="M32 26 V40" /></g>,
    hand: <g {...line}><path d="M22 58 V30 M22 34 V10 M30 30 V6 M38 30 V8 M46 34 V16 M22 58 Q48 60 50 40 V30" /></g>,
    brain: <g {...line}><path d="M32 10 Q16 6 12 22 Q4 30 12 40 Q12 54 28 52 L32 54 L36 52 Q52 54 52 40 Q60 30 52 22 Q48 6 32 10 Z" /><path d="M32 10 V54 M20 24 Q26 28 22 34 M44 24 Q38 28 42 34" /></g>,
    heart: <path d="M32 56 C8 40 6 18 20 14 C28 12 32 20 32 22 C32 20 36 12 44 14 C58 18 56 40 32 56 Z" fill={color} />,
    cell: <g {...line}><circle cx="32" cy="32" r="24" /><circle cx="36" cy="28" r="8" fill={color} /><circle cx="20" cy="40" r="2.5" fill={color} /><circle cx="42" cy="44" r="2.5" fill={color} /></g>,
    bacteria: <g {...line}><rect x="10" y="22" width="40" height="18" rx="9" /><path d="M50 31 Q56 24 60 31" /><circle cx="22" cy="31" r="2.5" fill={color} /><circle cx="36" cy="31" r="2.5" fill={color} /></g>,
    moon: <path d="M40 6 A26 26 0 1 0 58 42 A20 20 0 1 1 40 6 Z" fill={color} />,
    star: <path d="M32 4 L39 24 L60 24 L43 37 L49 58 L32 45 L15 58 L21 37 L4 24 L25 24 Z" fill={color} />,
    rocket: <g {...line}><path d="M32 4 Q46 18 44 40 H20 Q18 18 32 4 Z" /><circle cx="32" cy="22" r="5" /><path d="M20 34 L10 46 L20 44 M44 34 L54 46 L44 44 M26 46 L32 58 L38 46" /></g>,
    water: <path d="M32 4 Q52 30 52 40 A20 20 0 0 1 12 40 Q12 30 32 4 Z" fill={color} />,
    clock: <g {...line}><circle cx="32" cy="32" r="26" /><path d="M32 16 V32 L44 40" /></g>,
    scale: <g {...line}><path d="M32 8 V56 M18 56 H46 M10 18 H54" /><path d="M10 18 L2 38 H18 Z M54 18 L46 38 H62 Z" /></g>,
    bulb: <g {...line}><path d="M22 40 Q12 32 14 20 Q18 6 32 6 Q46 6 50 20 Q52 32 42 40 V48 H22 Z" /><path d="M24 54 H40 M26 60 H38" /></g>,
    atom: <g {...line}><ellipse cx="32" cy="32" rx="28" ry="10" /><ellipse cx="32" cy="32" rx="28" ry="10" transform="rotate(60 32 32)" /><ellipse cx="32" cy="32" rx="28" ry="10" transform="rotate(-60 32 32)" /><circle cx="32" cy="32" r="4" fill={color} /></g>,
    fire: <path d="M32 4 Q40 18 46 24 Q56 36 50 48 Q44 60 32 60 Q18 60 14 48 Q10 34 22 24 Q22 34 28 36 Q24 18 32 4 Z" fill={color} />,
    leaf: <g {...line}><path d="M10 54 Q8 12 54 10 Q56 54 10 54 Z" /><path d="M10 54 L40 24" /></g>,
    calendar: <g {...line}><rect x="8" y="12" width="48" height="44" rx="5" /><path d="M8 24 H56 M20 6 V16 M44 6 V16" /><rect x="18" y="32" width="8" height="8" fill={color} /></g>,
    ruler: <g {...line}><rect x="4" y="22" width="56" height="20" rx="3" /><path d="M14 22 V30 M24 22 V34 M34 22 V30 M44 22 V34 M54 22 V30" /></g>,
    diamond: <g {...line}><path d="M14 8 H50 L60 24 L32 58 L4 24 Z" /><path d="M4 24 H60 M22 8 L32 24 L42 8 M32 24 V58" /></g>,
    wind: <g {...line}><path d="M4 24 H40 Q50 24 50 16 Q50 8 42 10" /><path d="M4 36 H52 Q60 36 60 44 Q60 52 52 50" /><path d="M4 48 H30" /></g>,
    magnet: <g {...line}><path d="M14 8 V34 A18 18 0 0 0 50 34 V8" strokeWidth={10} /><path d="M8 14 H20 M44 14 H56" /></g>,
    planet: <g {...line}><circle cx="32" cy="32" r="16" fill={color} /><ellipse cx="32" cy="32" rx="30" ry="9" transform="rotate(-18 32 32)" /></g>,
    earth: <g {...line}><circle cx="32" cy="32" r="26" /><path d="M14 22 Q24 18 26 28 Q30 36 22 42 M36 10 Q34 20 44 24 Q52 28 48 40 Q44 50 36 52" /></g>,
    question: <g {...line}><path d="M20 22 Q20 8 32 8 Q46 8 46 22 Q46 32 34 36 V44" /><circle cx="34" cy="54" r="3" fill={color} /></g>,
    check: <path d="M8 34 L24 50 L56 14" fill="none" stroke={color} strokeWidth={7} strokeLinecap="round" strokeLinejoin="round" />,
    cross: <path d="M12 12 L52 52 M52 12 L12 52" fill="none" stroke={color} strokeWidth={7} strokeLinecap="round" />,
    car: <g {...line}><path d="M6 40 V32 L14 20 H44 L54 32 H58 V40 Z" /><circle cx="18" cy="44" r="6" fill={color} /><circle cx="46" cy="44" r="6" fill={color} /></g>,
    plane: <path d="M30 4 Q34 4 34 10 V24 L58 38 V44 L34 36 V50 L42 56 V60 L32 57 L22 60 V56 L30 50 V36 L6 44 V38 L30 24 V10 Q30 4 30 4 Z" fill={color} />,
    snail: <g {...line}><circle cx="36" cy="30" r="16" /><path d="M36 30 m-6 0 a6 6 0 1 0 12 0 a10 10 0 1 0 -20 0" /><path d="M4 48 H52 Q58 48 56 40 M10 48 Q8 36 16 34 M14 34 L10 22 M18 34 L20 22" /></g>,
  };
  if (icons[name]) return <svg viewBox="0 0 64 64" style={s}>{icons[name]}</svg>;
  return <Icon name={name} size={size} color={color} />;
};

// Cards that rise in one after another, each an icon over a short label (the reference's "Cotton ships out").
// Up to 6, so a list is always shown whole: the five senses are five cards, in one row of 3 and one of 2.
const Cards: React.FC<{ shot: Extract<Shot, { kind: "cards" }> }> = ({ shot }) => {
  const frame = useCurrentFrame();
  const n = shot.items.length;
  const twoRows = n > 3;
  const perRow = twoRows ? (n === 4 ? 2 : 3) : n;
  const rows = twoRows ? [shot.items.slice(0, perRow), shot.items.slice(perRow)] : [shot.items];
  const gap = twoRows ? 18 : 24;
  const w = Math.min(twoRows ? 300 : 420, (W - (perRow - 1) * gap) / perRow);
  const h = twoRows ? 290 : 420;
  let i = -1;
  return (
    <div style={{ position: "absolute", left: L, width: W, top: TOP + (twoRows ? 10 : 90), display: "flex", flexDirection: "column", gap }}>
      {rows.map((row, ri) => (
        <div key={ri} style={{ display: "flex", justifyContent: "center", gap }}>
          {row.map((c) => {
            i += 1;
            const k = i;
            const s = spring({ frame: frame - k * (twoRows ? 6 : 9), fps: 30, config: { damping: 14, mass: 0.7 } });
            return (
              <div key={k} style={{ width: w, height: h, background: CARD, border: `2px solid ${colors.faint}`, borderRadius: 24, padding: twoRows ? 20 : 28,
                display: "flex", flexDirection: "column", justifyContent: "space-between", opacity: Math.min(1, s * 1.5),
                transform: `translateY(${(1 - s) * 80}px) rotate(${(1 - s) * (k % perRow - (perRow - 1) / 2) * 6}deg)` }}>
                <div style={{ display: "flex", justifyContent: "center", paddingTop: twoRows ? 8 : 24, transform: `translateY(${Math.sin((frame + k * 20) / 22) * 6}px)` }}>
                  <ShotIcon name={c.icon} size={twoRows ? 104 : n === 1 ? 190 : 150} />
                </div>
                <div>
                  {c.tag ? <div style={{ fontFamily: fonts.mono, fontSize: twoRows ? 24 : 26, letterSpacing: 2, color: colors.accent, marginBottom: 6 }}>{c.tag.toUpperCase()}</div> : null}
                  <div style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: twoRows ? 32 : n === 3 ? 36 : 44, lineHeight: 1.1, color: colors.ink }}>{c.label}</div>
                </div>
              </div>
            );
          })}
        </div>
      ))}
    </div>
  );
};

// A person behind the finding: initials badge, name, what they do (the reference's governor card).
const Person: React.FC<{ shot: Extract<Shot, { kind: "person" }> }> = ({ shot }) => {
  const frame = useCurrentFrame();
  const s = useIn(0);
  const initials = shot.name.split(/\s+/).filter((w) => /^[A-Z]/.test(w)).map((w) => w[0]).slice(0, 2).join("");
  return (
    <div style={{ position: "absolute", left: L + 30, right: L + 30, top: TOP + 150, opacity: Math.min(1, s * 1.5), transform: `translateY(${(1 - s) * 60}px)` }}>
      <div style={{ background: CARD, border: `2px solid ${colors.faint}`, borderRadius: 28, padding: "40px 40px", display: "flex", alignItems: "center", gap: 36 }}>
        <div style={{ width: 170, height: 170, flex: "none", borderRadius: "50%", border: `5px solid ${colors.accent}`, display: "flex", alignItems: "center",
          justifyContent: "center", fontFamily: fonts.display, fontWeight: 700, fontSize: 70, color: colors.accent,
          boxShadow: `0 0 ${30 + Math.sin(frame / 12) * 12}px rgba(255,255,255,0.12)` }}>{initials}</div>
        <div>
          <div style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: 58, lineHeight: 1.05, color: colors.ink }}>{shot.name}</div>
          <div style={{ fontFamily: fonts.mono, fontSize: 28, letterSpacing: 2, color: colors.muted, marginTop: 12 }}>{shot.role.toUpperCase()}</div>
          {shot.note ? <div style={{ fontFamily: fonts.display, fontSize: 36, color: colors.accent, marginTop: 16 }}>{shot.note}</div> : null}
        </div>
      </div>
    </div>
  );
};

// Two or three things compared: bars that grow, circles sized by area, or a race along two tracks.
const Compare: React.FC<{ shot: Extract<Shot, { kind: "compare" }> }> = ({ shot }) => {
  const frame = useCurrentFrame();
  const items = shot.items;
  const max = Math.max(...items.map((i) => Math.abs(i.value)), 1e-9);
  const label = (t: string, x: number, y: number, align: "left" | "center" = "left", w = 400) => (
    <div style={{ position: "absolute", left: align === "center" ? x - w / 2 : x, top: y, width: w, textAlign: align, fontFamily: fonts.display,
      fontWeight: 700, fontSize: 40, lineHeight: 1.1, color: colors.ink }}>{t}</div>
  );
  if (shot.mode === "sizes") {
    const maxR = items.length === 3 ? 150 : 210;
    const step = W / items.length;
    return (
      <div style={{ position: "absolute", inset: 0 }}>
        {items.map((it, i) => {
          const g = ease(interpolate(frame, [6 + i * 10, 34 + i * 10], [0, 1], clamp));
          const r = Math.max(5, maxR * Math.sqrt(Math.abs(it.value) / max)) * g;
          const cx = L + step * (i + 0.5);
          const cy = TOP + 240;
          return (
            <React.Fragment key={i}>
              <svg width={1080} height={1920} style={{ position: "absolute", left: 0, top: 0 }}>
                <circle cx={cx} cy={cy} r={r + 10 + Math.sin(frame / 14 + i) * 4} fill={colors.accent} opacity={0.12} />
                <circle cx={cx} cy={cy} r={r} fill={i === items.length - 1 ? colors.accent : colors.ink} opacity={0.92} />
              </svg>
              {label(it.label, cx, TOP + 530, "center", step - 10)}
              <div style={{ position: "absolute", left: cx - step / 2, width: step, top: TOP + 484, textAlign: "center", fontFamily: fonts.mono, fontSize: 32,
                color: colors.accent, opacity: g }}>{it.text}</div>
            </React.Fragment>
          );
        })}
      </div>
    );
  }
  if (shot.mode === "race") {
    const fastest = max;
    return (
      <div style={{ position: "absolute", inset: 0 }}>
        {items.map((it, i) => {
          const y = TOP + 80 + i * (items.length === 3 ? 180 : 250);
          // The fastest crosses in a second; the others go as far as their speed allows in the same time.
          const t = interpolate(frame, [10, 60], [0, 1], clamp);
          const p = Math.min(1, (t * Math.abs(it.value)) / fastest);
          const x = 110 + p * 770;
          return (
            <React.Fragment key={i}>
              {label(it.label, L, y)}
              <svg width={1080} height={1920} style={{ position: "absolute", left: 0, top: 0 }}>
                <line x1={110} y1={y + 110} x2={880} y2={y + 110} stroke={colors.faint} strokeWidth={6} strokeLinecap="round" strokeDasharray="2 16" />
                <line x1={110} y1={y + 110} x2={x} y2={y + 110} stroke={colors.accent} strokeWidth={6} strokeLinecap="round" opacity={0.7} />
                <line x1={880} y1={y + 84} x2={880} y2={y + 136} stroke={colors.ink} strokeWidth={4} />
              </svg>
              <div style={{ position: "absolute", left: x - 46, top: y + 64 }}><ShotIcon name={it.icon || "spark"} size={92} /></div>
              <div style={{ position: "absolute", right: L, top: y + 4, fontFamily: fonts.mono, fontSize: 32, color: colors.accent }}>{it.text}</div>
            </React.Fragment>
          );
        })}
      </div>
    );
  }
  return (
    <div style={{ position: "absolute", inset: 0 }}>
      {items.map((it, i) => {
        const y = TOP + 60 + i * (items.length === 3 ? 185 : 250);
        const g = ease(interpolate(frame, [6 + i * 8, 36 + i * 8], [0, 1], clamp));
        const w = Math.max(10, (560 * Math.abs(it.value)) / max) * g; // room for the number after it
        return (
          <React.Fragment key={i}>
            {label(it.label, L, y, "left", 700)}
            <div style={{ position: "absolute", left: L, top: y + 62, width: w, height: 72, borderRadius: 14,
              background: i === items.length - 1 ? colors.accent : colors.ink, opacity: 0.92 }} />
            <div style={{ position: "absolute", left: L + w + 18, top: y + 76, fontFamily: fonts.mono, fontSize: 36, color: colors.accent, opacity: g,
              whiteSpace: "nowrap" }}>{it.text}</div>
          </React.Fragment>
        );
      })}
    </div>
  );
};

// Dots that pop in one by one: "10 germs for every cell" as ten dots against one.
const Count: React.FC<{ shot: Extract<Shot, { kind: "count" }> }> = ({ shot }) => {
  const frame = useCurrentFrame();
  const n = shot.groups.length;
  const colW = W / n;
  const total = shot.groups.reduce((a, g) => a + g.n, 0);
  const per = Math.max(0.6, Math.min(3, 50 / Math.max(total, 1))); // frames between dots
  let k = 0;
  return (
    <div style={{ position: "absolute", inset: 0 }}>
      {shot.groups.map((g, gi) => {
        const cols = g.n > 30 ? 8 : g.n > 12 ? 6 : g.n > 4 ? 4 : Math.max(1, g.n);
        const size = Math.min(70, (colW - 40) / cols - 10);
        const x0 = L + colW * gi + (colW - cols * (size + 10)) / 2;
        return (
          <React.Fragment key={gi}>
            <div style={{ position: "absolute", left: L + colW * gi, width: colW, top: TOP + 10, textAlign: "center", fontFamily: fonts.display,
              fontWeight: 700, fontSize: 42, color: colors.ink }}>{g.label}</div>
            <div style={{ position: "absolute", left: L + colW * gi, width: colW, top: TOP + 64, textAlign: "center", fontFamily: fonts.mono,
              fontSize: 32, color: colors.accent }}>{g.text}</div>
            {Array.from({ length: g.n }).map((_, i) => {
              const at = 8 + (k++) * per;
              const s = spring({ frame: frame - at, fps: 30, config: { damping: 11, mass: 0.5 } });
              return (
                <div key={i} style={{ position: "absolute", left: x0 + (i % cols) * (size + 10), top: TOP + 130 + Math.floor(i / cols) * (size + 10),
                  width: size, height: size, transform: `scale(${s})`, display: "flex", alignItems: "center", justifyContent: "center" }}>
                  {g.icon ? <ShotIcon name={g.icon} size={size} color={gi === n - 1 ? colors.accent : colors.ink} />
                    : <div style={{ width: size * 0.8, height: size * 0.8, borderRadius: "50%", background: gi === n - 1 ? colors.accent : colors.ink }} />}
                </div>
              );
            })}
          </React.Fragment>
        );
      })}
      {shot.each ? <div style={{ position: "absolute", left: L, right: L, top: TOP + H - 44, textAlign: "center", fontFamily: fonts.mono, fontSize: 28,
        letterSpacing: 2, color: colors.muted }}>{shot.each.toUpperCase()}</div> : null}
    </div>
  );
};

// A line that draws itself, with years dropping onto it; "now" pulses.
const Timeline: React.FC<{ shot: Extract<Shot, { kind: "timeline" }> }> = ({ shot }) => {
  const frame = useCurrentFrame();
  const pts = shot.points;
  const y = TOP + 310;
  const x = (i: number) => L + 60 + (i * (W - 120)) / Math.max(1, pts.length - 1);
  const draw = ease(interpolate(frame, [0, 30], [0, 1], clamp));
  return (
    <div style={{ position: "absolute", inset: 0 }}>
      <svg width={1080} height={1920} style={{ position: "absolute", left: 0, top: 0 }}>
        <line x1={L} y1={y} x2={L + W * draw} y2={y} stroke={colors.ink} strokeWidth={5} strokeLinecap="round" />
        {pts.map((_, i) => {
          const s = spring({ frame: frame - 8 - i * 7, fps: 30, config: { damping: 10, mass: 0.5 } });
          const now = shot.now === i;
          return (
            <g key={i}>
              {now ? <circle cx={x(i)} cy={y} r={34 + Math.sin(frame / 8) * 6} fill={colors.accent} opacity={0.2 * s} /> : null}
              <circle cx={x(i)} cy={y} r={16 * s} fill={now ? colors.accent : colors.ink} />
            </g>
          );
        })}
      </svg>
      {pts.map((p, i) => {
        const s = spring({ frame: frame - 8 - i * 7, fps: 30, config: { damping: 12 } });
        const up = i % 2 === 0;
        const w = Math.min(300, (W / pts.length) * 1.7);
        return (
          <div key={i} style={{ position: "absolute", left: Math.max(L - 10, Math.min(x(i) - w / 2, L + W - w + 10)), width: w, top: up ? y - 190 : y + 44,
            textAlign: "center", opacity: s, transform: `translateY(${(1 - s) * (up ? -30 : 30)}px)` }}>
            <div style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: 52, color: shot.now === i ? colors.accent : colors.ink }}>{p.year}</div>
            <div style={{ fontFamily: fonts.display, fontSize: 32, lineHeight: 1.12, color: colors.muted }}>{p.label}</div>
          </div>
        );
      })}
    </div>
  );
};

// Cause and effect: icons that appear in order, joined by arrows that draw between them.
const Steps: React.FC<{ shot: Extract<Shot, { kind: "steps" }> }> = ({ shot }) => {
  const frame = useCurrentFrame();
  const n = shot.items.length;
  const rowH = Math.min(190, (H - 20) / n);
  return (
    <div style={{ position: "absolute", inset: 0 }}>
      {shot.items.map((it, i) => {
        const at = i * 14;
        const s = spring({ frame: frame - at, fps: 30, config: { damping: 12, mass: 0.6 } });
        const y = TOP + 10 + i * rowH;
        const arrow = ease(interpolate(frame, [at + 8, at + 18], [0, 1], clamp));
        return (
          <React.Fragment key={i}>
            <div style={{ position: "absolute", left: L + 40, top: y, width: rowH - 30, height: rowH - 30, borderRadius: 24, background: CARD,
              border: `2px solid ${i === n - 1 ? colors.accent : colors.faint}`, display: "flex", alignItems: "center", justifyContent: "center",
              transform: `scale(${s})` }}>
              <ShotIcon name={it.icon} size={(rowH - 30) * 0.62} />
            </div>
            <div style={{ position: "absolute", left: L + 40 + rowH + 6, top: y + (rowH - 30) / 2 - 30, right: L, fontFamily: fonts.display, fontWeight: 700,
              fontSize: 46, lineHeight: 1.1, color: i === n - 1 ? colors.accent : colors.ink, opacity: s, transform: `translateX(${(1 - s) * 40}px)` }}>{it.label}</div>
            {i < n - 1 ? (
              <svg width={1080} height={1920} style={{ position: "absolute", left: 0, top: 0 }}>
                <line x1={L + 40 + (rowH - 30) / 2} y1={y + rowH - 26} x2={L + 40 + (rowH - 30) / 2} y2={y + rowH - 26 + 22 * arrow}
                  stroke={colors.accent} strokeWidth={5} strokeLinecap="round" />
                {arrow > 0.9 ? <path d={`M${L + 40 + (rowH - 30) / 2 - 10},${y + rowH - 12} l10,10 l10,-10`} fill="none" stroke={colors.accent} strokeWidth={5} /> : null}
              </svg>
            ) : null}
          </React.Fragment>
        );
      })}
    </div>
  );
};

// A planet cut open: its real face, then a wedge sweeps open to show the layers, outside in. Gas giants have no
// hard edges between layers, gas swirls in the outer ones, and a fuzzy core blurs into what is around it.
const Layers: React.FC<{ shot: Extract<Shot, { kind: "layers" }> }> = ({ shot }) => {
  const frame = useCurrentFrame();
  const n = shot.items.length;
  const named = String(shot.name ?? "").toLowerCase().split(/\s+/).find((w) => (PLANETS as readonly string[]).includes(w));
  const body = shot.body && shot.body !== "generic" ? shot.body : named ?? "generic";
  const inside = INSIDES[body] ?? { colors: ["#C98A4B", "#E0A458", "#F2C46D", "#FFE29A", "#FFF6D6"], gas: false };
  const cx = 330;
  const cy = TOP + 330;
  const R = 268;
  const open = ease(interpolate(frame, [8, 36], [0, 1], clamp));
  const a1 = -Math.PI / 2;
  const a2 = a1 + open * (Math.PI / 2);
  const radius = (k: number) => R * Math.pow(1 - k / n, inside.gas ? 0.8 : 1);
  const colorOf = (k: number) => inside.colors[Math.round((k * (inside.colors.length - 1)) / Math.max(1, n - 1))];
  const wedge = (r: number) => `M${cx},${cy} L${cx + r * Math.cos(a1)},${cy + r * Math.sin(a1)} A${r},${r} 0 0 1 ${cx + r * Math.cos(a2)},${cy + r * Math.sin(a2)} Z`;
  const fuzzy = (k: number) => k === n - 1 && (inside.gas || /fuzzy|soft|blur/i.test(shot.items[k].label));
  const labelY = (k: number) => TOP + 50 + (k * (H - 150)) / Math.max(1, n - 1);
  return (
    <div style={{ position: "absolute", inset: 0 }}>
      <svg width={1080} height={1920} style={{ position: "absolute", left: 0, top: 0 }}>
        <defs>
          <filter id="fuzz" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="9" /></filter>
          <clipPath id="cut"><path d={wedge(R)} /></clipPath>
        </defs>
        <circle cx={cx} cy={cy} r={R + 24} fill={colors.accent} opacity={0.08} />
        <PlanetFace id={body} x={cx} y={cy} r={R} frame={frame} uid="layers" />
        {open > 0.01 ? (
          <g>
            {shot.items.map((_, k) => (
              <path key={k} d={wedge(radius(k))} fill={colorOf(k)} filter={fuzzy(k) ? "url(#fuzz)" : undefined} />
            ))}
            {/* Gas giants: soft, dashed boundaries and swirling gas, not hard shells */}
            <g clipPath="url(#cut)">
              {inside.gas ? shot.items.map((_, k) => k === 0 ? null : (
                <circle key={`b${k}`} cx={cx} cy={cy} r={radius(k)} fill="none" stroke="#FFFFFF" strokeOpacity={0.35} strokeWidth={3} strokeDasharray="6 10" />
              )) : shot.items.map((_, k) => k === 0 ? null : (
                <circle key={`b${k}`} cx={cx} cy={cy} r={radius(k)} fill="none" stroke="#000" strokeOpacity={0.25} strokeWidth={3} />
              ))}
              {inside.gas ? Array.from({ length: 40 }).map((_, i) => {
                const k = i % Math.max(1, n - 1);
                const rr = radius(k) - (radius(k) - radius(k + 1)) * (0.2 + 0.6 * ((i * 0.37) % 1));
                const ang = a1 + (((frame * (0.006 + (i % 5) * 0.002) + i * 0.13) % 1) * Math.PI) / 2;
                return <ellipse key={`g${i}`} cx={cx + rr * Math.cos(ang)} cy={cy + rr * Math.sin(ang)} rx={9} ry={3.5} fill="#FFFFFF" opacity={0.3}
                  transform={`rotate(${(ang * 180) / Math.PI + 90} ${cx + rr * Math.cos(ang)} ${cy + rr * Math.sin(ang)})`} />;
              }) : null}
            </g>
            {/* The two cut faces catch a little shadow, so the wedge reads as a hole */}
            <path d={`M${cx},${cy} L${cx + R * Math.cos(a1)},${cy + R * Math.sin(a1)}`} stroke="#000" strokeOpacity={0.45} strokeWidth={6} />
            <path d={`M${cx},${cy} L${cx + R * Math.cos(a2)},${cy + R * Math.sin(a2)}`} stroke="#000" strokeOpacity={0.45} strokeWidth={6} />
          </g>
        ) : null}
        {shot.items.map((_, k) => {
          const rMid = (radius(k) + (k === n - 1 ? 0 : radius(k + 1))) / 2;
          const ang = -Math.PI / 4 + (k - (n - 1) / 2) * 0.12;
          const g = interpolate(frame, [30 + k * 6, 42 + k * 6], [0, 1], clamp);
          return <path key={k} d={`M${cx + rMid * Math.cos(ang)},${cy + rMid * Math.sin(ang)} L700,${labelY(k) + 24}`} stroke={colors.ink}
            strokeOpacity={0.7 * g} strokeWidth={2.5} fill="none" />;
        })}
      </svg>
      {shot.items.map((it, k) => {
        const g = interpolate(frame, [30 + k * 6, 42 + k * 6], [0, 1], clamp);
        return (
          <div key={k} style={{ position: "absolute", left: 712, right: L - 40, top: labelY(k), opacity: g, transform: `translateX(${(1 - g) * 20}px)`,
            display: "flex", alignItems: "center", gap: 12 }}>
            <div style={{ width: 22, height: 22, flex: "none", borderRadius: 6, background: colorOf(k), border: "2px solid rgba(255,255,255,0.4)" }} />
            <div style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: 36, lineHeight: 1.08, color: k === n - 1 ? colors.accent : colors.ink }}>{it.label}</div>
          </div>
        );
      })}
      {shot.name ? <div style={{ position: "absolute", left: cx - 220, width: 440, top: cy + R + 26, textAlign: "center", fontFamily: fonts.mono, fontSize: 30,
        letterSpacing: 4, color: colors.muted }}>{shot.name.toUpperCase()}</div> : null}
    </div>
  );
};

// Real photographs, like a documentary's b-roll: they fill the middle of the screen and drift slowly. A storm photo
// turns gently around its eye, the way that storm really spins. Library: video/public/photos (all public domain).
export const PHOTOS: Record<string, { file: string; caption: string; credit: string; eye: [number, number]; spin: number }> = {
  "hurricane-north": { file: "photos/hurricane-isabel-north.jpg", caption: "Hurricane Isabel, north of the equator", credit: "NASA · seen from the space station", eye: [0.54, 0.5], spin: -1 },
  "cyclone-south": { file: "photos/cyclone-catarina-south.jpg", caption: "Cyclone Catarina, south of the equator", credit: "NASA · seen from the space station", eye: [0.48, 0.32], spin: 1 },
};

// A picture found for this reel, filmed like a documentary: the camera keeps pushing in towards the spot the beat is
// about, and circles, arrows and traced lines draw themselves onto the picture, then keep a slow pulse.
const FRAME_TOP = 515; // under a two-line headline
const FRAME_H = 860;
const MoviePhoto: React.FC<{ shot: Extract<Shot, { kind: "photo" }>; frames: number }> = ({ shot, frames }) => {
  const frame = useCurrentFrame();
  const w = shot.w ?? 1600;
  const h = shot.h ?? 1200;
  const [fx, fy] = shot.focus ?? [0.5, 0.5];
  const t = interpolate(frame, [0, Math.max(30, frames)], [0, 1], clamp);
  const go = ease(t);
  const base = Math.max(1080 / w, FRAME_H / h);
  const S = base * (1.06 + 0.32 * go); // never stops moving: a steady push-in over the whole beat
  const half = [1080 / (2 * S), FRAME_H / (2 * S)];
  const keep = (v: number, lo: number, hi: number) => (lo > hi ? (lo + hi) / 2 : Math.min(hi, Math.max(lo, v)));
  const cx = keep(w / 2 + (fx * w - w / 2) * (0.25 + 0.75 * go), half[0], w - half[0]);
  const cy = keep(h / 2 + (fy * h - h / 2) * (0.25 + 0.75 * go), half[1], h - half[1]);
  const fadeIn = interpolate(frame, [0, 8], [0, 1], clamp);
  const ink = colors.accent;
  const sw = 7 / S; // strokes keep their screen size while the picture grows
  // Labels are placed on the screen, not on the picture: always fully on screen, and on the far side of their
  // arrow, so a line never runs through the words.
  const toScreen = (x: number, y: number) => [540 + (x * w - cx) * S, FRAME_H / 2 + (y * h - cy) * S];
  const chips = (shot.marks ?? []).flatMap((m, k) => {
    const at = 10 + k * 16;
    const show = interpolate(frame, [at + 12, at + 22], [0, 1], clamp);
    if (!m.label || show <= 0) return [];
    const width = m.label.length * 21 + 32;
    let [x, y] = toScreen(m.points[m.points.length - 1][0], m.points[m.points.length - 1][1]);
    let left = true; // the chip starts at x (extends right) or ends at x (extends left)
    if (m.type === "circle") {
      const r = (m.r ?? 0.08) * Math.min(w, h) * S * 0.75;
      [x, y] = toScreen(m.points[0][0], m.points[0][1]);
      if (x < 0 || x > 1080 || y < 0 || y > FRAME_H) return []; // the circle has left the screen: so does its label
      left = x + r + width < 1040;
      x = left ? x + r : x - r;
      y -= r + 20;
    } else if (m.type === "arrow") {
      const [tx, ty] = toScreen(m.points[0][0], m.points[0][1]);
      const [hx, hy] = toScreen(m.points[1][0], m.points[1][1]);
      left = hx < tx; // the arrow points left: the words go to the right of its tail, and the other way round
      x = tx + (left ? 12 : -12);
      y = hy > ty ? ty - 62 : ty + 12;
    } else {
      left = x + width < 1040;
      x += left ? 14 : -14;
    }
    const x0 = Math.min(1040 - width, Math.max(40, left ? x : x - width));
    const y0 = Math.min(FRAME_H - 270, Math.max(70, y)); // clear of the caption and credit at the bottom
    return [{ k, x0, y0, show, text: m.label }];
  });
  return (
    <div style={{ position: "absolute", left: 0, right: 0, top: FRAME_TOP, height: FRAME_H, overflow: "hidden", opacity: fadeIn,
      WebkitMaskImage: "linear-gradient(180deg, transparent 0%, black 7%, black 90%, transparent 100%)", maskImage: "linear-gradient(180deg, transparent 0%, black 7%, black 90%, transparent 100%)" }}>
      <div style={{ position: "absolute", left: 0, top: 0, width: w, height: h, transformOrigin: "0 0",
        transform: `translate(${540 - cx * S}px, ${FRAME_H / 2 - cy * S}px) scale(${S})` }}>
        <Img src={staticFile(shot.file!)} style={{ width: w, height: h, display: "block" }} />
        <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} style={{ position: "absolute", left: 0, top: 0, overflow: "visible" }}>
          {(shot.marks ?? []).map((m, k) => {
            const at = 10 + k * 16;
            const draw = ease(interpolate(frame, [at, at + 20], [0, 1], clamp));
            if (draw <= 0) return null;
            const pulse = 1 + 0.04 * Math.sin((frame - at) / 6);
            const P = m.points.map(([x, y]) => [x * w, y * h]);
            let d = "";
            if (m.type === "circle") {
              const r = (m.r ?? 0.08) * Math.min(w, h) * pulse;
              const [x, y] = P[0];
              d = `M ${x + r} ${y} A ${r} ${r} 0 1 1 ${x + r - 0.01} ${y - 0.5}`;
            } else if (m.type === "arrow") {
              d = "M " + P.map((p) => p.join(" ")).join(" L ");
            } else {
              d = "M " + P.map((p) => p.join(" ")).join(" L ");
            }
            const [ax, ay] = P[P.length - 1];
            const [bx, by] = P[P.length - 2] ?? P[0];
            const ang = Math.atan2(ay - by, ax - bx);
            const head = 26 / S;
            return (
              <g key={k}>
                <path d={d} fill="none" stroke="rgba(0,0,0,0.45)" strokeWidth={sw * 2.2} strokeLinecap="round" strokeLinejoin="round" pathLength={1} strokeDasharray={`${draw} 1`} />
                <path d={d} fill="none" stroke={ink} strokeWidth={sw} strokeLinecap="round" strokeLinejoin="round" pathLength={1} strokeDasharray={`${draw} 1`} />
                {m.type === "arrow" && draw > 0.95 ? (
                  <path d={`M ${ax} ${ay} L ${ax - head * Math.cos(ang - 0.5)} ${ay - head * Math.sin(ang - 0.5)} M ${ax} ${ay} L ${ax - head * Math.cos(ang + 0.5)} ${ay - head * Math.sin(ang + 0.5)}`}
                    stroke={ink} strokeWidth={sw} strokeLinecap="round" fill="none" />
                ) : null}
              </g>
            );
          })}
        </svg>
      </div>
      {chips.map((c) => (
        <div key={c.k} style={{ position: "absolute", left: c.x0, top: c.y0, opacity: c.show, transform: `translateY(${(1 - c.show) * 10}px)`,
          background: "rgba(10,12,16,0.86)", border: `2px solid ${ink}`, borderRadius: 10, padding: "6px 14px", whiteSpace: "nowrap",
          fontFamily: fonts.display, fontWeight: 700, fontSize: 34, color: colors.ink }}>{c.text}</div>
      ))}
      <div style={{ position: "absolute", left: 40, right: 40, bottom: 56, display: "flex", flexDirection: "column", gap: 6 }}>
        {shot.caption ? <div style={{ alignSelf: "flex-start", background: "rgba(10,12,16,0.82)", borderRadius: 12, padding: "10px 18px", fontFamily: fonts.display,
          fontWeight: 700, fontSize: 36, color: colors.ink }}>{shot.caption}</div> : null}
        {shot.credit ? <div style={{ alignSelf: "flex-start", fontFamily: fonts.mono, fontSize: 20, letterSpacing: 1, color: colors.ink, opacity: 0.75, maxWidth: 1000, whiteSpace: "normal",
          textShadow: "0 2px 6px #000" }}>{shot.credit.toUpperCase()}</div> : null}
      </div>
    </div>
  );
};

const Photo: React.FC<{ shot: Extract<Shot, { kind: "photo" }>; frames: number }> = ({ shot, frames }) => {
  const frame = useCurrentFrame();
  if (shot.file) return <MoviePhoto shot={shot} frames={frames} />;
  const p = PHOTOS[shot.photo ?? ""];
  if (!p) return null;
  const s = spring({ frame, fps: 30, config: { damping: 16 } });
  const turn = p.spin * frame * 0.06; // degrees: slow, but you can see which way it goes
  const zoom = 1.18 + frame * 0.0012;
  const h = 760;
  return (
    <div style={{ position: "absolute", left: 0, right: 0, top: TOP - 40, height: h, overflow: "hidden", opacity: Math.min(1, s * 1.4),
      WebkitMaskImage: "linear-gradient(180deg, transparent 0%, black 8%, black 88%, transparent 100%)", maskImage: "linear-gradient(180deg, transparent 0%, black 8%, black 88%, transparent 100%)" }}>
      <div style={{ position: "absolute", left: 540 - p.eye[0] * 1700, top: h / 2 - p.eye[1] * 1125, width: 1700, height: 1125,
        transform: `rotate(${turn}deg) scale(${zoom})`, transformOrigin: `${p.eye[0] * 100}% ${p.eye[1] * 100}%` }}>
        <Img src={staticFile(p.file)} style={{ width: 1700, height: 1125 }} />
      </div>
      <div style={{ position: "absolute", left: 40, right: 40, bottom: 40, display: "flex", flexDirection: "column", gap: 6 }}>
        <div style={{ alignSelf: "flex-start", background: "rgba(10,12,16,0.82)", borderRadius: 12, padding: "10px 18px", fontFamily: fonts.display, fontWeight: 700,
          fontSize: 36, color: colors.ink }}>{shot.caption || p.caption}</div>
        <div style={{ alignSelf: "flex-start", fontFamily: fonts.mono, fontSize: 22, letterSpacing: 2, color: colors.ink, opacity: 0.75, textShadow: "0 2px 6px #000" }}>
          {p.credit.toUpperCase()}</div>
      </div>
    </div>
  );
};

// Earth's tilt and the Sun's light: why one half has summer while the other has winter.
const Tilt: React.FC<{ shot: Extract<Shot, { kind: "tilt" }> }> = ({ shot }) => {
  const frame = useCurrentFrame();
  const cx = 640;
  const cy = TOP + 300;
  const R = 220;
  const lean = shot.light === "south" ? 23.4 : -23.4; // north tips toward the Sun on the left
  const g = ease(interpolate(frame, [0, 24], [0, 1], clamp));
  const rays = ease(interpolate(frame, [12, 40], [0, 1], clamp));
  const spin = (frame * 1.6) % 60;
  const rad = (lean * Math.PI) / 180;
  // Where the Sun is straight overhead: the tropic on the summer side.
  const sub = shot.light === "both" ? 0 : (shot.light === "south" ? 1 : -1) * Math.sin((23.4 * Math.PI) / 180);
  const rows = [-0.75, -0.45, -0.15, 0.15, 0.45, 0.75];
  return (
    <div style={{ position: "absolute", inset: 0 }}>
      <svg width={1080} height={1920} style={{ position: "absolute", left: 0, top: 0 }}>
        <defs>
          <radialGradient id="sunGlow"><stop offset="0%" stopColor="#FFE7A8" stopOpacity="0.95" /><stop offset="100%" stopColor="#FF9A2E" stopOpacity="0" /></radialGradient>
          <linearGradient id="dayNight" x1="0" x2="1"><stop offset="45%" stopColor="#3C8BD9" /><stop offset="60%" stopColor="#0B2238" /></linearGradient>
          <clipPath id="earthClip"><circle cx={cx} cy={cy} r={R} /></clipPath>
        </defs>
        <circle cx={-90} cy={cy} r={430} fill="url(#sunGlow)" opacity={g} />
        {rows.map((r, i) => {
          const y = cy + r * R;
          const hit = cx - Math.sqrt(Math.max(0, 1 - r * r)) * R;
          return <line key={i} x1={40} y1={y} x2={40 + (hit - 40) * rays} y2={y} stroke="#FFE7A8" strokeWidth={4} strokeDasharray="18 12"
            strokeDashoffset={-frame * 3} opacity={0.75} />;
        })}
        <g opacity={g}>
          <circle cx={cx} cy={cy} r={R} fill="url(#dayNight)" />
          <g clipPath="url(#earthClip)" transform={`rotate(${lean} ${cx} ${cy})`}>
            {Array.from({ length: 7 }).map((_, i) => {
              const x = cx - R + ((i * 60 + spin) % 420) - 30;
              return <ellipse key={i} cx={cx} cy={cy} rx={Math.abs(x - cx)} ry={R} fill="none" stroke="#BFEAFF" strokeOpacity={0.18} strokeWidth={2} />;
            })}
            <line x1={cx - R} y1={cy} x2={cx + R} y2={cy} stroke="#BFEAFF" strokeOpacity={0.5} strokeWidth={2} strokeDasharray="8 8" />
            {/* The summer half glows warm */}
            {shot.light !== "both" ? (
              <rect x={cx - R} y={shot.light === "south" ? cy : cy - R} width={2 * R} height={R} fill="#FF9A2E" opacity={0.22 + Math.sin(frame / 12) * 0.04} />
            ) : null}
          </g>
          {/* Straight-down light makes a small hot spot where the Sun is overhead */}
          <ellipse cx={cx - Math.sqrt(1 - sub * sub) * R * 0.92} cy={cy + sub * R} rx={22} ry={34} fill="#FFF3B0" opacity={rays * (0.8 + Math.sin(frame / 6) * 0.15)} />
          <line x1={cx + Math.sin(rad) * (R + 70)} y1={cy - Math.cos(rad) * (R + 70)} x2={cx - Math.sin(rad) * (R + 70)} y2={cy + Math.cos(rad) * (R + 70)}
            stroke={colors.ink} strokeWidth={5} strokeLinecap="round" />
          <circle cx={cx + Math.sin(rad) * (R + 70)} cy={cy - Math.cos(rad) * (R + 70)} r={9} fill={colors.ink} />
        </g>
      </svg>
      {shot.light !== "both" ? (
        <>
          <div style={{ position: "absolute", left: cx + R + 24, top: (shot.light === "south" ? cy + R * 0.45 : cy - R * 0.62), fontFamily: fonts.mono,
            fontSize: 30, letterSpacing: 2, color: "#FFD08A", opacity: rays }}>SUMMER</div>
          <div style={{ position: "absolute", left: cx + R + 24, top: (shot.light === "south" ? cy - R * 0.62 : cy + R * 0.45), fontFamily: fonts.mono,
            fontSize: 30, letterSpacing: 2, color: "#9AD4FF", opacity: rays }}>WINTER</div>
        </>
      ) : null}
      <div style={{ position: "absolute", left: L, top: TOP + H - 60, fontFamily: fonts.mono, fontSize: 28, letterSpacing: 2, color: colors.muted, opacity: g }}>
        SUNLIGHT →</div>
      <div style={{ position: "absolute", right: L, top: TOP - 4, fontFamily: fonts.mono, fontSize: 28, letterSpacing: 2, color: colors.muted, opacity: g }}>
        TILT 23.4°</div>
    </div>
  );
};

export const ShotView: React.FC<{ shot?: Shot; frames: number }> = ({ shot, frames }) => {
  const frame = useCurrentFrame();
  if (!shot) return null;
  const out = interpolate(frame, [frames, frames + 4], [1, 0], clamp);
  const body = (() => {
    switch (shot.kind) {
      case "cards": return <Cards shot={shot} />;
      case "person": return <Person shot={shot} />;
      case "compare": return <Compare shot={shot} />;
      case "count": return <Count shot={shot} />;
      case "timeline": return <Timeline shot={shot} />;
      case "steps": return <Steps shot={shot} />;
      case "layers": return <Layers shot={shot} />;
      case "tilt": return <Tilt shot={shot} />;
      case "photo": return <Photo shot={shot} frames={frames} />;
      default: return null;
    }
  })();
  return <div style={{ position: "absolute", inset: 0, opacity: out }}>{body}</div>;
};

// A comic sound word that slams in and shakes ("SLAM!", "BOOM!").
export const Pop: React.FC<{ text?: string; low?: boolean }> = ({ text, low }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (!text) return null;
  const s = spring({ frame: frame - 6, fps, config: { damping: 7, mass: 0.6 } });
  const shake = frame < 20 ? Math.sin(frame * 2.3) * (20 - frame) * 0.4 : 0;
  return (
    <div style={{ position: "absolute", left: 0, right: 0, top: low ? 1040 : 980, display: "flex", justifyContent: "center", pointerEvents: "none" }}>
      <div style={{ fontFamily: fonts.display, fontWeight: 800, fontSize: 132, letterSpacing: 2, color: "#FFC93C", WebkitTextStroke: "5px #14100A",
        textShadow: "0 8px 0 #14100A", transform: `translateX(${shake}px) rotate(-7deg) scale(${interpolate(s, [0, 1], [2.4, 1])})`, opacity: Math.min(1, s * 2) }}>
        {text}
      </div>
    </div>
  );
};
