// Worlds for story mode: the one model that stays on screen for a whole reel.
import type React from "react";
import type { BeatScene } from "../types";
import { Cosmos } from "./Cosmos";
import { EarthGlobe } from "./EarthGlobe";
import { HumanBody } from "./HumanBody";
import { RealEarth } from "./RealEarth";
import { Studio } from "./Studio";

export type WorldProps = {
  beats: BeatScene[];
  /** The beat being spoken, and how many frames into it we are. */
  index: number;
  into: number;
  /** Frames since the reel began (for slow, continuous motion). */
  frame: number;
  /** Geography and verified numbers from the pipeline. */
  data: Record<string, any>;
};

export const WORLDS: Record<string, React.FC<WorldProps>> = { EarthGlobe, Cosmos, HumanBody, RealEarth, Studio };
