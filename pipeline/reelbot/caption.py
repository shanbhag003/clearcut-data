"""The post caption. Only the first line is written by the LLM; everything that makes the
post defensible (verdict, method, limits, sources) is written by code from the recipe."""

from __future__ import annotations

from typing import Any

from . import config
from .recipes import RecipeResult
from .writer import Package

INSTAGRAM_LIMIT = 2200


def build_caption(result: RecipeResult, package: Package, label: str) -> str:
    def bullets(lines: list[str]) -> str:
        return "\n".join(f"• {line}" for line in lines)

    parts = [
        package.opening,
        f"Verdict: {result.verdict} ({result.confidence.lower()} confidence). {result.summary}",
        "HOW WE CHECKED\n" + bullets(result.method) if result.method else "",
        "LIMITS\n" + bullets(result.limitations) if result.limitations else "",
        "SOURCES\n" + bullets(result.sources),
        "Every number was computed by code from the sources above; nothing is estimated by AI. "
        "Narration is AI-generated. Spot a mistake? Comment and we'll re-check.",
        f"{label} · {config.BRAND}",
        " ".join(package.hashtags),
    ]
    caption = "\n\n".join(p for p in parts if p)
    if len(caption) > INSTAGRAM_LIMIT:  # drop the limits section before anything else
        caption = "\n\n".join(p for p in parts if p and not p.startswith("LIMITS"))
    return caption[:INSTAGRAM_LIMIT]


def youtube_title(topic: dict[str, Any]) -> str:
    return topic["claim"][:90]
