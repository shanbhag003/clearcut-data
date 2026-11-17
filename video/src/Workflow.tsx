// "How a reel is made", for anyone (even a five-year-old): the whole project as nine friendly steps, in the
// channel's own look. Rendered as a still: npx remotion still src/index.ts Workflow out/workflow.png
import React from "react";
import { AbsoluteFill } from "remotion";
import { Background, Mono } from "./components/common";
import { ShotIcon } from "./story/Shots";
import { colors, fonts, themeStyle } from "./theme";

type Step = { icon: string; title: string; say: string; badge?: string; tech: string[] };
const STEPS: Step[] = [
  { icon: "question", title: "Pick a myth", say: "A helper robot picks something lots of people believe.", badge: "7:00 AM", tech: ["Cloudflare Worker · alarm clock", "GitHub Actions", "Claude"] },
  { icon: "search", title: "Read trusted websites", say: "It reads NASA, NOAA and science pages to find the truth.", tech: ["Claude · web search"] },
  { icon: "check", title: "Check every fact", say: "Each fact must be found word for word. No proof? It's thrown out.", tech: ["Python fact checker", "Source pages"] },
  { icon: "brain", title: "Say it simply", say: "Short words, one idea at a time. A checker asks: could a child follow?", tech: ["Claude · writer", "Claude · checker"] },
  { icon: "earth", title: "Build the picture world", say: "A real NASA Earth, a 3D model, or the human body, made for this story.", tech: ["Claude Opus · builds the set", "NASA images", "Remotion"] },
  { icon: "sound", title: "Add a voice", say: "A computer voice reads the words, and captions light up as it speaks.", tech: ["Kokoro · free AI voice"] },
  { icon: "eye", title: "Make the video and look at it", say: "A robot watches every frame. Something wrong? It fixes it and looks again.", tech: ["Remotion · renders", "GitHub Actions", "Claude · looks"] },
  { icon: "person", title: "You check it", say: "It arrives on Telegram. You say yes, ask for changes, or drop it.", tech: ["Telegram bot", "Cloudflare Worker", "Cloudflare R2 · storage"] },
  { icon: "rocket", title: "Post it", say: "It goes to Instagram and YouTube for everyone to see.", badge: "1:00 PM", tech: ["Instagram API", "YouTube API"] },
];

export const Workflow: React.FC = () => {
  const top = 330;
  const row = 238;
  const x = 150; // the path's line
  return (
    <AbsoluteFill style={themeStyle("lime")}>
      <Background />
      <div style={{ position: "absolute", top: 90, left: 70, right: 70 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 14, fontFamily: fonts.mono, fontSize: 30, letterSpacing: 2, color: colors.ink }}>
          <div style={{ width: 22, height: 22, background: colors.brand, borderRadius: 4 }} />
          clearcut.data
        </div>
        <div style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: 84, lineHeight: 1.02, color: colors.ink, marginTop: 26 }}>
          How a reel is <span style={{ color: colors.accent }}>made</span>
        </div>
        <Mono size={28} color={colors.muted} style={{ letterSpacing: 3, marginTop: 14 }}>EVERY DAY · FROM A MYTH TO YOUR PHONE</Mono>
      </div>

      {/* the path the reel travels, from step to step */}
      <svg width={1080} height={2800} style={{ position: "absolute", left: 0, top: 0 }}>
        <line x1={x} y1={top + 56} x2={x} y2={top + row * (STEPS.length - 1) + 56} stroke={colors.brand} strokeWidth={6} strokeDasharray="4 14" strokeLinecap="round" />
        {/* the "fix and look again" loop beside steps 3 to 7 */}
        <path d={`M1000,${top + row * 6 + 60} C1036,${top + row * 6 + 60} 1036,${top + row * 2 + 60} 1000,${top + row * 2 + 60}`} fill="none"
          stroke={colors.unsure} strokeWidth={5} strokeDasharray="10 10" />
        <path d={`M1012,${top + row * 2 + 46} L996,${top + row * 2 + 60} L1012,${top + row * 2 + 74}`} fill="none" stroke={colors.unsure} strokeWidth={5} strokeLinecap="round" />
      </svg>

      {STEPS.map((s, i) => {
        const y = top + row * i;
        return (
          <React.Fragment key={i}>
            <div style={{ position: "absolute", left: x - 44, top: y + 12, width: 88, height: 88, borderRadius: "50%", background: colors.panel,
              border: `5px solid ${colors.brand}`, display: "flex", alignItems: "center", justifyContent: "center", fontFamily: fonts.display,
              fontWeight: 700, fontSize: 44, color: colors.brand }}>{i + 1}</div>
            <div style={{ position: "absolute", left: x + 70, right: 100, top: y, height: row - 22, background: colors.panel, border: `2px solid ${colors.faint}`,
              borderRadius: 24, padding: "16px 22px", display: "flex", alignItems: "center", gap: 22 }}>
              <div style={{ flex: "none", width: 88, height: 88, borderRadius: 18, background: "rgba(200,245,60,0.08)", display: "flex", alignItems: "center",
                justifyContent: "center" }}>
                <ShotIcon name={s.icon} size={62} color={colors.brand} />
              </div>
              <div style={{ flex: 1 }}>
                <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
                  <div style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: 38, color: colors.ink }}>{s.title}</div>
                  {s.badge ? <div style={{ fontFamily: fonts.mono, fontSize: 22, fontWeight: 700, color: colors.bg, background: colors.unsure, borderRadius: 8,
                    padding: "4px 10px" }}>{s.badge}</div> : null}
                </div>
                <div style={{ fontFamily: fonts.display, fontSize: 27, lineHeight: 1.22, color: colors.muted, marginTop: 6 }}>{s.say}</div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginTop: 10 }}>
                  {s.tech.map((t) => (
                    <div key={t} style={{ fontFamily: fonts.mono, fontSize: 20, color: colors.brand, border: `1.5px solid rgba(200,245,60,0.45)`,
                      background: "rgba(200,245,60,0.06)", borderRadius: 8, padding: "3px 10px" }}>{t}</div>
                  ))}
                </div>
              </div>
            </div>
          </React.Fragment>
        );
      })}

      <div style={{ position: "absolute", right: 2, top: top + row * 3 + 20, transform: "rotate(90deg)", transformOrigin: "right top",
        fontFamily: fonts.mono, fontSize: 22, letterSpacing: 2, color: colors.unsure, whiteSpace: "nowrap" }}>WRONG? FIX IT · CHECK AGAIN</div>

      <div style={{ position: "absolute", left: 70, right: 70, bottom: 60, display: "flex", alignItems: "center", gap: 18 }}>
        <ShotIcon name="calendar" size={54} color={colors.brand} />
        <div style={{ fontFamily: fonts.display, fontSize: 30, lineHeight: 1.25, color: colors.ink }}>
          It all happens <span style={{ color: colors.accent, fontWeight: 700 }}>by itself, every day</span>, on free tiers of GitHub and Cloudflare, with Claude on your subscription. Nothing is posted until you say yes.
        </div>
      </div>
    </AbsoluteFill>
  );
};
