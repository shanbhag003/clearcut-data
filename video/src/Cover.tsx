import React from "react";
import { AbsoluteFill, Img, staticFile } from "remotion";
import { Background, Content, Headline, Mono } from "./components/common";
import { colors, fonts, SAFE, themeStyle } from "./theme";
import type { BeatScene, Storyboard } from "./types";
import { hasWorld, WorldView } from "./worlds/view";

// Story reels: the beat that looks best on a grid. The closest close-up (or an open microscope lens), never the ending.
const coverBeat = (beats: BeatScene[]) => {
  let best = 0;
  let score = -1;
  beats.slice(0, -1).forEach((b, i) => {
    const w = b.world ?? {};
    const filled = w.lens && (w.red || w.bacteria || w.neurons); // an empty lens is a blank disc: never a cover
    const s = (Number(w.zoom) || 1) + (filled ? 2 : 0) + (w.focus && w.focus !== "whole" ? 0.5 : 0) - (b.stat ? 1 : 0) - (b.shot ? 0.3 : 0);
    if (s > score) [best, score] = [i, s];
  });
  return best;
};

/** The reel's cover on the profile grid: the reel's own world, big, with the myth under it and a reason to tap. */
export const Cover: React.FC<Storyboard> = ({ brand, label, scenes, theme, world, worldData, worldFallback, cover, coverKicker }) => {
  if (hasWorld(world, worldFallback)) {
    const beats = scenes as BeatScene[];
    const at = coverBeat(beats);
    // A full sentence reads at a glance on the grid; the opening headline is only a fragment.
    const myth = cover || beats[0]?.headline || "";
    const size = myth.length > 72 ? 74 : myth.length > 50 ? 86 : 104;
    return (
      <AbsoluteFill style={themeStyle(theme)}>
        <Background />
        {/* Instagram's grid shows the middle 1080 x 1440, so everything that matters sits between 240 and 1680 */}
        <AbsoluteFill style={{ transform: "translateY(-60px) scale(1.12)", transformOrigin: "540px 880px" }}>
          <WorldView world={world} fallback={worldFallback} beats={beats.map((b, i) => (i === at ? { ...b, world: { ...b.world, callout: undefined } } : b))} index={at} into={120} frame={120}
            data={worldData ?? {}} />
        </AbsoluteFill>
        <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(14,15,11,0.9) 0%, rgba(14,15,11,0) 22%, rgba(14,15,11,0) 52%, rgba(14,15,11,0.96) 70%)" }} />
        <div style={{ position: "absolute", top: 260, left: SAFE.side, display: "flex", alignItems: "center", gap: 14, fontFamily: fonts.mono, fontSize: 30,
          letterSpacing: 2, color: colors.ink }}>
          <div style={{ width: 22, height: 22, background: colors.brand, borderRadius: 4 }} />
          <span>{brand}</span>
        </div>
        <div style={{ position: "absolute", left: SAFE.side, right: SAFE.side, top: 1190, display: "flex", flexDirection: "column", gap: 22 }}>
          <Mono size={32} color={colors.accent} style={{ letterSpacing: 4 }}>{coverKicker ?? "MYTH OR FACT?"} · {label}</Mono>
          <Headline text={myth} size={size} maxLines={4} still />
        </div>
      </AbsoluteFill>
    );
  }
  const hook = scenes.find((s) => s.type === "hook" || s.type === "beat");
  const headline = hook && "headline" in hook ? hook.headline : "";
  const image = hook && hook.type === "hook" ? hook.image : undefined;
  return (
    <AbsoluteFill style={themeStyle(theme)}>
      <Background />
      {image ? (
        <div style={{ position: "absolute", top: 0, left: 0, width: 1080, height: 1250, overflow: "hidden",
          WebkitMaskImage: "linear-gradient(180deg, transparent 0%, black 14%, black 48%, transparent 80%)", maskImage: "linear-gradient(180deg, transparent 0%, black 14%, black 48%, transparent 80%)" }}>
          <Img src={staticFile(image)} style={{ width: 1080, height: 1080, objectFit: "cover", transform: "scale(1.12) translateY(90px)" }} />
          <div style={{ position: "absolute", inset: 0, background: "linear-gradient(180deg, rgba(14,15,11,0) 40%, rgba(14,15,11,0.55) 75%)" }} />
        </div>
      ) : null}
      <div
        style={{
          position: "absolute",
          top: 200,
          left: SAFE.side,
          right: SAFE.side,
          display: "flex",
          justifyContent: "space-between",
          fontFamily: fonts.mono,
          fontSize: 30,
          letterSpacing: 2,
          color: colors.muted,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
          <div style={{ width: 22, height: 22, background: colors.brand, borderRadius: 4 }} />
          <span style={{ color: colors.ink }}>{brand}</span>
        </div>
      </div>
      <Content justify={image ? "flex-end" : "center"}>
        <Mono size={34} color={colors.accent} style={{ letterSpacing: 4 }}>
          {label} · THE CLAIM
        </Mono>
        <Headline text={headline} size={128} maxLines={5} still />
        <div
          style={{
            alignSelf: "flex-start",
            border: `4px solid ${colors.accent}`,
            borderRadius: 14,
            padding: "14px 26px",
            fontFamily: fonts.mono,
            fontSize: 32,
            letterSpacing: 3,
            color: colors.accent,
          }}
        >
          WE CHECKED THE DATA →
        </div>
      </Content>
    </AbsoluteFill>
  );
};
