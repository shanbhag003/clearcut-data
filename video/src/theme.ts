import type React from "react";
import { loadFont as loadDisplay } from "@remotion/google-fonts/SpaceGrotesk";
import { loadFont as loadMono } from "@remotion/google-fonts/JetBrainsMono";

export const WIDTH = 1080;
export const HEIGHT = 1920;
export const FPS = 30;

export const fonts = {
  display: loadDisplay("normal", { weights: ["500", "700"], subsets: ["latin"] }).fontFamily,
  mono: loadMono("normal", { weights: ["400", "700"], subsets: ["latin"] }).fontFamily,
};

// Lab-notebook look: warm off-black paper, cream ink, one accent that changes with the topic.
// The accent is a CSS variable set once per video (see themeStyle), so every scene follows it;
// the brand mark always stays lime so the account still reads as one brand.
export const THEMES = {
  lime: "#C8F53C", // default
  heat: "#FF8A4C",
  rain: "#5DB8FF",
  ice: "#A5E8FF",
  money: "#5BE08A",
} as const;
export type ThemeName = keyof typeof THEMES;

export const themeStyle = (theme?: string): React.CSSProperties =>
  ({ "--accent": THEMES[(theme as ThemeName) ?? "lime"] ?? THEMES.lime }) as React.CSSProperties;

export const colors = {
  bg: "#0E0F0B",
  grid: "rgba(243, 238, 227, 0.05)",
  ink: "#F3EEE3",
  muted: "rgba(243, 238, 227, 0.84)",
  faint: "rgba(243, 238, 227, 0.14)",
  accent: "var(--accent)",
  brand: THEMES.lime,
  false: "#FF6B57",
  unsure: "#FFC145",
  panel: "#181A14",
};

/** Reels UI covers roughly the top 220px and bottom 420px. Content sits between top and bottom;
 * the captions band takes bottom..bottom+110, still clear of Instagram's overlay. */
export const SAFE = { top: 300, bottom: 1380, side: 84 };
