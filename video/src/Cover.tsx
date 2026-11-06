import React from "react";
import { AbsoluteFill, Img, staticFile } from "remotion";
import { Background, Content, Headline, Mono } from "./components/common";
import { colors, fonts, SAFE, themeStyle } from "./theme";
import type { Storyboard } from "./types";

/** The reel's cover on the profile grid: the claim, big, with a reason to tap. */
export const Cover: React.FC<Storyboard> = ({ brand, label, scenes, theme }) => {
  const hook = scenes.find((s) => s.type === "hook" || s.type === "beat");
  const headline = hook && "headline" in hook ? hook.headline : "";
  const image = hook && hook.type === "hook" ? hook.image : undefined;
  return (
    <AbsoluteFill style={themeStyle(theme)}>
      <Background />
      {image ? (
        <div style={{ position: "absolute", top: 0, left: 0, width: 1080, height: 1250, overflow: "hidden",
          WebkitMaskImage: "linear-gradient(180deg, transparent 0%, black 14%, black 48%, transparent 80%)", maskImage: "linear-gradient(180deg, transparent 0%, black 14%, black 48%, transparent 80%)" }}>
          <Img src={staticFile(image)} style={{ width: 1080, height: 1080, objectFit: "cover", transform: "scale(1.12) translateY(90px)" }} />
          <div style={{ position: "absolute", inset: 0, background: "linear-gradient(180deg, rgba(14,15,11,0) 40%, rgba(14,15,11,0.55) 75%)" }} />
        </div>
      ) : null}
      <div
        style={{
          position: "absolute",
          top: 200,
          left: SAFE.side,
          right: SAFE.side,
          display: "flex",
          justifyContent: "space-between",
          fontFamily: fonts.mono,
          fontSize: 30,
          letterSpacing: 2,
          color: colors.muted,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
          <div style={{ width: 22, height: 22, background: colors.brand, borderRadius: 4 }} />
          <span style={{ color: colors.ink }}>{brand}</span>
        </div>
      </div>
      <Content justify={image ? "flex-end" : "center"}>
        <Mono size={34} color={colors.accent} style={{ letterSpacing: 4 }}>
          {label} · THE CLAIM
        </Mono>
        <Headline text={headline} size={128} maxLines={5} still />
        <div
          style={{
            alignSelf: "flex-start",
            border: `4px solid ${colors.accent}`,
            borderRadius: 14,
            padding: "14px 26px",
            fontFamily: fonts.mono,
            fontSize: 32,
            letterSpacing: 3,
            color: colors.accent,
          }}
        >
          WE CHECKED THE DATA →
        </div>
      </Content>
    </AbsoluteFill>
  );
};
