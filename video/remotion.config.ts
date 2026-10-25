import { Config } from "@remotion/cli/config";

Config.setVideoImageFormat("jpeg");
Config.setOverwriteOutput(true);
// H.264 + AAC is what Instagram Reels and YouTube Shorts expect.
Config.setCodec("h264");
Config.setCrf(20);
