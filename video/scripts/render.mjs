// Renders everything one draft needs from a single bundle:
//   node scripts/render.mjs <storyboard.json> <outDir> [--stills-only]
// -> <outDir>/reel.mp4, <outDir>/cover.jpg, <outDir>/frames/scene-<i>.png
// The frames (one per scene, after its animations settle) feed the visual reviewer.
import { bundle } from "@remotion/bundler";
import { renderMedia, renderStill, selectComposition } from "@remotion/renderer";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const [propsPath, outDir, flag] = process.argv.slice(2);
const stillsOnly = flag === "--stills-only";
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const inputProps = JSON.parse(fs.readFileSync(propsPath, "utf8"));
fs.mkdirSync(path.join(outDir, "frames"), { recursive: true });

const serveUrl = await bundle({ entryPoint: path.join(root, "src/index.ts"), publicDir: path.join(root, "public") });
const reel = await selectComposition({ serveUrl, id: "MythTest", inputProps });
const cover = await selectComposition({ serveUrl, id: "Cover", inputProps });

// Must match MythTest.tsx: each scene lasts its narration + a 12-frame tail.
const TAIL = 12;
let start = 0;
for (const [i, scene] of inputProps.scenes.entries()) {
  const tail = scene.type === "beat" ? 12 : TAIL; // must match BEAT_TAIL in story/StoryReel.tsx
  const frames = (scene.durationInFrames ?? 108) + tail;
  await renderStill({
    composition: reel,
    serveUrl,
    inputProps,
    frame: start + frames - tail,
    output: path.join(outDir, "frames", `scene-${i}.png`),
    imageFormat: "png",
    scale: 0.5,
  });
  start += frames;
}
await renderStill({ composition: cover, serveUrl, inputProps, output: path.join(outDir, "cover.jpg"), imageFormat: "jpeg", jpegQuality: 92 });
console.log(`stills done: ${inputProps.scenes.length} frames + cover`);

if (!stillsOnly) {
  let last = -1;
  await renderMedia({
    composition: reel,
    serveUrl,
    inputProps,
    codec: "h264",
    crf: 20,
    outputLocation: path.join(outDir, "reel.mp4"),
    onProgress: ({ progress }) => {
      const pct = Math.floor(progress * 10) * 10;
      if (pct !== last) console.log(`render ${(last = pct)}%`);
    },
  });
  console.log("video done");
}
