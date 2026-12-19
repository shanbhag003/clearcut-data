from __future__ import annotations

import os
from pathlib import Path

PIPELINE_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = PIPELINE_DIR.parent
VIDEO_DIR = ROOT_DIR / "video"
RUNS_DIR = VIDEO_DIR / "public" / "runs"
OUT_DIR = VIDEO_DIR / "out"
MODELS_DIR = PIPELINE_DIR / "models"
LOCAL_STORE_DIR = PIPELINE_DIR / ".store"
TOPICS_FILE = ROOT_DIR / "topics.yaml"

FPS = 30


def _load_dotenv() -> None:
    env = ROOT_DIR / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"'))


_load_dotenv()


def env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    return value if value else default


BRAND = env("BRAND_NAME", "clearcut.data")
HANDLE = env("BRAND_HANDLE", "@clearcut.data")
TTS_VOICE = env("TTS_VOICE", "af_heart")
# What the daily run makes when nothing is queued: "news" explains a fresh world event; "myths" waits for queued topics.
DAILY_THEME = env("DAILY_THEME", "news")
# Sonnet is plenty for short narration and uses less of the Pro allowance than Opus.
CLAUDE_MODEL = env("CLAUDE_MODEL", "sonnet")
# Sets are long, detailed drawing code: they get the strongest model and more time.
SET_MODEL = env("SET_MODEL", "opus")
GEMINI_MODEL = env("GEMINI_MODEL", "gemini-2.5-flash")
# Approved reels are published on the first poll at or after this UTC time (07:30 UTC = 1:00 PM IST).
_h, _, _m = (env("PUBLISH_TIME_UTC", "07:30") or "07:30").partition(":")
PUBLISH_TIME_UTC = (int(_h), int(_m or 0))
PUBLISH_LABEL = env("PUBLISH_LABEL", "1:00 PM IST") or "1:00 PM IST"
