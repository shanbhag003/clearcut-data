// The storyboard is the contract between the Python pipeline and the video template.
// Headlines may mark an accent phrase with *asterisks*.

type SceneBase = {
  narration: string;
  /** Path relative to video/public, e.g. "runs/abc/scene-0.wav". */
  audio?: string;
  durationInFrames?: number;
};

export type Counter = {
  value: number;
  decimals?: number;
  prefix?: string;
  suffix?: string;
  label: string;
};

export type HookScene = SceneBase & { type: "hook"; kicker: string; headline: string };
export type CountersScene = SceneBase & { type: "counters"; headline: string; items: Counter[] };
export type BarsScene = SceneBase & {
  type: "bars";
  headline: string;
  unit: string;
  decimals?: number;
  bars: { label: string; value: number; highlight?: boolean }[];
  note?: string;
};
export type WaffleScene = SceneBase & {
  type: "waffle";
  headline: string;
  total: number;
  filled: number;
  filledLabel: string;
  emptyLabel: string;
  note?: string;
};
export type StatScene = SceneBase & { type: "stat"; headline: string; stat: Counter };
export type Verdict = "TRUE" | "MOSTLY TRUE" | "MYTH" | "INCONCLUSIVE";
export type Confidence = "LOW" | "MEDIUM" | "HIGH";
export type VerdictScene = SceneBase & {
  type: "verdict";
  verdict: Verdict;
  confidence: Confidence;
  headline: string;
  sample: string;
  source: string;
};
export type CtaScene = SceneBase & { type: "cta"; headline: string; subline: string };

export type Scene =
  | HookScene
  | CountersScene
  | BarsScene
  | WaffleScene
  | StatScene
  | VerdictScene
  | CtaScene;

export type Storyboard = {
  id: string;
  /** Shown top-right: format + number, e.g. "TESTED #004" or "EXPLAINED #012". */
  label: string;
  brand: string;
  scenes: Scene[];
};
