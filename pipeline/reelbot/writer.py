"""Writer agent: narration, on-screen headlines, caption opening and hashtags.

It can take feedback (from the reviewer agent or from you on Telegram) and the
current version, and revise. Guardrails run on every field it writes: a field
with any number not already in the scene or the fact sheet is thrown out and
the previous version is kept, so the LLM can reword but never invent data.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from .llm import LLMUnavailable, complete_json
from .recipes import RecipeResult

NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
HASHTAG = re.compile(r"^#[a-z0-9_]{2,30}$")
# "Black hole myth: do they really suck everything in?": the subject comes first, in plain words.
KEYWORD_FIRST = re.compile(r"^[^:?!.]{2,40}: \S")


@dataclass
class Package:
    """What goes around the video: the caption's first line and the hashtags."""

    opening: str
    hashtags: list[str] = field(default_factory=list)


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in NUM.findall(text)}


def _with_rounding(nums: set[str]) -> set[str]:
    """37.26 may be said as 37.3 or 37."""
    out = set(nums)
    for n in nums:
        if "." in n:
            out.add(str(round(float(n))))
            out.add(f"{float(n):.1f}")
    return out


def _valid_order(order: Any, scenes: list[dict[str, Any]]) -> list[int] | None:
    """The question first; verdict and ending last; middle scenes moved freely, at most one waffle/stat dropped."""
    n = len(scenes)
    if not isinstance(order, list) or not all(isinstance(i, int) for i in order) or order == list(range(n)):
        return None
    if len(set(order)) != len(order) or any(i < 0 or i >= n for i in order):
        return None
    if order[0] != 0 or [scenes[i]["type"] for i in order[-2:]] != ["verdict", "cta"]:
        return None
    dropped = set(range(n)) - set(order)
    if len(dropped) > 1 or any(scenes[i]["type"] not in ("waffle", "stat") for i in dropped):
        return None
    return order


def default_package(topic: dict[str, Any], result: RecipeResult) -> Package:
    claim = topic["claim"]
    if result.subject:  # keyword first, even if the writer never runs
        kind = {"news": "explained", "company": "IPO explained"}.get((result.raw or {}).get("style"), "myth")
        claim = f"{result.subject} {kind}: {claim[0].lower()}{claim[1:]}"
    return Package(opening=claim, hashtags=result.hashtags[:5])


PROMPT = """You are the writer for clearcut.data, a channel of 45-second vertical videos that test popular
claims with real data and explain complex things simply. Tone: curious, punchy, fair. Never smug.

You receive a draft generated from the data. Improve it:
- "narration": one voiceover line per scene (max 25 words each). It must flow as one story.
  The first scene (the question) is locked: return it unchanged. Write "percent", not "%". Use digits, not number words.
- "headline": the on-screen text per scene (max 55 characters). Keep exactly one *accent phrase*
  wrapped in asterisks if the original had one. Keep the verdict scene's meaning identical.
- "opening": the first line of the caption (max 120 characters). It is what people search for and what
  shows before "more". It must start with the subject in plain words, then a colon, then the question:
  "Black hole myth: do they really suck everything in?", "Delhi weather myth: is it hotter after rain?". Use
  "fact check" or "explained" in place of "myth" if that fits better. Put the words people would type into
  search first. Do not give away the numbers: the next lines of the caption do that. No hashtags, at most one emoji.
- The last scene asks people to pass the reel on. Keep its "Send this to a friend..." sentence word for word.
- "order": optional. The scene numbers (0-based, as listed in CURRENT DRAFT) in the order that tells the story
  best. Scene 0 (the question) stays first; the verdict and the ending stay last. You may move the middle
  scenes and drop at most one "waffle" or "stat" scene. Omit "order" to keep the current order.
- "hashtags": 3 to 5 lowercase hashtags that people interested in THIS topic follow. Mix one broad,
  two topical, one local if a place is involved. No generic tags like #viral #fyp #trending.

Explain it like you're talking to a 5-year-old: short everyday words, one simple picture running through the whole reel ("the ocean has a fever"), no jargon.

Never use jargon like "median" or "anomaly": "about every 6 years" is accurate enough.

Hard rules: write abbreviations out in full (World Meteorological Organization, not WMO). Keep the same facts, numbers and verdict. Do not add facts, causes or explanations that
are not in the fact sheet. Only use numbers that appear in the scene or the fact sheet.
{feedback}
FACT SHEET
{facts}
VERDICT: {verdict} ({confidence} confidence)

CURRENT DRAFT
{draft}

Return JSON: {{"scenes": [{{"headline": "...", "narration": "..."}}, ... exactly {n} items, in the CURRENT order],
"order": [0, ...], "opening": "...", "hashtags": ["#...", ...]}}
"""


def write(
    result: RecipeResult,
    scenes: list[dict[str, Any]],
    package: Package,
    feedback: list[str] | None = None,
) -> tuple[list[dict[str, Any]], Package, list[str]]:
    """Returns (scenes, package, notes). Anything that fails a guardrail keeps its current value."""
    draft = {
        "scenes": [{"n": i, "type": s["type"], "headline": s.get("headline", ""), "narration": s["narration"]}
                   for i, s in enumerate(scenes)],
        "opening": package.opening,
        "hashtags": package.hashtags,
    }
    fb = ""
    if feedback:
        fb = "\nFEEDBACK TO ADDRESS (fix every point, change nothing else):\n" + "\n".join(f"- {f}" for f in feedback) + "\n"
    try:
        out = complete_json(
            PROMPT.format(
                feedback=fb,
                facts="\n".join(f"{k}: {v}" for k, v in result.facts.items()),
                verdict=result.verdict,
                confidence=result.confidence or "explainer, no",
                draft=json.dumps(draft, indent=1, ensure_ascii=False),
                n=len(scenes),
            )
        )
    except LLMUnavailable as e:
        return scenes, package, [f"writer skipped ({e}); kept current text"]

    notes: list[str] = []
    new_scenes = out.get("scenes") if isinstance(out, dict) else None
    if not isinstance(new_scenes, list) or len(new_scenes) != len(scenes):
        return scenes, package, ["writer returned the wrong shape; kept current text"]

    # Every number the code produced, anywhere in the draft, is fair to quote anywhere.
    allowed = _with_rounding(_numbers(json.dumps([result.facts, result.method, scenes], ensure_ascii=False)))
    revised = []
    for i, (scene, new) in enumerate(zip(scenes, new_scenes)):
        scene = dict(scene)
        if scene["type"] in ("hook", "stat"):  # the question is the topic's wording; the stat title must not repeat its number
            revised.append(scene)
            continue
        line = str(new.get("narration", "")).strip()
        extra = _numbers(line) - allowed
        limit = 16 if scene["type"] == "beat" and not scene.get("card") else 40  # a story beat is one idea, said slowly
        if line and not extra and len(line.split()) <= limit:
            scene["narration"] = line
        elif line:
            notes.append(f"scene {i} narration kept ({'new numbers ' + str(sorted(extra)) if extra else 'too long'})")
        if "headline" in scene:
            head = str(new.get("headline", "")).strip()
            extra = _numbers(head) - allowed
            bad = (not head or extra or len(head.replace("*", "")) > 60 or head.count("*") % 2
                   or (scene["type"] == "hook" and not head.endswith("?")))
            if not bad:
                scene["headline"] = head
            elif head != scene["headline"]:
                notes.append(f"scene {i} headline kept ({'new numbers ' + str(sorted(extra)) if extra else 'failed format rules'})")
        revised.append(scene)

    opening = str(out.get("opening", "")).strip()
    extra = _numbers(opening) - allowed
    years = {n for n in _numbers(" ".join(result.key_numbers)) if n.isdigit() and 1100 <= int(n) <= 2099}
    result_numbers = _numbers(" ".join(result.key_numbers)) - _numbers(package.opening) - years
    spoils = bool(_numbers(opening) & result_numbers)
    if opening and not extra and not spoils and len(opening) <= 140 and "#" not in opening and KEYWORD_FIRST.match(opening):
        package = Package(opening=opening, hashtags=package.hashtags)
    elif opening:
        reason = ("new numbers " + str(sorted(extra))) if extra else "repeats the result numbers" if spoils else "must open with the subject, be short and have no hashtags"
        notes.append(f"caption opening kept ({reason})")

    order = _valid_order(out.get("order"), revised)
    if order is not None:
        revised = [revised[i] for i in order]
    elif out.get("order"):
        notes.append("scene order kept (the proposed order broke the rules)")

    tags = [str(t).strip().lower() for t in out.get("hashtags", []) if isinstance(t, str)]
    tags = list(dict.fromkeys(t if t.startswith("#") else f"#{t}" for t in tags))
    tags = [t for t in tags if HASHTAG.match(t)]
    if 3 <= len(tags) <= 5:
        package = Package(opening=package.opening, hashtags=tags)
    else:
        notes.append("hashtags kept (needed 3-5 valid tags)")
    return revised, package, notes
