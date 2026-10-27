// Scenes the AI director wrote for the reel being rendered. The pipeline rewrites this file and
// adds one .tsx per custom scene before a render, then puts this empty version back afterwards.
import type React from "react";
import type { Scene } from "../types";

export type CustomProps = {
  /** The template scene this one replaces: every number and label on screen comes from here. */
  data: Exclude<Scene, { type: "custom" }>;
  /** Length of the scene in frames (30 fps). */
  frames: number;
};

export const CUSTOM: Record<string, React.FC<CustomProps>> = {};
