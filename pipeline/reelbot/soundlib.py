"""The reels' sound library, made once with ElevenLabs sound effects (free plan) and committed to video/public/sound.

Run it again only to add or remake sounds:  python -m reelbot.soundlib [name ...]
Needs ELEVENLABS_API_KEY in .env (a key with the Sound Effects permission). Free-plan sounds need an ElevenLabs credit
in the caption, which caption.py adds.
"""

from __future__ import annotations

import os
import sys
import time

import requests

from . import config

OUT = config.VIDEO_DIR / "public" / "sound"
# name: (description, seconds, loop)
SOUNDS: dict[str, tuple[str, float, bool]] = {
    "whoosh-soft": ("Cinematic soft whoosh, smooth airy camera move, clean, no music", 1.0, False),
    "whoosh-fast": ("Fast short cinematic swoosh transition, punchy air swipe, clean, no music", 0.7, False),
    "impact-stamp": ("Deep cinematic impact hit with a short low boom tail, dramatic reveal, no music", 1.5, False),
    "pop": ("Soft clean user interface pop, bubbly and friendly, very short", 0.5, False),
    "tick": ("Quick digital counter ticking up, crisp small clicks, very short", 0.8, False),
    "shimmer": ("Magical soft shimmer reveal, light sparkle chime rising, gentle, no music", 1.6, False),
    "riser": ("Short cinematic tension riser building up then stopping, airy, no music", 2.0, False),
    "amb-space": ("Deep space ambience, low soft drone hum, distant cosmic wind, calm and vast, seamless", 12.0, True),
    "amb-earth": ("High altitude wind over the planet seen from orbit, soft airy atmosphere, calm, seamless", 12.0, True),
    "amb-body": ("Calm slow human heartbeat with soft muffled body hum, gentle, seamless", 12.0, True),
    "amb-storm": ("Distant rolling thunder with soft steady rain, calm, seamless", 12.0, True),
    "amb-room": ("Quiet museum gallery room tone, soft air, very faint distant footsteps, calm, seamless", 12.0, True),
    "amb-ocean": ("Gentle ocean waves rolling on a shore, calm, seamless", 12.0, True),
}


def make(name: str) -> int:
    text, seconds, loop = SOUNDS[name]
    body = {"text": text, "duration_seconds": seconds, "prompt_influence": 0.5, "model_id": "eleven_text_to_sound_v2"}
    if loop:
        body["loop"] = True
    r = requests.post("https://api.elevenlabs.io/v1/sound-generation", headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"]},
                      json=body, timeout=180)
    r.raise_for_status()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.mp3").write_bytes(r.content)
    return int(r.headers.get("character-cost", 0))


if __name__ == "__main__":
    names = sys.argv[1:] or [n for n in SOUNDS if not (OUT / f"{n}.mp3").exists()]
    spent = 0
    for n in names:
        cost = make(n)
        spent += cost
        print(f"{n}: {cost} credits")
        time.sleep(1)
    print(f"total: {spent} credits")
