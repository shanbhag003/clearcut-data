import React from "react";
import { AbsoluteFill } from "remotion";
import { fonts } from "./theme";

// Diagrams for the YouTube API audit form. Plain, print-friendly styling (white page),
// because reviewers read them as documents rather than as brand content.
const ink = "#202124";
const muted = "#5f6368";
const line = "#dadce0";
const youtube = "#c4302b";
const accent = "#3c7d0e";

const Box: React.FC<{ title: string; lines?: string[]; tone?: "default" | "youtube" | "owner"; width?: number }> = ({
  title,
  lines = [],
  tone = "default",
  width = 420,
}) => {
  const border = tone === "youtube" ? youtube : tone === "owner" ? accent : "#9aa0a6";
  return (
    <div
      style={{
        width,
        border: `3px solid ${border}`,
        borderRadius: 16,
        padding: "18px 22px",
        background: tone === "youtube" ? "#fdf1f0" : tone === "owner" ? "#f2f8ec" : "#ffffff",
      }}
    >
      <div style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: 28, color: ink }}>{title}</div>
      {lines.map((l) => (
        <div key={l} style={{ fontFamily: fonts.display, fontSize: 20, color: muted, marginTop: 6, lineHeight: 1.3 }}>
          {l}
        </div>
      ))}
    </div>
  );
};

const Arrow: React.FC<{ label?: string; direction?: "down" | "right" | "both" }> = ({ label, direction = "down" }) => {
  const vertical = direction === "down";
  return (
    <div
      style={{
        display: "flex",
        flexDirection: vertical ? "column" : "row",
        alignItems: "center",
        justifyContent: "center",
        gap: 8,
        minWidth: vertical ? undefined : 120,
        minHeight: vertical ? 70 : undefined,
      }}
    >
      <div style={{ fontFamily: fonts.mono, fontSize: 30, color: muted }}>
        {direction === "down" ? "↓" : direction === "both" ? "⇄" : "→"}
      </div>
      {label ? (
        <div style={{ fontFamily: fonts.mono, fontSize: 17, color: muted, textAlign: "center", maxWidth: 220 }}>{label}</div>
      ) : null}
    </div>
  );
};

const Page: React.FC<{ title: string; subtitle: string; children: React.ReactNode }> = ({ title, subtitle, children }) => (
  <AbsoluteFill style={{ background: "#ffffff", padding: 64, flexDirection: "column", gap: 36 }}>
    <div>
      <div style={{ fontFamily: fonts.display, fontWeight: 700, fontSize: 44, color: ink }}>{title}</div>
      <div style={{ fontFamily: fonts.display, fontSize: 24, color: muted, marginTop: 8 }}>{subtitle}</div>
    </div>
    <div style={{ borderTop: `2px solid ${line}` }} />
    {children}
  </AbsoluteFill>
);

export const ArchitectureDiagram: React.FC = () => (
  <Page
    title="clearcut.data publisher: architecture"
    subtitle="Internal tool. One user (the channel owner). Uploads only to our own channel @ClearcutData."
  >
    <div style={{ display: "flex", alignItems: "center", justifyContent: "center" }}>
      <Box tone="owner" title="Channel owner" lines={["Reviews every draft in a", "private Telegram chat"]} width={360} />
      <Arrow direction="both" label="approve / request changes" />
      <Box title="Cloudflare Worker" lines={["Receives the owner's taps,", "starts the publishing job"]} width={360} />
      <Arrow label="start job" direction="right" />
      <Box title="GitHub Actions job" lines={["clearcut.data publisher", "(Python + Remotion)"]} width={360} />
    </div>
    <div style={{ display: "flex", justifyContent: "flex-end", paddingRight: 160 }}>
      <Arrow label="renders video, then uploads after approval" />
    </div>
    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
      <Box title="Public datasets" lines={["Read by the job: Open-Meteo", "historical weather, no user data"]} width={380} />
      <Box title="Cloudflare R2 (private)" lines={["Written by the job: our own", "video files, deleted after 30 days"]} width={380} />
      <Box
        tone="youtube"
        title="YouTube Data API v3"
        lines={["videos.insert only", "OAuth scope: youtube.upload", "Token for our own channel,", "stored as an encrypted secret"]}
        width={460}
      />
    </div>
    <div style={{ display: "flex", justifyContent: "flex-end", paddingRight: 180 }}>
      <Arrow label="upload" />
    </div>
    <div style={{ display: "flex", justifyContent: "flex-end", paddingRight: 40 }}>
      <Box tone="youtube" title="Our channel: @ClearcutData" lines={["The only channel the tool can access"]} width={460} />
    </div>
    <div style={{ marginTop: "auto", fontFamily: fonts.display, fontSize: 22, color: muted, lineHeight: 1.5 }}>
      Not used: search, video listing, comments, analytics, playlists, channel data, or any other user's account.
      No YouTube data is displayed to anyone. We store only the IDs of our own uploaded videos.
    </div>
  </Page>
);

const Step: React.FC<{ n: number; title: string; detail: string; tone?: "default" | "youtube" | "owner" }> = ({
  n,
  title,
  detail,
  tone,
}) => (
  <div style={{ display: "flex", alignItems: "center", gap: 24 }}>
    <div
      style={{
        width: 56,
        height: 56,
        borderRadius: 28,
        background: tone === "youtube" ? youtube : tone === "owner" ? accent : ink,
        color: "#fff",
        fontFamily: fonts.display,
        fontWeight: 700,
        fontSize: 28,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        flexShrink: 0,
      }}
    >
      {n}
    </div>
    <Box title={title} lines={[detail]} tone={tone} width={1000} />
  </div>
);

export const UserFlowDiagram: React.FC = () => (
  <Page title="clearcut.data publisher: user flow" subtitle="From topic to a video on our own channel. A human approves every upload.">
    <div style={{ display: "flex", flexDirection: "column", alignItems: "flex-start", gap: 0, paddingLeft: 40 }}>
      <Step n={1} title="Topic chosen" detail="A claim to test, picked by the owner or suggested and approved in Telegram." />
      <Arrow />
      <Step n={2} title="Data fetched and tested" detail="Public data is downloaded and a statistical test runs in code." />
      <Arrow />
      <Step n={3} title="Video rendered" detail="Script checked by a review step, voiceover added, video and cover rendered." />
      <Arrow />
      <Step n={4} tone="owner" title="Owner reviews in Telegram" detail="Sees the video, cover, exact caption and fact sheet. Can request changes (back to step 3)." />
      <Arrow />
      <Step n={5} tone="owner" title="Owner taps Approve or Publish now" detail="Nothing is uploaded without this explicit approval." />
      <Arrow />
      <Step n={6} tone="youtube" title="Upload with videos.insert" detail="OAuth (youtube.upload) to our own channel: title, description, privacy status." />
      <Arrow />
      <Step n={7} tone="youtube" title="Video live on @ClearcutData" detail="The video ID is saved so it is never uploaded twice; the owner gets a link." />
    </div>
  </Page>
);
