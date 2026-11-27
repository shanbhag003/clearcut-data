import React from "react";
import { AbsoluteFill, Audio, interpolate, Sequence, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import type { CalculateMetadataFunction } from "remotion";
import { Captions } from "./components/Captions";
import { Background, Header } from "./components/common";
import { SceneView } from "./scenes";
import { beatFrames, StoryReel } from "./story/StoryReel";
import { FPS, themeStyle } from "./theme";
import type { Scene, Storyboard } from "./types";

const DEFAULT_SCENE_FRAMES = 4 * FPS;
// Narration ends, then the scene holds briefly before cutting.
const TAIL_FRAMES = 12;

const sceneFrames = (scene: Scene) =>
  scene.type === "beat" ? beatFrames(scene) : (scene.durationInFrames ?? DEFAULT_SCENE_FRAMES - TAIL_FRAMES) + TAIL_FRAMES;

export const calculateMythTestMetadata: CalculateMetadataFunction<Storyboard> = ({ props }) => ({
  durationInFrames: props.scenes.reduce((sum, s) => sum + sceneFrames(s), 0),
});

// Sound effects per scene type: [frame within the scene, sound, volume].
const SFX: Record<string, (scene: Scene) => [number, string, number][]> = {
  counters: (s) => ("items" in s ? s.items : []).map((_, i) => [14 + i * 16, "tick", 0.5]),
  bars: (s) => ("bars" in s ? s.bars : []).map((_, i) => [14 + i * 5, "tick", 0.25]),
  cards: (s) => ("cards" in s ? s.cards : []).map((_, i) => [14 + i * 9, "pop", 0.55]),
  map: () => [[40, "pop", 0.6]],
  stat: () => [[48, "pop", 0.5]],
  verdict: () => [[8, "thud", 0.8]],
  custom: (s) => ("fallback" in s ? (SFX[s.fallback.type]?.(s.fallback) ?? []) : []),
  ledger: (s) => ("lost" in s ? [...s.lost, ...s.gained] : []).map((_, i) => [14 + i * 14, "tick", 0.5]),
  voices: (s) => ("voices" in s ? s.voices : []).map((_, i) => [10 + i * 22, "pop", 0.45]),
};

const SceneShell: React.FC<{ scene: Scene; frames: number; index: number; sfx: boolean }> = ({ scene, frames, index, sfx }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  // Each cut enters differently (rise, slide in, settle) so the rhythm doesn't feel templated.
  const enter = index === 0 ? 1 : spring({ frame, fps, config: { damping: 18, mass: 0.7 } });
  const style = index % 3;
  const transform =
    style === 0 ? `translateY(${(1 - enter) * 90}px)` : style === 1 ? `translateX(${(1 - enter) * 140}px)` : `scale(${0.9 + 0.1 * enter})`;
  const out = interpolate(frame, [frames - 6, frames], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const effects = sfx ? (SFX[scene.type]?.(scene) ?? []) : [];
  return (
    <AbsoluteFill style={{ opacity: out * Math.min(1, enter * 1.4), transform }}>
      <SceneView scene={scene} />
      <Captions narration={scene.narration} headline={"headline" in scene ? scene.headline : undefined}
        frames={scene.durationInFrames ?? frames - 12} />
      {scene.audio ? <Audio src={staticFile(scene.audio)} /> : null}
      {sfx && index > 0 ? <Audio src={staticFile("sound/whoosh-soft.mp3")} volume={0.3} /> : null}
      {effects.map(([at, name, volume], i) => (
        <Sequence key={i} from={at} layout="none">
          <Audio src={staticFile(`sfx/${name}.wav`)} volume={volume} />
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};

export const MythTest: React.FC<Storyboard> = (props) => {
  if (props.world) return <StoryReel {...props} />;
  const { brand, scenes, theme, sfx = false } = props;
  let from = 0;
  return (
    <AbsoluteFill style={themeStyle(theme)}>
      <Background />
      {scenes.map((scene, i) => {
        const frames = sceneFrames(scene);
        const seq = (
          <Sequence key={i} from={from} durationInFrames={frames} name={`${i}-${scene.type}`}>
            <SceneShell scene={scene} frames={frames} index={i} sfx={sfx} />
          </Sequence>
        );
        from += frames;
        return seq;
      })}
      <Header brand={brand} />
    </AbsoluteFill>
  );
};
