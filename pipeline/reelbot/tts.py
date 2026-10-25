"""Kokoro TTS (Apache-2.0, runs on CPU): one WAV per scene, so scene length follows the voice."""

from __future__ import annotations

import math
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


def speak(text: str, dest: Path, voice: str | None = None, speed: float = 1.08) -> int:
    """Writes `dest` and returns its length in frames."""
    samples, rate = _kokoro().create(text, voice=voice or config.TTS_VOICE, speed=speed, lang="en-us")
    dest.parent.mkdir(parents=True, exist_ok=True)
    sf.write(dest, samples, rate)
    return math.ceil(len(samples) / rate * config.FPS)
