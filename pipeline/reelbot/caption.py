"""The post caption. Only the first line is written by the LLM; everything that makes the
post defensible (verdict, numbers, method, limits, sources) is written by code from the recipe.

Laid out for a phone: short sections, one idea per line, blank lines between sections.
Instagram and YouTube both keep the line breaks.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

from . import config
from .recipes import RecipeResult
from .writer import Package

INSTAGRAM_LIMIT = 2200
# The same words and tags on every post, so Instagram learns what the account is about.
TAGLINE = "Myths of the universe, tested with science."
NICHE_TAGS = ["#science", "#mythbusting"]
NEWS_TAGLINE = "The world, explained in plain words."
NEWS_TAGS = ["#worldnews", "#explained"]
COMPANY_TAGLINE = "Companies, explained in plain words."
COMPANY_TAGS = ["#ipo", "#nse"]
# Company reels explain; they never advise. Said plainly on every one.
NOT_ADVICE = "📚 For learning only, not investment advice. We don't say whether to buy, sell or apply, and we're not registered with SEBI."
VERDICT_MARK = {"TRUE": "✅", "MOSTLY TRUE": "✅", "MYTH": "❌", "INCONCLUSIVE": "🤔", "TRADE-OFF": "⚖️", "EXPLAINED": "📘"}


def verdict_line(verdict: str, confidence: str) -> str:
    """"❌ MYTH · high confidence"; explainers have no confidence, only "no single right answer"."""
    rest = f"{confidence.lower()} confidence" if confidence else "in plain words" if verdict == "EXPLAINED" else "no single right answer"
    return f"{VERDICT_MARK.get(verdict, '•')} {verdict} · {rest}"


YOUTUBE_LIMIT = 4900
_URL = re.compile(r"https?://\S+")
_FORMULA = re.compile(r"^(.+?) = [^→]+ → (.+)$")  # "Forest per MW = a / b → 0.078 ha/MW"


def _sources(sources: list[str], full_links: bool) -> str:
    """Instagram: site names (links can't be clicked there, and long ones ate the caption). YouTube: full links."""
    out: list[str] = []
    for s in sources:
        m = _URL.search(s)
        item = (m.group(0) if full_links else urlparse(m.group(0)).netloc.removeprefix("www.")) if m else s
        if item not in out:
            out.append(item)
    return ("Sources:\n" + "\n".join(out)) if full_links else ("Sources: " + ", ".join(out))


def _tags(topical: list[str], niche: list[str] = NICHE_TAGS) -> list[str]:
    """Up to five: the topic's own three, then the niche's two."""
    return [t for t in topical if t.lower() not in niche][:3] + niche


def build_caption(result: RecipeResult, package: Package, label: str, full_links: bool = False) -> str:
    """Never cut mid-line: if it's too long, the last "How we checked" lines go first, then the last
    limits. The verdict, sources, AI note, label and hashtags always fit."""
    limit = YOUTUBE_LIMIT if full_links else INSTAGRAM_LIMIT
    method = [_FORMULA.sub(r"\1: \2 (calculated)", m) for m in result.method]
    limits = list(result.limitations)
    style = (result.raw or {}).get("style")
    news, company = style == "news", style == "company"
    tagline, tags = (COMPANY_TAGLINE, COMPANY_TAGS) if company else (NEWS_TAGLINE, NEWS_TAGS) if news else (TAGLINE, NICHE_TAGS)

    def section(title: str, lines: list[str]) -> str:
        return title + "\n" + "\n".join(f"→ {line}" for line in lines) if lines else ""

    def assemble() -> str:
        parts = [
            package.opening,
            "\n".join([verdict_line(result.verdict, result.confidence), *result.key_numbers]),
            NOT_ADVICE if company else "",
            section("How we checked", method),
            section("Limits", limits),
            _sources(result.sources, full_links),
            "All numbers are computed from the data, not by AI. AI voiceover. Sound effects: ElevenLabs.\nSpot a mistake? Tell us in the comments 👇",
            f"{tagline}\n{label} · {config.BRAND}",
            " ".join(_tags(package.hashtags, tags)),
        ]
        return "\n\n".join(p for p in parts if p)

    caption = assemble()
    while len(caption) > limit and len(method) > 2:
        method.pop()
        caption = assemble()
    while len(caption) > limit and limits:
        limits.pop()
        caption = assemble()
    return caption


def youtube_title(topic: dict[str, Any]) -> str:
    return topic["claim"][:90]
