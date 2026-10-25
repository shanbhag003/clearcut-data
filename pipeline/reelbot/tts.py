"""Kokoro TTS (Apache-2.0, runs on CPU): one WAV per scene, so scene length follows the voice."""

from __future__ import annotations

import math
import re
from pathlib import Path

import requests
import soundfile as sf

from . import config

MODEL_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.int8.onnx"
VOICES_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin"

_engine = None


def _download(url: str, dest: Path) -> Path:
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    tmp.replace(dest)
    return dest


def _kokoro():
    global _engine
    if _engine is None:
        from kokoro_onnx import Kokoro

        model = _download(MODEL_URL, config.MODELS_DIR / "kokoro-v1.0.int8.onnx")
        voices = _download(VOICES_URL, config.MODELS_DIR / "voices-v1.0.bin")
        _engine = Kokoro(str(model), str(voices))
    return _engine


ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
SCALES = [(10**9, "billion"), (10**6, "million"), (1000, "thousand")]
# "1,044", "37.3" and "12000" get spelled out; bare 4-digit numbers are left alone so years read as years.
SPOKEN_NUMBER = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{3})+|\d+\.\d+|\d{5,})(?![\w])")


def _under_1000(n: int) -> str:
    hundreds, rest = divmod(n, 100)
    words = [f"{ONES[hundreds]} hundred"] if hundreds else []
    if rest:
        if hundreds:
            words.append("and")
        words.append(ONES[rest] if rest < 20 else TENS[rest // 10] + (f"-{ONES[rest % 10]}" if rest % 10 else ""))
    return " ".join(words)


def number_to_words(n: int) -> str:
    """British style, as narrators say it: 1044 -> "one thousand and forty-four"."""
    if n == 0:
        return "zero"
    parts = []
    for size, name in SCALES:
        if n >= size:
            parts.append(f"{_under_1000(n // size)} {name}")
            n %= size
    if n:
        parts.append(("and " if parts and n < 100 else "") + _under_1000(n))
    return " ".join(parts)


def spell_numbers(text: str) -> str:
    def say(m: re.Match) -> str:
        whole, _, frac = m.group(1).replace(",", "").partition(".")
        spoken = number_to_words(int(whole))
        return spoken + (" point " + " ".join(ONES[int(d)] for d in frac) if frac else "")

    return SPOKEN_NUMBER.sub(say, text)


def speak(text: str, dest: Path, voice: str | None = None, speed: float = 1.08) -> int:
    """Writes `dest` and returns its length in frames."""
    samples, rate = _kokoro().create(spell_numbers(text), voice=voice or config.TTS_VOICE, speed=speed, lang="en-us")
    dest.parent.mkdir(parents=True, exist_ok=True)
    sf.write(dest, samples, rate)
    return math.ceil(len(samples) / rate * config.FPS)
