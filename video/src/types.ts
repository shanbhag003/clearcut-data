// The storyboard is the contract between the Python pipeline and the video template.
// Headlines may mark an accent phrase with *asterisks*.

type SceneBase = {
  narration: string;
  /** Layout variant, picked per video so the same scene type doesn't always look the same. */
  variant?: number;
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

export type HookScene = SceneBase & { type: "hook"; kicker: string; headline: string; /** Illustration, path in public/. */ image?: string };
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
export type Verdict = "TRUE" | "MOSTLY TRUE" | "MYTH" | "INCONCLUSIVE" | "TRADE-OFF" | "EXPLAINED";
export type Confidence = "LOW" | "MEDIUM" | "HIGH";
export type VerdictScene = SceneBase & {
  type: "verdict";
  verdict: Verdict;
  /** Ignored for TRADE-OFF, which has no confidence meter. */
  confidence: Confidence;
  /** Small line above the stamp; default "VERDICT". */
  kicker?: string;
  headline: string;
  sample: string;
  source: string;
};
export type CtaScene = SceneBase & { type: "cta"; headline: string; subline: string; /** e.g. "FOLLOW @CLEARCUT.DATA" */ follow?: string };
/** One row per year, one cell per week; each cell 0..1 = share of qualifying days that week. */
export type StripesScene = SceneBase & {
  type: "stripes";
  headline: string;
  rows: { label: string; cells: number[] }[];
  legend: string;
  note?: string;
};
/** Recent years as week-by-weekday grids (like a contributions calendar); 1 = qualifying day. */
export type CalendarScene = SceneBase & {
  type: "calendar";
  headline: string;
  years: { label: string; days: number[][] }[]; // days[weekday 0=Mon][week]
  highlightRows: number[];
  filledLabel: string;
  emptyLabel: string;
  note?: string;
};

export type Scene =
  | HookScene
  | CountersScene
  | BarsScene
  | WaffleScene
  | StatScene
  | VerdictScene
  | CtaScene
  | StripesScene
  | CalendarScene
  | MapScene
  | CardsScene
  | LedgerScene
  | VoicesScene
  | PointScene
  | CustomScene
  | BeatScene;

/** Story mode: one beat of a reel where a single world stays on screen throughout. */
export type BeatScene = SceneBase & {
  type: "beat";
  chapter: string;
  /** Top right: a year or a date. */
  tag: string;
  headline: string;
  stat?: Counter;
  stamp?: string;
  /** The closing question. */
  card?: { question: string; options: string[]; follow?: string };
  /** What the world should look like during this beat (each world defines its own fields). */
  world?: Record<string, any>;
  /** An explainer that takes over the middle of the screen for this beat, with the world dimmed behind. */
  shot?: Shot;
  /** A comic sound word, e.g. "BOOM!". */
  pop?: string;
};
/** Numbers in shots arrive checked and formatted ("text"); "value" only sets sizes. */
export type Shot =
  | { kind: "cards"; items: { icon: string; tag?: string; label: string }[] }
  | { kind: "person"; name: string; role: string; note?: string }
  | { kind: "compare"; mode: "bars" | "sizes" | "race"; items: { label: string; value: number; text: string; icon?: string }[] }
  | { kind: "count"; groups: { label: string; n: number; text: string; icon?: string }[]; each?: string }
  | { kind: "timeline"; points: { year: string; label: string }[]; now?: number }
  | { kind: "steps"; items: { icon: string; label: string }[] }
  | { kind: "layers"; items: { label: string }[]; name?: string; body?: string }
  | { kind: "tilt"; light: "north" | "south" | "both" }
  | { kind: "photo"; photo?: string; caption?: string; file?: string; w?: number; h?: number; credit?: string;
      focus?: [number, number]; marks?: PhotoMark[] };
/** A mark drawn onto a photo, in fractions of the picture (0-1). */
export type PhotoMark = { type: "circle" | "arrow" | "path"; points: [number, number][]; r?: number; label?: string };
/** EXPLAINED: one plain-language point, with the site it was checked on. */
export type PointScene = SceneBase & { type: "point"; kicker: string; headline: string; body: string; icon: string; source: string };
/** AI director: a component written for this reel (video/src/custom/), drawing `fallback`'s data.
 * If the component is missing or throws, `fallback` is shown instead. */
export type CustomScene = SceneBase & { type: "custom"; component: string; fallback: Exclude<Scene, CustomScene> };

/** EXPLAINED: what a decision costs vs what it buys. */
export type LedgerScene = SceneBase & { type: "ledger"; headline: string; lostLabel: string; gainedLabel: string; lost: Counter[]; gained: Counter[] };
/** EXPLAINED: verified quotes from each side. */
export type VoicesScene = SceneBase & {
  type: "voices";
  headline: string;
  voices: { who: string; side: "for" | "against"; says: string; source: string }[];
};

/** Country outline (SVG paths in a width x height box) with the city marked. */
export type MapScene = SceneBase & {
  type: "map";
  headline: string;
  map: {
    width: number; height: number; country: string; neighbours: string[]; city: [number, number]; countryName: string; kmPx?: number;
    /** Detail for the zoomed-in view: nearby towns (named), rivers, lakes, and a scale bar. */
    places?: { name: string; x: number; y: number }[]; countryLabels?: { name: string; x: number; y: number }[]; rivers?: string[]; lakes?: string[]; scaleKm?: number; unitsPerKm?: number;
  };
  cityLabel: string;
  coordLabel: string;
  note?: string;
};
export type CardsScene = SceneBase & {
  type: "cards";
  headline: string;
  cards: { title: string; value: number; unit: string; icon: string; highlight?: boolean; decimals?: number }[];
  note?: string;
};

export type Storyboard = {
  id: string;
  /** Shown top-right: format + number, e.g. "TESTED #004" or "EXPLAINED #012". */
  label: string;
  brand: string;
  /** Accent colour: lime | heat | rain | ice | money. */
  theme?: string;
  /** Story mode: the world that stays on screen (video/src/worlds), and its data. */
  world?: string;
  worldData?: Record<string, any>;
  /** The background sound bed (video/public/sound/<name>.mp3), chosen for the topic; otherwise the world's own. */
  ambience?: string;
  /** The cover's line: the myth as one plain sentence (story reels). */
  cover?: string;
  /** The small line above it; "MYTH OR FACT?" unless set. */
  coverKicker?: string;
  /** A shared world to draw if `world` is a set written for this reel and it fails. */
  worldFallback?: string;
  /** Play the synthesised sound effects in public/sfx/. */
  sfx?: boolean;
  scenes: Scene[];
};
