"""Free-tier LLM access: Gemini first, Groq as fallback. Both are plain REST calls."""

from __future__ import annotations

import json
import re

import requests

from . import config


class LLMUnavailable(RuntimeError):
    pass


def _gemini(prompt: str) -> str:
    key = config.env("GEMINI_API_KEY")
    if not key:
        raise LLMUnavailable("GEMINI_API_KEY not set")
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{config.GEMINI_MODEL}:generateContent",
        headers={"x-goog-api-key": key},
        json={
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.8, "responseMimeType": "application/json"},
        },
        timeout=90,
    )
    r.raise_for_status()
    return r.json()["candidates"][0]["content"]["parts"][0]["text"]


def _groq(prompt: str) -> str:
    key = config.env("GROQ_API_KEY")
    if not key:
        raise LLMUnavailable("GROQ_API_KEY not set")
    r = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {key}"},
        json={
            "model": config.env("GROQ_MODEL", "llama-3.3-70b-versatile"),
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.8,
            "response_format": {"type": "json_object"},
        },
        timeout=90,
    )
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def complete_json(prompt: str) -> dict | list:
    errors = []
    for provider in (_gemini, _groq):
        try:
            text = provider(prompt)
            text = re.sub(r"^```(?:json)?|```$", "", text.strip()).strip()
            return json.loads(text)
        except LLMUnavailable as e:
            errors.append(str(e))
        except Exception as e:  # rate limit, bad JSON, outage: try the next provider
            errors.append(f"{provider.__name__}: {e}")
    raise LLMUnavailable("; ".join(errors))
