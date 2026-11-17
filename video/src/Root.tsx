import React from "react";
import { Composition, Still } from "remotion";
import { ArchitectureDiagram, UserFlowDiagram } from "./AuditDiagrams";
import { Cover } from "./Cover";
import { calculateMythTestMetadata, MythTest } from "./MythTest";
import { ProfileImage, ProfilePreview } from "./ProfileImage";
import { Workflow } from "./Workflow";
import { FPS, HEIGHT, WIDTH } from "./theme";
import type { Storyboard } from "./types";
import sample from "./sample-storyboard.json";

export const Root: React.FC = () => (
  <>
    <Composition
      id="MythTest"
      component={MythTest}
      width={WIDTH}
      height={HEIGHT}
      fps={FPS}
      durationInFrames={FPS * 30}
      defaultProps={sample as Storyboard}
      calculateMetadata={calculateMythTestMetadata}
    />
    <Still id="Cover" component={Cover} width={WIDTH} height={HEIGHT} defaultProps={sample as Storyboard} />
    {(["slice", "monogram", "bars"] as const).map((variant) => (
      <Still
        key={variant}
        id={`Profile-${variant}`}
        component={ProfileImage}
        width={1080}
        height={1080}
        defaultProps={{ variant }}
      />
    ))}
    <Still id="Audit-architecture" component={ArchitectureDiagram} width={1800} height={1300} />
    <Still id="Audit-userflow" component={UserFlowDiagram} width={1300} height={1700} />
    <Still id="Profile-preview" component={ProfilePreview} width={1200} height={800} />
    <Still id="Workflow" component={Workflow} width={1080} height={2720} />
  </>
);
