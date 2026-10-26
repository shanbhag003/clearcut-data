import React from "react";
import { useCurrentFrame } from "remotion";
import { colors, fonts, SAFE } from "../theme";

// Most people watch with the sound off, so the voiceover is shown as short captions in a band
// just above Instagram's bottom overlay. There are no word timestamps from the voice, so each
// phrase gets screen time in proportion to its length, which tracks speech closely enough.
const MAX_WORDS = 5;
const MAX_CHARS = 30;

const phrases = (text: string): string[] => {
  const out: string[] = [];
  let current: string[] = [];
  for (const word of text.split(/\s+/).filter(Boolean)) {
    current.push(word);
    const joined = current.join(" ");
    if (current.length >= MAX_WORDS || joined.length >= MAX_CHARS || /[.,?!:;]$/.test(word)) {
      out.push(joined);
      current = [];
    }
  }
  if (current.length) out.push(current.join(" "));
  // Fold tiny leftovers ("week.") into the phrase before them.
  return out.reduce<string[]>((acc, p) => {
    if (acc.length && p.split(" ").length <= 2 && (acc[acc.length - 1] + " " + p).length <= MAX_CHARS + 14) {
      acc[acc.length - 1] += " " + p;
    } else acc.push(p);
    return acc;
  }, []);
};

const norm = (s: string) => s.replace(/\*/g, "").replace(/[^\w]+/g, " ").trim().toLowerCase();

export const Captions: React.FC<{ narration: string; headline?: string; frames: number }> = ({ narration, headline, frames }) => {
  const frame = useCurrentFrame();
  // When the voice just reads the on-screen headline, a caption would only repeat it.
  if (!narration || (headline && norm(headline) === norm(narration))) return null;
  const parts = phrases(narration);
  const weights = parts.map((p) => p.length + 6);
  const total = weights.reduce((a, b) => a + b, 0);
  let start = 0;
  let index = parts.length - 1;
  for (let i = 0; i < parts.length; i++) {
    const end = start + (weights[i] / total) * frames;
    if (frame < end) {
      index = i;
      break;
    }
    start = end;
  }
  if (frame > frames + 6) return null;
  return (
    <div style={{ position: "absolute", left: SAFE.side, right: SAFE.side, top: SAFE.bottom + 22, display: "flex", justifyContent: "center" }}>
      <div
        style={{
          background: "rgba(14, 15, 11, 0.78)",
          borderRadius: 16,
          padding: "12px 22px",
          fontFamily: fonts.display,
          fontWeight: 700,
          fontSize: 42,
          lineHeight: 1.2,
          color: colors.ink,
          textAlign: "center",
        }}
      >
        {parts[index].split(" ").map((w, i) => (
          <span key={i} style={{ color: /\d/.test(w) ? "var(--accent)" : colors.ink }}>
            {w}{" "}
          </span>
        ))}
      </div>
    </div>
  );
};
