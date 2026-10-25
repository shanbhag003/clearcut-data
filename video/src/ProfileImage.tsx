import React from "react";
import { AbsoluteFill } from "remotion";
import { colors, fonts } from "./theme";

export type ProfileVariant = "slice" | "monogram" | "bars";

// Instagram crops avatars to a circle and shows them as small as 110px,
// so each mark stays bold and inside the central ~70%.
const Grid: React.FC = () => (
  <AbsoluteFill
    style={{
      backgroundImage: `linear-gradient(${colors.grid} 3px, transparent 3px), linear-gradient(90deg, ${colors.grid} 3px, transparent 3px)`,
      backgroundSize: "90px 90px",
      backgroundPosition: "45px 45px",
    }}
  />
);

/** A circle cut cleanly in two: "clear cut". */
const Slice: React.FC = () => (
  <svg viewBox="0 0 1080 1080" width={1080} height={1080}>
    <defs>
      <clipPath id="top">
        <polygon points="0,0 1080,0 1080,380 0,700" />
      </clipPath>
      <clipPath id="bottom">
        <polygon points="0,760 1080,440 1080,1080 0,1080" />
      </clipPath>
    </defs>
    <g transform="translate(-14, -22)">
      <circle cx="540" cy="540" r="330" fill={colors.accent} clipPath="url(#top)" />
    </g>
    <g transform="translate(14, 22)">
      <circle cx="540" cy="540" r="330" fill={colors.ink} clipPath="url(#bottom)" />
    </g>
  </svg>
);

const Monogram: React.FC = () => (
  <div
    style={{
      fontFamily: fonts.display,
      fontWeight: 700,
      fontSize: 860,
      letterSpacing: -50,
      lineHeight: 1,
      color: colors.ink,
      transform: "translate(40px, -60px)",
    }}
  >
    c<span style={{ color: colors.accent }}>.</span>
  </div>
);

/** Three bars rising into a checkmark: data that settles a question. */
const Bars: React.FC = () => (
  <svg viewBox="0 0 1080 1080" width={1080} height={1080}>
    <rect x="260" y="560" width="150" height="230" rx="28" fill={colors.faint} />
    <rect x="465" y="430" width="150" height="360" rx="28" fill={colors.ink} />
    <rect x="670" y="290" width="150" height="500" rx="28" fill={colors.accent} />
    <polyline
      points="300,470 430,580 790,230"
      fill="none"
      stroke={colors.bg}
      strokeWidth="64"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
    <polyline
      points="300,470 430,580 790,230"
      fill="none"
      stroke={colors.accent}
      strokeWidth="34"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  </svg>
);

export const ProfileImage: React.FC<{ variant: ProfileVariant }> = ({ variant }) => (
  <AbsoluteFill style={{ backgroundColor: colors.bg, alignItems: "center", justifyContent: "center" }}>
    <Grid />
    {variant === "slice" ? <Slice /> : variant === "monogram" ? <Monogram /> : <Bars />}
  </AbsoluteFill>
);

/** All variants as Instagram shows them: circle-cropped at profile and feed sizes. */
export const ProfilePreview: React.FC = () => (
  <AbsoluteFill style={{ backgroundColor: "#ffffff", flexDirection: "row", alignItems: "center", justifyContent: "space-around" }}>
    {(["slice", "monogram", "bars"] as const).map((variant) => (
      <div key={variant} style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 40 }}>
        {[300, 110, 44].map((size) => (
          <div key={size} style={{ width: size, height: size, borderRadius: "50%", overflow: "hidden", position: "relative" }}>
            <div style={{ width: 1080, height: 1080, transform: `scale(${size / 1080})`, transformOrigin: "top left" }}>
              <ProfileImage variant={variant} />
            </div>
          </div>
        ))}
        <div style={{ fontFamily: fonts.mono, fontSize: 30, color: "#333" }}>{variant}</div>
      </div>
    ))}
  </AbsoluteFill>
);
