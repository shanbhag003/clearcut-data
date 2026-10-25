import React from "react";
import { Composition } from "remotion";
import { calculateMythTestMetadata, MythTest } from "./MythTest";
import { FPS, HEIGHT, WIDTH } from "./theme";
import type { Storyboard } from "./types";
import sample from "./sample-storyboard.json";

export const Root: React.FC = () => (
  <Composition
    id="MythTest"
    component={MythTest}
    width={WIDTH}
    height={HEIGHT}
    fps={FPS}
    durationInFrames={FPS * 30}
    defaultProps={sample as Storyboard}
    calculateMetadata={calculateMythTestMetadata}
  />
);
