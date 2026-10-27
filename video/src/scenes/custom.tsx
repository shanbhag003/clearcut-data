// AI director scenes: a component written for this reel, with the template scene as a safety net.
import React from "react";
import { AbsoluteFill } from "remotion";
import { CUSTOM } from "../custom";
import { HEIGHT, SAFE } from "../theme";
import type { CustomScene, Scene } from "../types";
import { SceneView } from "./index";

class Guard extends React.Component<{ fallback: React.ReactNode; children: React.ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    return this.state.failed ? this.props.fallback : this.props.children;
  }
}

export const CustomView: React.FC<{ scene: CustomScene }> = ({ scene }) => {
  const Component = CUSTOM[scene.component];
  const fallback = <SceneView scene={scene.fallback as Scene} />;
  if (!Component) return fallback;
  // Clipped to the safe area: a stray element can't slide under the subtitles or the Instagram UI.
  return (
    <Guard fallback={fallback}>
      <AbsoluteFill style={{ clipPath: `inset(${SAFE.top - 40}px 0 ${HEIGHT - SAFE.bottom}px 0)` }}>
        <Component data={scene.fallback} frames={scene.durationInFrames ?? 120} />
      </AbsoluteFill>
    </Guard>
  );
};
