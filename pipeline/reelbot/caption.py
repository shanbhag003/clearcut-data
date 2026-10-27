"""The post caption. Only the first line is written by the LLM; everything that makes the
post defensible (verdict, numbers, method, limits, sources) is written by code from the recipe.

Laid out for a phone: short sections, one idea per line, blank lines between sections.
Instagram and YouTube both keep the line breaks.
"""

from __future__ import annotations

from typing import Any

from . import config
from .recipes import RecipeResult
from .writer import Package

INSTAGRAM_LIMIT = 2200
VERDICT_MARK = {"TRUE": "✅", "MOSTLY TRUE": "✅", "MYTH": "❌", "INCONCLUSIVE": "🤔", "TRADE-OFF": "⚖️", "EXPLAINED": "📘"}


def verdict_line(verdict: str, confidence: str) -> str:
    """"❌ MYTH · high confidence"; explainers have no confidence, only "no single right answer"."""
    rest = f"{confidence.lower()} confidence" if confidence else "in plain words" if verdict == "EXPLAINED" else "no single right answer"
    return f"{VERDICT_MARK.get(verdict, '•')} {verdict} · {rest}"


def build_caption(result: RecipeResult, package: Package, label: str) -> str:
    def section(title: str, lines: list[str]) -> str:
        return title + "\n" + "\n".join(f"→ {line}" for line in lines) if lines else ""

    verdict = verdict_line(result.verdict, result.confidence)
    parts = [
        package.opening,
        "\n".join([verdict, *result.key_numbers]),
        section("How we checked", result.method),
        section("Limits", result.limitations),
        "Source: " + "; ".join(result.sources),
        "All numbers are computed from the data, not by AI. AI voiceover.\nSpot a mistake? Tell us in the comments 👇",
        f"{label} · {config.BRAND}",
        " ".join(package.hashtags),
    ]
    caption = "\n\n".join(p for p in parts if p)
    if len(caption) > INSTAGRAM_LIMIT:  # drop the limits section before anything else
        caption = "\n\n".join(p for p in parts if p and not p.startswith("Limits"))
    return caption[:INSTAGRAM_LIMIT]


def youtube_title(topic: dict[str, Any]) -> str:
    return topic["claim"][:90]
