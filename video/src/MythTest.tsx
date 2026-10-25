import React from "react";
import { AbsoluteFill, Audio, interpolate, Sequence, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import type { CalculateMetadataFunction } from "remotion";
import { Background, Header } from "./components/common";
import { SceneView } from "./scenes";
import { FPS, themeStyle } from "./theme";
import type { Scene, Storyboard } from "./types";

const DEFAULT_SCENE_FRAMES = 4 * FPS;
// Narration ends, then the scene holds briefly before cutting.
const TAIL_FRAMES = 12;

const sceneFrames = (scene: Scene) => (scene.durationInFrames ?? DEFAULT_SCENE_FRAMES - TAIL_FRAMES) + TAIL_FRAMES;

export const calculateMythTestMetadata: CalculateMetadataFunction<Storyboard> = ({ props }) => ({
  durationInFrames: props.scenes.reduce((sum, s) => sum + sceneFrames(s), 0),
});

const SceneShell: React.FC<{ scene: Scene; frames: number }> = ({ scene, frames }) => {
  const frame = useCurrentFrame();
  const out = interpolate(frame, [frames - 6, frames], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ opacity: out }}>
      <SceneView scene={scene} />
      {scene.audio ? <Audio src={staticFile(scene.audio)} /> : null}
    </AbsoluteFill>
  );
};

export const MythTest: React.FC<Storyboard> = ({ brand, label, scenes, theme }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  let from = 0;
  return (
    <AbsoluteFill style={themeStyle(theme)}>
      <Background />
      {scenes.map((scene, i) => {
        const frames = sceneFrames(scene);
        const seq = (
          <Sequence key={i} from={from} durationInFrames={frames} name={`${i}-${scene.type}`}>
            <SceneShell scene={scene} frames={frames} />
          </Sequence>
        );
        from += frames;
        return seq;
      })}
      <Header brand={brand} label={label} progress={frame / Math.max(1, durationInFrames - 1)} />
    </AbsoluteFill>
  );
};
