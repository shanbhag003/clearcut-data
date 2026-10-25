import React from "react";
import { AbsoluteFill } from "remotion";
import { Background, Content, Headline, Mono } from "./components/common";
import { colors, fonts, SAFE, themeStyle } from "./theme";
import type { Storyboard } from "./types";

/** The reel's cover on the profile grid: the claim, big, with a reason to tap. */
export const Cover: React.FC<Storyboard> = ({ brand, label, scenes, theme }) => {
  const hook = scenes.find((s) => s.type === "hook");
  const headline = hook && "headline" in hook ? hook.headline : "";
  return (
    <AbsoluteFill style={themeStyle(theme)}>
      <Background />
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
        <span>{label}</span>
      </div>
      <Content justify="center">
        <Mono size={34} color={colors.accent} style={{ letterSpacing: 4 }}>
          THE CLAIM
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
