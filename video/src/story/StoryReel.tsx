// Story mode: one world on screen for the whole reel, with the camera and the world's state changing
// beat by beat, and the words on top: chapter, big headline, stats, stamps, karaoke captions.
import { Pop, ShotView } from "./Shots";
import React from "react";
import { AbsoluteFill, Audio, interpolate, Sequence, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Background, counterText, Headline, Mono } from "../components/common";
import { colors, fonts, SAFE, themeStyle } from "../theme";
import type { BeatScene, Storyboard } from "../types";
import { hasWorld, WorldView } from "../worlds/view";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
export const BEAT_TAIL = 12; // a short breath after each beat, so the idea lands before the next one
export const beatFrames = (b: BeatScene) => (b.durationInFrames ?? 60) + BEAT_TAIL;

/** Short phrases on screen; the word being spoken lights up. No word timestamps from the voice, so
 * time is shared out by word length, which tracks speech closely. */
const Karaoke: React.FC<{ text: string; frames: number }> = ({ text, frames }) => {
  const frame = useCurrentFrame();
  const words = text.split(/\s+/).filter(Boolean);
  const weights = words.map((w) => w.length + 2);
  const total = weights.reduce((a, b) => a + b, 0);
  const at = (Math.min(frame, frames) / frames) * total;
  let spoken = 0;
  let current = 0;
  for (let i = 0; i < words.length; i++) {
    if (at < spoken + weights[i]) {
      current = i;
      break;
    }
    spoken += weights[i];
    current = i;
  }
  // A window of up to 6 words that breaks on punctuation, so lines read as phrases.
  let start = 0;
  for (let i = 0, n = 0; i < current; i++) {
    n++;
    if (n >= 6 || /[.,?!:;]$/.test(words[i])) {
      start = i + 1;
      n = 0;
    }
  }
  let end = start;
  while (end < words.length - 1 && end - start < 5 && !/[.,?!:;]$/.test(words[end])) end++;
  return (
    <div style={{ position: "absolute", left: SAFE.side, right: SAFE.side, top: SAFE.bottom + 26, textAlign: "center",
      fontFamily: fonts.display, fontWeight: 700, fontSize: 50, lineHeight: 1.18, textShadow: "0 2px 18px rgba(0,0,0,0.9)" }}>
      {words.slice(start, end + 1).map((w, i) => {
        const n = start + i;
        return (
          <span key={n} style={{ color: n === current ? colors.accent : n < current ? colors.ink : "rgba(243,238,227,0.45)" }}>
            {w}{" "}
          </span>
        );
      })}
    </div>
  );
};

const Stat: React.FC<{ beat: BeatScene }> = ({ beat }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (!beat.stat) return null;
  const s = spring({ frame: frame - 3, fps, config: { damping: 15 } });
  const count = interpolate(frame, [3, 24], [0, 1], clamp);
  const twoLines = beat.headline.replace(/\*/g, "").length > 17; // a headline can wrap from about 18 characters
  const shown = counterText(beat.stat, 1);
  const size = shown.length > 8 ? 112 : 168; // long stats ("$5.7 TRILLION") stay on one line
  return (
    <div style={{ position: "absolute", left: SAFE.side, right: SAFE.side, top: twoLines ? 524 : 440, textAlign: "center", opacity: Math.min(1, s * 2),
      transform: `scale(${0.8 + 0.2 * s})` }}>
      <div style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: size, lineHeight: 1, letterSpacing: -5, color: colors.accent, whiteSpace: "nowrap",
        textShadow: "0 6px 40px rgba(0,0,0,0.8)" }}>
        {counterText(beat.stat, 1 - Math.pow(1 - count, 3))}
      </div>
      <Mono size={32} color={colors.ink} style={{ letterSpacing: 5, marginTop: 10, textShadow: "0 2px 12px #000" }}>{beat.stat.label}</Mono>
    </div>
  );
};

// Over a shot the stamp lands below it, so it never covers what the shot is showing.
const Stamp: React.FC<{ text?: string; low?: boolean; under?: boolean }> = ({ text, low, under }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (!text) return null;
  const s = spring({ frame: frame - 8, fps, config: { damping: 9, mass: 0.6 } });
  return (
    <div style={{ position: "absolute", left: 0, right: 0, top: under ? 1150 : low ? 770 : 690, display: "flex", justifyContent: "center", opacity: Math.min(1, s * 2) }}>
      <div style={{ border: `9px solid ${colors.false}`, borderRadius: 22, padding: "14px 34px", background: "rgba(14,15,11,0.72)", color: colors.false,
        fontFamily: fonts.display, fontWeight: 700, fontSize: text.length > 14 ? 72 : 92, letterSpacing: -2, textAlign: "center", maxWidth: 880,
        transform: `scale(${interpolate(s, [0, 1], [1.8, 1])}) rotate(${interpolate(s, [0, 1], [-14, -5])}deg)` }}>
        {text}
      </div>
    </div>
  );
};

const QuestionCard: React.FC<{ beat: BeatScene }> = ({ beat }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (!beat.card) return null;
  const s = spring({ frame: frame - 4, fps, config: { damping: 16 } });
  return (
    <div style={{ position: "absolute", left: SAFE.side, right: SAFE.side, top: 900, opacity: s, transform: `translateY(${(1 - s) * 40}px)`,
      background: "rgba(24,26,20,0.94)", border: `2px solid ${colors.faint}`, borderRadius: 26, padding: "30px 34px", display: "flex", flexDirection: "column", gap: 20 }}>
      <div style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: 50, lineHeight: 1.12, color: colors.ink }}>{beat.card.question}</div>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 12 }}>
        {beat.card.options.map((o) => (
          <div key={o} style={{ background: "rgba(243,238,227,0.1)", borderRadius: 12, padding: "10px 18px", fontFamily: fonts.mono, fontSize: 32, color: colors.ink }}>{o}</div>
        ))}
      </div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <Mono size={28} color={colors.accent}>COMMENT BELOW ↓</Mono>
        {beat.card.follow ? <Mono size={28} color={colors.ink}>{beat.card.follow}</Mono> : null}
      </div>
    </div>
  );
};

// Sound design (video/public/sound, made with ElevenLabs): a soft whoosh as the camera moves on each beat, a fast
// swoosh when a card takes the screen, a counter tick for numbers, a deep hit for stamps and pop words, a shimmer on
// the opening, and a quiet background bed for the world the reel is set in.
const sound = (name: string) => staticFile(`sound/${name}.mp3`);
const AMBIENCE: Record<string, string> = { Cosmos: "amb-space", RealEarth: "amb-earth", EarthGlobe: "amb-earth", HumanBody: "amb-body" };

const BeatChrome: React.FC<{ beat: BeatScene; frames: number; sfx: boolean; first: boolean }> = ({ beat, frames, sfx, first }) => (
  <>
    <div style={{ position: "absolute", top: 268, left: SAFE.side, right: SAFE.side, display: "flex", justifyContent: "space-between" }}>
      <Mono size={28} color={colors.ink} style={{ letterSpacing: 5, opacity: 0.8 }}>{beat.chapter.toUpperCase()}</Mono>
      <Mono size={28} color={colors.accent} style={{ letterSpacing: 3, fontWeight: 700 }}>{beat.tag.toUpperCase()}</Mono>
    </div>
    <div style={{ position: "absolute", top: 322, left: SAFE.side, right: SAFE.side }}>
      <Headline text={beat.headline} size={86} maxLines={2} />
    </div>
    <Stat beat={beat} />
    <ShotView shot={beat.shot} frames={beat.durationInFrames ?? frames} />
    <Pop text={beat.pop} low={Boolean(beat.stamp)} />
    <Stamp text={beat.stamp} low={Boolean(beat.stat)} under={Boolean(beat.shot)} />
    <QuestionCard beat={beat} />
    <Karaoke text={beat.narration} frames={beat.durationInFrames ?? frames} />
    {beat.audio ? <Audio src={staticFile(beat.audio)} /> : null}
    {sfx && first ? <Audio src={sound("shimmer")} volume={0.35} /> : null}
    {sfx && !first ? <Audio src={sound(beat.shot ? "whoosh-fast" : "whoosh-soft")} volume={beat.shot ? 0.3 : 0.22} /> : null}
    {sfx && beat.stat ? <Sequence from={4} layout="none"><Audio src={sound("tick")} volume={0.45} /></Sequence> : null}
    {sfx && beat.pop ? <Sequence from={6} layout="none"><Audio src={sound("impact-stamp")} volume={0.7} /></Sequence> : null}
    {sfx && beat.stamp ? <Sequence from={8} layout="none"><Audio src={sound("impact-stamp")} volume={0.75} /></Sequence> : null}
    {sfx && beat.card ? <Sequence from={4} layout="none"><Audio src={sound("pop")} volume={0.45} /></Sequence> : null}
  </>
);

export const StoryReel: React.FC<Storyboard> = ({ brand, scenes, theme, world, worldData, worldFallback, ambience, sfx = false }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const beats = scenes as BeatScene[];
  const starts: number[] = [];
  beats.reduce((at, b, i) => {
    starts[i] = at;
    return at + beatFrames(b);
  }, 0);
  let index = beats.length - 1;
  for (let i = 0; i < beats.length; i++) {
    if (frame < starts[i] + beatFrames(beats[i])) {
      index = i;
      break;
    }
  }
  const verdict = beats.reduce((at, b, i) => (b.stamp ? i : at), -1);
  // Big words need room: the world glides down while a stat or stamp is on screen.
  const room = (b?: BeatScene) => (b?.stat ? 130 : b?.stamp ? 90 : 0);
  const glide = interpolate(frame - starts[index], [0, 18], [0, 1], clamp);
  const worldDrop = room(beats[index - 1]) + (room(beats[index]) - room(beats[index - 1])) * (1 - Math.pow(1 - glide, 3));
  // A shot takes the stage: the world steps back, darker and softer, then returns.
  const dimOf = (b?: BeatScene) => (b?.shot ? 1 : 0);
  const dim = dimOf(beats[index - 1]) + (dimOf(beats[index]) - dimOf(beats[index - 1])) * (1 - Math.pow(1 - glide, 3));
  return (
    <AbsoluteFill style={themeStyle(theme)}>
      <Background />
      {hasWorld(world, worldFallback) ? (
        <AbsoluteFill style={{ transform: `translateY(${worldDrop}px) scale(${1 - dim * 0.06})`, opacity: 1 - dim * 0.9 }}>
          <WorldView world={world} fallback={worldFallback} beats={beats} index={index} into={frame - starts[index]} frame={frame} data={worldData ?? {}} />
        </AbsoluteFill>
      ) : null}
      {/* Top and bottom fall away to dark, so words always read over the world. */}
      <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(14,15,11,1) 0%, rgba(14,15,11,0.97) 16%, rgba(14,15,11,0.88) 24%, rgba(14,15,11,0) 40%, rgba(14,15,11,0) 62%, rgba(14,15,11,1) 73%)" }} />
      {sfx && (ambience || AMBIENCE[worldFallback ?? world ?? ""]) ? (
        <Audio src={sound(ambience || AMBIENCE[worldFallback ?? world ?? ""])} loop volume={0.09} />
      ) : null}
      {/* Tension builds for the two seconds before the verdict stamp lands */}
      {sfx && verdict > 0 ? <Sequence from={Math.max(0, starts[verdict] + 8 - 60)} durationInFrames={62} layout="none"><Audio src={sound("riser")} volume={0.28} /></Sequence> : null}
      {beats.map((b, i) => (
        <Sequence key={i} from={starts[i]} durationInFrames={beatFrames(b)} name={`${i}-${b.chapter}`}>
          <BeatChrome beat={b} frames={beatFrames(b)} sfx={sfx} first={i === 0} />
        </Sequence>
      ))}
      <div style={{ position: "absolute", top: 246, left: SAFE.side, right: SAFE.side, height: 4, background: colors.faint, borderRadius: 2 }}>
        <div style={{ width: `${(frame / durationInFrames) * 100}%`, height: "100%", background: colors.accent, borderRadius: 2 }} />
      </div>
      <div style={{ position: "absolute", top: 200, left: SAFE.side, display: "flex", alignItems: "center", gap: 12, fontFamily: fonts.mono, fontSize: 26,
        letterSpacing: 2, color: colors.ink, opacity: 0.55 }}>
        <div style={{ width: 18, height: 18, background: colors.brand, borderRadius: 4 }} />
        <span>{brand}</span>
      </div>
    </AbsoluteFill>
  );
};
