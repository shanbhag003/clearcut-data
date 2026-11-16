"""LLM access at no extra cost: Claude via your Pro/Max subscription first, then the
Gemini and Groq free tiers as fallbacks if their keys are set."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import requests

from . import config


class LLMUnavailable(RuntimeError):
    pass


def _claude(prompt: str, read_dir: str | None = None, timeout: int = 180,
            suffix: str = "\n\nReply with the JSON only.", model: str | None = None) -> str:
    """Claude Code in print mode. Locally it uses your logged-in subscription; in CI it
    uses CLAUDE_CODE_OAUTH_TOKEN (from `claude setup-token`). No tools, one answer,
    except that `read_dir` lets it open images there (the visual review)."""
    exe = shutil.which("claude")
    if not exe:
        raise LLMUnavailable("Claude Code CLI not installed")
    tools = ["--tools", "Read", "--allowedTools", "Read"] if read_dir else ["--tools", ""]
    proc = subprocess.run(
        [exe, "-p", "--output-format", "json", *tools, "--no-session-persistence",
         "--model", model or config.CLAUDE_MODEL],
        cwd=read_dir,
        input=prompt + suffix,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=timeout,
    )
    try:
        out = json.loads(proc.stdout)
    except json.JSONDecodeError:
        raise RuntimeError(f"exit {proc.returncode}: {(proc.stderr or proc.stdout)[:300]}")
    if out.get("is_error"):
        raise RuntimeError(str(out.get("result"))[:300])
    return out["result"]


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


def _parse(text: str) -> dict | list:
    text = re.sub(r"^```(?:json)?|```$", "", text.strip()).strip()
    text = text[text.find("{"):text.rfind("}") + 1] or text
    return json.loads(text)


def look_json(prompt: str, image_dir: str) -> dict | list:
    """Claude only: answers about the images in `image_dir`."""
    try:
        return _parse(_claude(prompt, read_dir=image_dir))
    except LLMUnavailable:
        raise
    except Exception as e:
        raise LLMUnavailable(f"visual review failed: {e}")


def complete_json(prompt: str) -> dict | list:
    errors = []
    for provider in (_claude, _gemini, _groq):
        try:
            text = provider(prompt)
            return _parse(text)
        except LLMUnavailable as e:
            errors.append(str(e))
        except Exception as e:  # rate limit, bad JSON, outage: try the next provider
            errors.append(f"{provider.__name__}: {e}")
    raise LLMUnavailable("; ".join(errors))


def write_code(prompt: str, timeout: int = 420, model: str | None = None) -> str:
    """Claude only (the fallbacks don't write reliable TypeScript): returns the first ```tsx block."""
    if not shutil.which("claude"):
        raise LLMUnavailable("Claude Code CLI not installed")
    text = _claude(prompt, timeout=timeout, suffix="\n\nReply with the code in one ```tsx block and nothing else.", model=model)
    m = re.search(r"```(?:tsx|typescript|ts)?\s*\n(.*?)```", text, re.S)
    return (m.group(1) if m else text).strip()
