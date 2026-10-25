import { loadFont as loadDisplay } from "@remotion/google-fonts/SpaceGrotesk";
import { loadFont as loadMono } from "@remotion/google-fonts/JetBrainsMono";

export const WIDTH = 1080;
export const HEIGHT = 1920;
export const FPS = 30;

export const fonts = {
  display: loadDisplay("normal", { weights: ["500", "700"], subsets: ["latin"] }).fontFamily,
  mono: loadMono("normal", { weights: ["400", "700"], subsets: ["latin"] }).fontFamily,
};

// Lab-notebook look: warm off-black paper, cream ink, one electric accent.
export const colors = {
  bg: "#0E0F0B",
  grid: "rgba(243, 238, 227, 0.05)",
  ink: "#F3EEE3",
  muted: "rgba(243, 238, 227, 0.55)",
  faint: "rgba(243, 238, 227, 0.14)",
  accent: "#C8F53C",
  false: "#FF6B57",
  unsure: "#FFC145",
  panel: "#181A14",
};

/** Reels UI covers roughly the top 220px and bottom 420px; keep content between. */
export const SAFE = { top: 300, bottom: 1480, side: 84 };
